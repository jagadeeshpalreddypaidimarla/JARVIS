import time,unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from jarvis import planner,actions,accounts
from jarvis.engine import Engine
from jarvis.voice import Voice
from jarvis.core import Step,Problem,DEFAULTS,Result

@patch.object(accounts,"contacts",return_value={"manoj":{"email":"test@example.org","phone":"919999999999"}})
class Messages(unittest.TestCase):
    def test_examples(self,_):
        for text in ["send  hi message in manoj contact through whatsapp app",'+91 9999999999 send "hi" message through that whatsapp',"send hi to Manoj on WhatsApp","Send WhatsApp to Manoj saying hi"]:
            self.assertEqual(planner.parse(text,DEFAULTS),[Step("wa_send","919999999999","hi")])
        for text in ["send hi to Manoj through mail","Email Manoj saying hi","email test@example.org: hi"]:
            self.assertEqual(planner.parse(text,DEFAULTS),[Step("gmail_send","test@example.org","hi")])

    def test_unknown(self,_):
        for text in ["send hi to manoooj on WhatsApp","send hi to Manoj and David on WhatsApp","send a message through WhatsApp","send hi to 123 on whatsapp","send money to Manoj on WhatsApp"]:
            with self.assertRaises(Problem): planner.parse(text,DEFAULTS)

    def start(self,text):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        e=Engine(Path(temp.name),{})
        self.addCleanup(e.journal.db.close)
        e.online=True
        with patch.object(Voice,"_tts"):
            e.voice=Voice(e)
        e.voice.enabled=True
        e.voice.backend="Whisper"
        e.submit(text,"microphone")
        def cleanup():
            if e.busy: e.emergency()
            e.thread.join(2)
        self.addCleanup(cleanup)
        for n in range(200):
            if e.pending: break
            time.sleep(.01)
        self.assertTrue(e.pending,e.chat)
        return e

    def speak(self,e,text):
        t=time.monotonic()
        e.voice._dispatch(0,("utterance",("Hey Jarvis, "+text,t,t+.5)))

    @patch.object(actions,"configured",return_value=False)
    @patch.object(actions,"execute",return_value=Result("draft",False))
    def test_draft_only(self,execute,*_):
        e=self.start("send hi to Manoj on WhatsApp")
        self.assertIn("draft",e.pending["title"])
        self.speak(e,e.pending["phrase"])
        e.thread.join(2)
        self.assertEqual(execute.call_args.args[0].action,"wa_draft")
    @patch.object(accounts,"review",return_value=("Check email","me"))
    @patch.object(accounts,"run",return_value=Result("sent"))
    def test_single_send(self,run,*_):
        e=self.start("Email Manoj saying hi")
        phrase=e.pending["phrase"]
        self.speak(e,"confirm")
        self.assertIsNotNone(e.pending)
        run.assert_not_called()
        self.speak(e,phrase)
        e.thread.join(2)
        run.assert_called_once()
        self.assertIsNone(e.pending)
    @patch.object(actions,"configured",return_value=True)
    @patch.object(actions,"business_send")
    def test_expired(self,send,*_):
        e=self.start("send hi to Manoj on WhatsApp")
        e.pending["expires"]=0
        self.speak(e,e.pending["phrase"])
        self.assertIsNotNone(e.pending)
        e.emergency()
        e.thread.join(2)
        send.assert_not_called()
    @patch.object(actions,"configured",return_value=True)
    @patch.object(actions,"business_send",return_value=Result("accepted"))
    def test_business(self,send,*_):
        e=self.start("send hi to Manoj on WhatsApp")
        self.assertIn("Business",e.pending["title"])
        self.speak(e,e.pending["phrase"])
        e.thread.join(2)
        send.assert_called_once_with("919999999999","hi",e.stop)
