from http.server import BaseHTTPRequestHandler,HTTPServer
import threading,tempfile,json,unittest,time
from unittest.mock import Mock,patch
from pathlib import Path
from jarvis import bridge as b,textboxes as boxes,planner,core
from jarvis.engine import Engine
class Harness(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.calls.append((self.path,self.headers.get('X-Jarvis-Key'),payload))
        self.send_response(302 if self.path.endswith('redirect') else 200)
        self.send_header('Location','/webhook/again')
        self.end_headers()
        self.wfile.write(json.dumps(dict(ok=True,requestId='wrong' if self.path.endswith('wrong') else payload['requestId'],result=payload['text'].upper())).encode())

class Bridge(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.e=Engine(Path(root.name),{})
        self.addCleanup(self.e.journal.db.close)
        self.addCleanup(self.e.shutdown)
        self.e.review=Mock()
        self.server=HTTPServer(('127.0.0.1',0),Harness)
        self.server.calls=[]
        thread=threading.Thread(target=self.server.serve_forever,args=(.02,),daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.profile=dict(url='http://127.0.0.1:%s/webhook/format'%self.server.server_port,key='a'*32,description='Format')
        p=patch.object(b,'profiles',return_value={'format':self.profile})
        self.profiles=p.start()
        self.addCleanup(p.stop)
    def go(self,s,model=False):
        steps=planner.parse(s,self.e.cfg)
        self.e.plan=[x.describe() for x in steps]
        return self.e.execute(steps[0],model)
    def test_real_post(self):
        r=self.go('Hey Jarvis, run n eight n format with Hello!')
        self.assertTrue(r.verified)
        self.assertIn('HELLO!',r.text)
        self.assertEqual(len(self.server.calls),1)
        path,key,data=self.server.calls[0]
        self.assertEqual(key,'a'*32)
        self.assertEqual(set(data),{'text','requestId'})
        self.assertEqual(data['text'],'Hello!')
        self.assertNotIn(key,str(self.e.review.call_args))
    def test_urls(self):
        for url in ['http://other.org/webhook/abc','https://a/webhook-test/x','https://a/webhook/x?q=1','https://localhost@other.com/webhook/a','https://x/webhook/../path']:
            with self.assertRaises(core.Problem):b.endpoint(url)
        b.endpoint('https://example.com/webhook/a')
    def test_unverified(self):
        for end in ('wrong','redirect'):
            self.profile['url']=self.profile['url'].rsplit('/',1)[0]+'/'+end
            self.assertFalse(self.go('Run n8n format').verified)
        self.assertEqual(len(self.server.calls),2)
    def test_guards(self):
        with self.assertRaises(core.Problem):self.go('Run n8n missing')
        with self.assertRaises(core.Problem):self.go('Run n8n format',True)
        self.e.cfg['mode']='offline'
        with self.assertRaises(core.Problem):self.go('Run n8n format')
        self.e.cfg['mode']='auto'
        self.e.review.side_effect=core.Cancelled('cancelled')
        with self.assertRaises(core.Cancelled):self.go('Run n8n format')
        self.assertFalse(self.server.calls)
    def test_payload_privacy(self):
        with self.assertRaises(core.Problem):self.go('Run n8n format with password: sample')
        self.assertFalse(self.server.calls)
    def test_changed_profile(self):
        self.profiles.side_effect=[{'format':self.profile},{}]
        with self.assertRaises(core.Problem):self.go('Run n8n format')
        self.assertFalse(self.server.calls)
    def test_control(self):
        data=dict(identity=(8,'brave.exe',10,'Jarvis Practice'),query='practice',items=[('First example',(1,2),'Edit')],time=time.monotonic())
        with patch.object(b.windows,'run',side_effect=[data,'Hello',core.Result('ok')]) as run:
            self.go('Scan text boxes in Jarvis Practice')
            self.go('Paste into box one')
            self.assertEqual(run.call_args.args[3],'Hello')
            self.assertEqual(self.e.review.call_count,3)
    def test_changed_control(self):
        snap=dict(query='x',time=time.monotonic(),identity=(1,),items=[('X',)])
        with patch.object(boxes,'collect',return_value=({**snap,'identity':(2,)},[Mock()])):
            with self.assertRaises(core.Problem):boxes.resolve(snap,0)
        snap['time']-=300
        with self.assertRaises(core.Problem):boxes.resolve(snap,0)
    def test_clipboard_race(self):
        with patch.object(boxes,'resolve',return_value=Mock()),patch.object(boxes,'clip',return_value='changed'):
            with self.assertRaises(core.Problem):boxes.native('paste_text','1','original',{})
    def test_box_guards(self):
        x=Mock()
        f=x.iface_value
        f.CurrentIsReadOnly=False
        f.CurrentValue='original'
        with self.assertRaises(core.Problem):boxes.write(x,'replace',False)
        f.SetValue.side_effect=lambda v:setattr(f,'CurrentValue',v)
        self.assertTrue(boxes.write(x,' text',True))
        self.assertEqual(f.CurrentValue,'original text')
        with self.assertRaises(core.Problem):boxes.safe('1234567890123456')
    def test_phrases(self):
        for phrase,action in [('Copy box one','copy_text'),('Select box 2','select_text'),('Copy selection from box 1','copy_selected'),('Click box 1','focus_text'),('Click button 1','use_button'),('Type in box 1 Hello!','type_text'),('List n8n workflows','hooks')]:
            self.assertEqual(planner.parse(phrase,self.e.cfg)[0].action,action)
    def test_template(self):
        w=json.loads((Path(__file__).parents[1]/'Jarvis-Format.json').read_text())
        self.assertEqual(w['nodes'][0]['parameters']['authentication'],'headerAuth')
        self.assertFalse(w['active'])
