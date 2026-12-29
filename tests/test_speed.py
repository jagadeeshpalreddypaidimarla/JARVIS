import threading,unittest
from unittest.mock import patch,Mock
from jarvis import network,desktop
from jarvis.core import DEFAULTS

class Speed(unittest.TestCase):
    def setUp(self):
        self.cfg=dict(DEFAULTS,preload=True)
        self.stop=threading.Event()
    @patch.object(network,"request",return_value={"done":True})
    def test_preload(self,request):
        self.assertTrue(network.warmup(self.cfg,self.stop))
        body=request.call_args.kwargs["body"]
        self.assertEqual(body["messages"],[])
        self.assertEqual(body["keep_alive"],"30m")
        self.assertTrue(request.call_args.kwargs["local"])
        self.assertEqual(request.call_args.args[0],"/api/chat")
    @patch.object(network,"request")
    def test_opt_out(self,req):
        for cfg in [DEFAULTS,dict(self.cfg,local=False)]:
            self.assertFalse(network.warmup(cfg,self.stop))
        req.assert_not_called()
    @patch.object(network,"request",return_value={"message":{"content":"ok"}})
    def test_idle(self,req):
        for cfg,img,key in [(self.cfg,None,"30m"),(DEFAULTS,None,None),(self.cfg,b"demo",None),(dict(self.cfg,primary_model="other"),None,"5m")]:
            network.model(cfg,"test","try",self.stop,image=img)
            self.assertEqual(req.call_args.kwargs["body"].get("keep_alive"),key)
    @patch.object(network,"warmup",return_value=True)
    def test_once(self,req):
        e=Mock(cfg=self.cfg,lock=threading.RLock(),models={"state":"ready"},busy=False,stop=self.stop)
        d=desktop.Desktop(e)
        d.prepare_ai(self.cfg)
        d.prepare_ai(self.cfg)
        req.assert_called_once()
        self.assertIn("completed",e.warm_status)
