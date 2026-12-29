import json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
from jarvis import storefront as st,planner,windows
from jarvis.core import DEFAULTS,Problem,Cancelled,Result
from jarvis.engine import Engine

PID="9ABCDEFGHIJK"
SEARCH=(0,"Name     Id            Version\n------------------\nSample Music  "+PID+"  Unknown\n")
INFO=(0,"Found Sample Music ["+PID+"]\nPublisher: Sample Ltd\nVersion: Unknown\n")
MISSING=(1,"")
LISTED=(0,"Sample Music "+PID+" 1.0")
INSTALL="Install Sample Music from Microsoft Store"

class Store(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.e=Engine(Path(d.name),{})
        self.addCleanup(self.e.journal.db.close)
        self.addCleanup(self.e.shutdown)
        self.e.online=True
        self.e.review=Mock()
        self.cmd=patch.object(st,"winget").start()
        self.uri=patch.object(st.os,"startfile",create=True).start()
        self.addCleanup(patch.stopall)
    def act(self,text):
        s,=planner.parse(text,self.e.cfg)
        self.e.plan=[s.describe()]
        return self.e.execute(s,False)
    def test_verbs(self):
        for msg,action in [("OPEN MICROSOFT STORE","store_home"),("open miscroft dstore","store_home"),("list microsoft store apps","store_list"),("Open store app Spotify","store_app"),("Open Spotify from Microsoft Store","desktop_app"),("Download Spotify","store_get"),("Download and install Spotify from Microsoft Store","store_get"),("Install and open Spotify","store_get_open"),("Download Spotify from Microsoft Store and open it","store_get_open"),("Search Microsoft Store for Spotify","store_search")]:
            s,=planner.parse(msg,DEFAULTS)
            self.assertEqual(s.action,action,msg)
            if action not in ("store_home","store_list"): self.assertEqual(s.target,"Spotify",msg)
            with self.assertRaises(Problem):planner.decode(json.dumps({"steps":[vars(s)]}),DEFAULTS)
    def test_search(self):
        self.assertFalse(self.act("Search Microsoft Store for C++").verified)
        self.uri.assert_called_once_with("ms-windows-store://search/?query=C%2B%2B")
        self.cmd.assert_not_called()
    def test_home(self):
        self.e.online=False
        self.act("Open Microsoft Store")
        self.uri.assert_called_once_with("ms-windows-store://home")
    def test_offline(self):
        self.e.cfg["mode"]="offline"
        with self.assertRaises(Problem):self.act(INSTALL)
        self.cmd.assert_not_called()
    def test_decline(self):
        self.cmd.side_effect=[SEARCH,INFO,MISSING]
        self.e.review.side_effect=[None,Cancelled("No")]
        with self.assertRaises(Cancelled):self.act(INSTALL)
        self.assertIn("Sample Ltd",self.e.review.call_args.args[1])
        self.assertEqual(self.cmd.call_count,3)
        self.uri.assert_not_called()
    def test_approved(self):
        self.cmd.side_effect=[SEARCH,INFO,MISSING,INFO,(0,""),LISTED]
        self.assertTrue(self.act(INSTALL).verified)
        self.assertEqual(self.cmd.call_args_list[4].args[:2],("install",PID))
        self.assertEqual(self.e.review.call_count,2)
    def test_changed(self):
        self.cmd.side_effect=[SEARCH,INFO,MISSING,(0,INFO[1].replace("Ltd","Changed"))]
        with self.assertRaises(Problem):self.act(INSTALL)
        self.assertNotIn("install",[x.args[0] for x in self.cmd.call_args_list])
    def test_ambiguous(self):
        self.cmd.return_value=(0,SEARCH[1]+"Sample Music   9ABCDEFGHIJL  Unknown")
        self.assertFalse(self.act(INSTALL).verified)
        self.assertEqual(self.cmd.call_count,1)
        self.uri.assert_called_once()
    def test_unavailable(self):
        self.cmd.side_effect=Problem("unavailable")
        self.assertFalse(self.act(INSTALL).verified)
        self.uri.assert_called_once()
    def test_unverified(self):
        self.cmd.side_effect=[SEARCH,INFO,MISSING,INFO,(0,""),MISSING]
        with patch.object(windows,"run") as run:
            self.assertFalse(self.act("Install and open Sample Music").verified)
            run.assert_not_called()
        self.uri.assert_called_once_with(st.link(pid=PID))
    def test_open(self):
        self.cmd.side_effect=[SEARCH,INFO,LISTED]
        with patch.object(windows,"run",side_effect=[("Sample Music","package","a",""),Result("Window verified")]) as run:
            self.assertTrue(self.act("Install and open Sample Music").verified)
            self.assertEqual(run.call_count,2)
        self.assertEqual(self.cmd.call_count,3)
    def test_reject(self):
        for q in ["https://foo.com","demo.exe","--source","pay money","a & b | dir","a/b.cmd"]:
            with self.assertRaises(Problem):st.query(q)
        with self.assertRaises(Problem):st.link(pid="x&abc")
    def test_xp(self):
        self.assertIn("XP9KHM4BK9FZ7Q",st.products("Name   XP9KHM4BK9FZ7Q  Unknown"))
    def test_no_publisher(self):
        self.cmd.side_effect=[SEARCH,(0,"Found Sample Music ["+PID+"]")]
        self.assertFalse(self.act(INSTALL).verified)
        self.assertEqual(self.cmd.call_count,2)
