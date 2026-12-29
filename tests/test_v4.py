import base64, json, threading, time, unittest
from email import message_from_bytes
from types import SimpleNamespace
from unittest.mock import Mock,patch
from jarvis import planner,accounts as a,surface as s,voice
from jarvis.core import DEFAULTS,Step,Problem

def parse(x): return planner.parse(x,DEFAULTS)[0]
class Four(unittest.TestCase):
    def test_sites(self):
        self.assertEqual(parse('Open WhatsApp').action,'desktop_app')
        for name in ('Google Drive','Gmail','Google Docs','https://www.python.org/'):
            self.assertEqual(parse('Open '+name).action,'browse')
    def test_greeting(self):
        self.assertEqual(voice.intent("Angelvis, Hi!"),("command","hi"))
        self.assertEqual(voice.intent("Angelvis, install VLC")[0],"ignore")
        self.assertEqual(parse("Bye.").action,"goodbye")
    def test_no_placeholders(self):
        self.assertNotIn("one concise question",planner.instruction())
        with self.assertRaises(Problem): planner.decode('{"ask":"one concise question"}',DEFAULTS)
    def test_mic(self):
        try: import numpy as np
        except ImportError: self.skipTest("Voice dependencies unavailable")
        from jarvis.listener import mic_report
        m=Mock()
        self.assertIn("silent",mic_report(m,np.zeros(20),"en"))
        m.transcribe.assert_not_called()
        m.transcribe.return_value=([SimpleNamespace(text="Open Calculator",no_speech_prob=.1)],None)
        self.assertIn("Open Calculator",mic_report(m,np.r_[np.zeros(16000),np.ones(16000)*.005,np.zeros(48000)],"en"))
        self.assertTrue(m.transcribe.call_args.kwargs["vad_filter"])
    @patch.object(voice.Voice,"_tts")
    def test_testing_no_dispatch(self,_):
        engine=Mock(busy=False,lock=threading.RLock())
        v=voice.Voice(engine)
        v.enabled=True
        v.backend="Whisper"
        v.manual=SimpleNamespace(value=0.)
        v.test_input()
        self.assertLess(v.manual.value,0)
        v._dispatch(0,("utterance",("Hey Jarvis open Calculator",0,1)))
        v._dispatch(0,("test","Test heard: Hey Jarvis open Calculator"))
        self.assertFalse(v.testing)
        engine.submit.assert_not_called()
    @patch.object(a,'contacts',return_value={'varma':dict(email='test@example.org',phone='919999999999')})
    def test_name(self,_):
        self.assertEqual(parse('open WhatsApp and message "hi" to varma number'),Step("wa_draft","919999999999","hi"))
        self.assertEqual(parse("WhatsApp Varma saying hello!").value,"hello!")
        self.assertEqual(parse("Email Varma saying hi.").target,"test@example.org")
        with self.assertRaises(Problem): parse("Email Varm saying hi.")
    def test_model_cannot_invent(self):
        for phrase in ['Check my email','Search Drive for notes','Create Google Doc Test with hello','Create Drive folder Classes','Email test@example.org saying Hi','Scan window Brave','Fill field two with Hello','Press button 3','Open my app music']:
            step=parse(phrase)
            with self.assertRaises(Problem): planner.decode(json.dumps({"steps":[vars(step)]}),DEFAULTS)
    def test_disabled(self):
        for text in ['Email test@example.org saying Hi','Fill field 2 with hello','Press button three']:
            with self.assertRaises(Problem): planner.parse(text,dict(DEFAULTS,mode='offline'))
    @patch.object(a,"call")
    def test_mail(self,call):
        call.side_effect=[{'emailAddress':'me@example.org'},{'id':'fake'}]
        r=a.operate(None,parse("Email test@example.org saying Hi."),threading.Event(),"me@example.org")
        self.assertTrue(r.verified)
        raw=call.call_args.kwargs['json']['raw']
        self.assertEqual(message_from_bytes(base64.urlsafe_b64decode(raw))['To'],'test@example.org')
        self.assertEqual(call.call_count,2)
    @patch.object(a,"call",return_value={'emailAddress':'other@example.org'})
    def test_account_swap(self,call):
        with self.assertRaises(Problem): a.operate(None,parse("Email test@example.org saying Hi."),threading.Event(),"me@example.org")
        call.assert_called_once()
    @patch.object(a,"call")
    def test_drive(self,call):
        call.side_effect=[{'user':{'emailAddress':'me'}},{'id':'fake'},{'name':'Test','mimeType':'application/vnd.google-apps.document'}]
        r=a.operate(None,parse("Create Google Doc Test with hello"),threading.Event(),"me")
        self.assertTrue(r.verified)
        self.assertIn(b'hello',call.call_args_list[1].kwargs['data'])
    def test_guard(self):
        self.assertNotIn("pay",s.BUTTONS)
        self.assertNotIn("send",s.BUTTONS)
        self.assertTrue(s.PRIVATE.search("payment"))
        with self.assertRaises(Problem): s.preview(parse("Fill field 1 with hello"),None)
    @patch.dict("sys.modules",win32gui=Mock())
    def test_stale(self):
        scan=dict(identity=(1,"app",14,"My app"),items=[("Edit","Search",(1,))],query="app",time=time.monotonic())
        x=Mock()
        with patch.object(s,"collect",return_value=(dict(scan,identity=(2,"other",14,"My app")),[x])):
            with self.assertRaises(Problem): s.native("fill_field","1","hello",scan)
        x.iface_value.SetValue.assert_not_called()
        x.iface_value.CurrentValue=""
        x.iface_value.SetValue.side_effect=lambda v:setattr(x.iface_value,"CurrentValue",v)
        with patch.object(s,"collect",return_value=(scan,[x])):
            self.assertTrue(s.native("fill_field","1","hello",scan).verified)
