import unittest,tempfile
from jarvis.core import Result
from pathlib import Path
from unittest.mock import patch,Mock,MagicMock
from jarvis import catalog,planner,windows
from jarvis.core import DEFAULTS,Problem
from jarvis.engine import Engine

def row(name): return (name,"package",name.replace(" ","")+"_bbbbbbbbbbbbb!App")
LI=row("LinkedIn")
APPS=[LI,row("Click to Do"),row("Phone Link"),row("Spotify"),row("Telegram"),row("Discord"),row("WhatsApp")]

class Names(unittest.TestCase):
    def test_image(self):
        for text in ("OPEN linkdin app","LinkedIn app","Open Link, Link","Open Linked In","Open app LINKDIN","open LINKEDin","Hey Jarvis, open LinkedIn app.","ＯＰＥＮ ＬｉｎｋｅｄＩｎ ａｐｐ","Open 𝑳𝒊𝒏𝒌𝒆𝒅𝑰𝒏","Open app linked-in"):
            with self.subTest(text=text):
                step,=planner.parse(text,DEFAULTS)
                self.assertEqual(step.action,"desktop_app")
                self.assertEqual(catalog.choose(APPS,step.target),LI)
    def test_transpose(self):
        for text,name in (("Open Spofity","Spotify"),("open telegrma app","Telegram"),("Open Discord.exe","Discord"),("WATSAPP app","WhatsApp")):
            item,=planner.parse(text,DEFAULTS)
            self.assertEqual(catalog.choose(APPS,item.target)[0],name)
    def test_conflict(self):
        with self.assertRaises(Problem): catalog.choose([row("Example One"),row("Example Two")],"Example")
        with self.assertRaises(Problem): catalog.choose(APPS,"xxxx")
    def test_search(self):
        self.assertIn("LinkedIn",catalog.listing(APPS,"linkdin").text)
    def test_web(self):
        for t in ("Open LinkedIn Web","Open WhatsApp Web"):
            self.assertEqual(planner.parse(t,DEFAULTS)[0].action,"browse")
    def test_alias(self):
        with tempfile.TemporaryDirectory() as d:
            e=Engine(Path(d),{})
            e.review=Mock()
            def do(txt):
                step,=planner.parse(txt,e.cfg)
                e.plan=[txt]
                return e.execute(step,False)
            with patch.object(windows,"run",return_value=LI+("",)) as launch:
                do("Save app alias Jobs for LinkedIn")
                self.assertIn("LinkedIn",do("List app aliases").text)
                do("Open app JOBS")
                self.assertEqual(launch.call_args.args[2],"LinkedIn")
                launch.return_value=LI+("changed",)
                with self.assertRaises(Problem): do("Open app Jobs")
                do("Forget app alias Jobs")
                self.assertNotIn("LinkedIn",do("List app aliases").text)
            e.journal.db.close()
    def test_reject(self):
        for text in ("open app ./demo.exe","open app Powershell","open app c:\\test.exe"):
            with self.assertRaises(Problem): planner.parse(text,DEFAULTS)
    def test_no_launch_before_review(self):
        with tempfile.TemporaryDirectory() as d,patch.object(windows,"run",return_value=LI+("",)) as win:
            e=Engine(Path(d),{})
            e.review=Mock(side_effect=Problem("cancel"))
            step,=planner.parse("OPEN linkdin app",e.cfg)
            e.plan=[step.describe()]
            with self.assertRaises(Problem): e.execute(step,False)
            self.assertIn("LinkedIn",e.review.call_args.args[0])
            win.assert_called_once()
            e.journal.db.close()
    def test_paths(self):
        import os
        from jarvis import surface
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,APPDATA=d,LOCALAPPDATA=d):
            for name in ('Spotify/Spotify.exe','Zoom/bin/Zoom.exe','Telegram Desktop/Telegram.exe','Discord/app-1.0.12/Discord.exe'):
                fn=Path(d)/name
                fn.parent.mkdir(parents=True,exist_ok=True)
                fn.touch()
                self.assertEqual(surface.installed_path(fn),fn.resolve())
            other=Path(d)/'Downloads'/'game.exe'
            other.parent.mkdir(exist_ok=True)
            other.touch()
            with self.assertRaises(Problem): surface.trusted_selection(other)
    def test_app_paths(self):
        import sys
        from jarvis import surface
        registry=MagicMock()
        registry.QueryInfoKey.return_value=(2,0,0)
        registry.EnumKey.side_effect=lambda root,i:["Spotify.exe","Other.exe"][i]
        registry.QueryValueEx.return_value=(r'"C:\Program Files\Spotify\Spotify.exe"',registry.REG_SZ)
        with patch.dict(sys.modules,winreg=registry),patch.object(catalog,"Path",__import__('pathlib').PureWindowsPath),patch.object(surface,"installed_path",side_effect=lambda p:p):
            rows=[]
            catalog.app_paths(rows)
            self.assertEqual(rows,[("Spotify","exe",r"C:\Program Files\Spotify\Spotify.exe")])
    def test_typed_and_voice(self):
        for source in ("keyboard","microphone"):
            with tempfile.TemporaryDirectory() as d, patch.object(windows,"run",side_effect=[LI+("",),Result("LinkedIn visible")]) as run:
                e=Engine(Path(d),{})
                e.review=Mock()
                e.ai=Mock(side_effect=AssertionError("No AI needed"))
                e.submit("LinkedIn app",source)
                e.thread.join(3)
                self.assertEqual(run.call_count,2)
                self.assertIn("LinkedIn visible",e.chat[-1]["text"])
                e.ai.assert_not_called()
                e.journal.db.close()
