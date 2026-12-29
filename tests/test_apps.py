from unittest.mock import patch,Mock
from pathlib import Path
import os, time, json, tempfile, threading, unittest
from jarvis import actions,catalog as c,planner,surface
from jarvis.core import DEFAULTS,Step,Problem
from jarvis.engine import Engine

def parse(text):
    return planner.parse(text,DEFAULTS)[0]

class Applications(unittest.TestCase):
    def test_speech(self):
        for text in ["Open the WhatsApp app","Hey Jarvis, open app WhatsApp.","Open WhatsApp desktop","Launch the downloaded application WhatsApp"]:
            self.assertEqual(parse(text),Step("desktop_app","WhatsApp"))
        self.assertEqual(parse("Open WhatsApp Web").action,"browse")
        self.assertEqual(parse("open Spotify").action,"desktop_app")
        self.assertEqual(parse("List installed apps").action,"catalog")
        self.assertEqual(parse("Find apps for notes").target,"notes")
        self.assertEqual(parse("Open my app Music").action,"my_app")
    def test_names(self):
        row=("WhatsApp","package","A_bbbbbbbbbbbbb!C")
        self.assertEqual(c.choose([row],"Whats App"),row)
        self.assertEqual(c.choose([row],"whatsap"),row)
        with self.assertRaises(Problem): c.choose([row,row],"WhatsApp")
        with self.assertRaises(Problem): c.choose([],"Word")
    def test_denied(self):
        for text in ["Open app PowerShell","Open app ../bad","Open app https://bad.test"]:
            with self.assertRaises(Problem): parse(text)
        for text in ["Open app Zoom","List installed apps","WhatsApp app +919999999999 saying hello"]:
            with self.assertRaises(Problem): planner.parse(text,dict(DEFAULTS,apps=False))
            with self.assertRaises(Problem): planner.decode(json.dumps({"steps":[vars(parse(text))]}),DEFAULTS)
    def test_register(self):
        rows=[]
        for label,p in [("App","bad"),("Uninstall","A_bbbbbbbbbbbbb!C"),("App","A_bbbbbbbbbbbbb!C"),("App","A_bbbbbbbbbbbbb!C")]:
            c.register(rows,label,"package",p)
        self.assertEqual(len(rows),1)
    def test_roots(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,LOCALAPPDATA=d):
            good=Path(d)/"Programs"/"Example"/"MyApp.exe"
            good.parent.mkdir(parents=True)
            good.touch()
            self.assertEqual(surface.installed_path(good),good.resolve())
            bad=Path(d)/"Downloads"/"test.exe"
            bad.parent.mkdir()
            bad.touch()
            with self.assertRaises(Problem): surface.installed_path(bad)
    def test_controls(self):
        scan=dict(time=time.monotonic(),identity=(1,"music",1,"Music"),items=[("Button","Play",(1,)),("Edit","Search",(2,))])
        self.assertIn("Play",surface.preview(parse("click play"),scan)[0])
        self.assertIn("Search",surface.preview(parse("fill search field with Hello"),scan)[0])
        scan["items"].append(("Button","Play",(3,)))
        with self.assertRaises(Problem): surface.preview(parse("click play"),scan)
        self.assertEqual(parse("Scan app Spotify").action,"scan_window")
    @patch.object(os,'startfile',create=True)
    def test_desktop_draft(self,launch):
        item=parse('WhatsApp app +919999999999 saying Hi & bye!')
        self.assertFalse(actions.execute(item,threading.Event()).verified)
        launch.assert_called_once_with("whatsapp://send?phone=919999999999&text=Hi%20%26%20bye%21")
    @patch.dict("sys.modules",win32gui=Mock())
    @patch.object(c,"discover",return_value=[("Music","package","A_bbbbbbbbbbbbb!C")])
    @patch("jarvis.windows.spawn")
    def test_identity(self,spawn,_):
        hit=c.native("desktop_app","Music",None)
        with self.assertRaises(Problem): c.native("desktop_app","Music",("other",))
        spawn.assert_not_called()
        with patch.object(c,"matching",side_effect=[None,12]),patch("time.sleep"):
            c.native("desktop_app","Music",hit)
        spawn.assert_called_once_with("Explorer","shell:AppsFolder\\A_bbbbbbbbbbbbb!C")
    @patch("jarvis.windows.run",return_value=("Music","package","A_bbbbbbbbbbbbb!C",""))
    def test_review(self,run):
        with tempfile.TemporaryDirectory() as d:
            e=Engine(Path(d),{})
            e.submit("Open app Music")
            try:
                for _ in range(200):
                    if e.pending: break
                    time.sleep(.01)
                self.assertIn("Music",e.pending["body"])
                e.decide(e.pending["token"],False)
                e.thread.join(3)
                run.assert_called_once()
            finally:
                if e.busy: e.emergency()
                e.thread.join(3)
                e.journal.db.close()
