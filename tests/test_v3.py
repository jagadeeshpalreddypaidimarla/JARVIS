import json, os, threading, time, unittest
from pathlib import Path
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
from jarvis import planner, actions
from jarvis.core import DEFAULTS, Problem
from jarvis.engine import Engine
from jarvis.voice import Voice
import shortcuts

class V3(unittest.TestCase):
    def test_explicit(self):
        for msg,kind in [('New tab in Brave','shortcut'),('Read visible text','accessible'),
            ('Point to Seven in Calculator','point'),('Open Store app Photos','store_app'),
            ('Install VLC','software'),('Send WhatsApp to +919999999999 saying Hi!','wa_send')]:
            step,=planner.parse(msg,DEFAULTS)
            self.assertEqual(step.action,kind)
            with self.assertRaises(Problem):
                planner.decode(json.dumps({'steps':[vars(step)]}),DEFAULTS)

    def test_blocks(self):
        for s in ['Install abc.exe','Pay someone','Draft WhatsApp to 123: hi']:
            with self.assertRaises(Problem): planner.parse(s,DEFAULTS)
        with self.assertRaises(Problem): planner.parse('Install VLC',dict(DEFAULTS,mode='offline'))

    @patch.object(os,'startfile',create=True)
    def test_personal(self,open_link):
        s,=planner.parse('Draft WhatsApp to +919999999999: Hello & hi!',DEFAULTS)
        with patch.object(actions,'business_send') as api:
            self.assertFalse(actions.execute(s,threading.Event()).verified)
            api.assert_not_called()
        open_link.assert_called_once_with('https://wa.me/919999999999?text=Hello+%26+hi%21')

    @patch.dict(os.environ,JARVIS_WA_TOKEN='stub',JARVIS_WA_PHONE_ID='123456')
    @patch('jarvis.actions.http.client.HTTPSConnection')
    def test_api(self,http):
        conn=http.return_value
        response=conn.getresponse.return_value
        response.status=200
        response.read.return_value=b'{"contacts":[{"input":"919999999999"}],"messages":[{"id":"x"}]}'
        def send():
            return actions.business_send('919999999999','hello',threading.Event())
        self.assertTrue(send().verified)
        response.read.return_value=b'{}'
        self.assertFalse(send().verified)
        conn.request.reset_mock()
        conn.getresponse.side_effect=TimeoutError
        self.assertFalse(send().verified)
        conn.request.assert_called_once()

    @patch.object(actions,'install')
    def test_review(self,install):
        with TemporaryDirectory() as d:
            e=Engine(Path(d),{})
            e.online=True
            try:
                for allow in [False,True]:
                    e.submit('Install VLC')
                    for i in range(200):
                        if e.pending: break
                        time.sleep(.01)
                    self.assertIn('VideoLAN.VLC',e.pending['body'])
                    install.assert_not_called()
                    token=e.pending['token']
                    e.decide(token,allow)
                    with self.assertRaises(Problem): e.decide(token,True)
                    for i in range(200):
                        if not e.busy: break
                        time.sleep(.01)
                    self.assertFalse(e.busy)
                install.assert_called_once()
            finally:
                e.journal.db.close()

    @patch.object(Voice,'_tts')
    def test_talk(self,tts):
        eng=Mock(busy=False,lock=threading.RLock(),desktop=None)
        v=Voice(eng)
        with self.assertRaises(Problem): v.talk()
        v.enabled=True
        v.backend='Whisper'
        v._handle('open calculator',False)
        eng.submit.assert_not_called()
        v.talk()
        v._dispatch(0,('utterance',('open calculator',v.armed,v.armed+1)))
        v._handle('open brave',False)
        eng.submit.assert_called_once_with('open calculator','microphone')

    def test_links(self):
        with TemporaryDirectory() as d,patch.object(shortcuts.sys,'executable',str(Path(d)/'python.exe')):
            (Path(d)/'pythonw.exe').touch()
            link=Mock()
            dest=Path(d)/'target.lnk'
            shortcuts.repair(link,dest,'owner','"app.py"')
            link.Save.assert_called_once()
            dest.touch()
            with self.assertRaises(ValueError): shortcuts.repair(link,dest,'different','x')

    def test_fast_restore(self):
        from jarvis import windows
        gui=Mock()
        gui.IsIconic.side_effect=[True,False]
        gui.GetForegroundWindow.return_value=12
        with patch.dict('sys.modules',win32gui=gui),patch.object(windows,'windows',return_value=[(12,'brave.exe','Example')]),patch.object(windows,'spawn') as spawn:
            self.assertTrue(windows.fast_launch('Brave',threading.Event()).verified)
            gui.ShowWindow.assert_called_once_with(12,9)
            spawn.assert_not_called()

    def test_unclear_speech(self):
        with TemporaryDirectory() as d:
            e=Engine(Path(d),{})
            try:
                with patch.object(e,'ai') as ai:
                    e.submit("Hey there isn't high",'microphone')
                    for i in range(200):
                        if e.pending: break
                        time.sleep(.01)
                    self.assertIn("Hey there isn't high",e.pending['body'])
                    e.decide(e.pending['token'],False)
                    e.thread.join(3)
                    ai.assert_not_called()
            finally:
                e.journal.db.close()
