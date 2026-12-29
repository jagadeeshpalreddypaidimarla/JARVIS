import io,sys,tempfile,time,unittest,json
from pathlib import Path
from unittest.mock import patch,Mock
from jarvis import accounts,planner,team,windows,advanced,network
from jarvis.core import Problem,Step,Result,preferences
from jarvis.engine import Engine
from jarvis.voice import Voice

class Six(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        dirs={k:self.root/k for k in ("Workspace","Documents","Downloads")}
        for p in dirs.values(): p.mkdir()
        self.e=Engine(self.root,dirs)
        self.addCleanup(self.e.journal.db.close)
        self.addCleanup(self.e.shutdown)
        self.w=dirs["Workspace"]
        self.e.id="test"
        self.e.review=Mock()
        self.e.online=True
        self.h=self.e.hub
    def act(self,q):
        item,=planner.parse(q,self.e.cfg)
        self.e.plan=[item.describe()]
        return self.e.execute(item,False)
    def test_registry(self):
        for k in advanced.RULES:
            self.e.plan=[k]
            with self.assertRaises(Problem): self.e.execute(Step(k),True)
    def test_config(self):
        self.assertEqual(preferences({"wake_alias":"Atlas"})["wake_alias"],"Atlas")
        for k in ({"specialist_model":"test-cloud"},{"wake_alias":"stop"},{"wake_alias":"*"}):
            with self.assertRaises(Problem): preferences(k)
    def test_wake(self):
        self.e.cfg["wake_alias"]="Atlas"
        v=Voice(self.e)
        with patch.object(self.e,"submit") as m:
            v._handle("hey atlasx open calculator",False)
            m.assert_not_called()
            v._handle("Hey Atlas, open Calculator",False)
            m.assert_called_once_with("open Calculator","microphone")
    def test_project(self):
        p=self.w/"main.py"
        p.write_text("import time\n# TODO write tests\nif :\n")
        self.e.cfg["local"]=False
        self.act("Plan project Workspace")
        self.assertIn("1 Python parse errors",self.act("Check integrity Workspace").text)
        p.write_text("import json\n# TODO something")
        self.assertIn("sample: 1",self.act("Check integrity Workspace").text)
        self.assertIn("TODO something",self.act("Search project Workspace for TODO").text)
    def test_team(self):
        self.act("Project note Test: Define release scope")
        self.e.ai=Mock(return_value="Advice")
        self.assertIn("Advice",self.act("Team review Test").text)
        self.assertEqual(self.e.ai.call_count,5)
        self.assertIn("Define release",self.e.ai.call_args_list[0].args[1])
        self.assertTrue(all(x.kwargs["private"] for x in self.e.ai.call_args_list))
        self.assertIn("Advice",self.act("Ask architect about Python").text)
    def test_model(self):
        self.e.cfg["specialist_model"]="coder"
        self.e.models["models"]=["coder:latest"]
        self.e.ai=Mock(return_value="backup")
        with patch.object(network,"model",side_effect=Problem("offline")):
            self.assertEqual(team.specialist(self.e,"Architect","Try",""),"backup")
    def test_knowledge(self):
        p=self.w/"notes.txt"
        p.write_text("Operating system scheduling")
        (self.w/"copy.txt").write_bytes(p.read_bytes())
        self.act("Index folder Workspace")
        self.assertIn("identical indexed",self.act("knowledge map").text)
        self.assertIn("notes.txt",self.act("search knowledge scheduling").text)
        self.e.ai=Mock(return_value="bad [99]")
        self.assertFalse(self.act("Ask my documents about scheduling").verified)
        self.e.ai.return_value="ok [1]"
        self.assertTrue(self.act("Ask my documents about scheduling").verified)
        p.write_text("new")
        self.assertNotIn("notes.txt",self.act("search knowledge scheduling").text)
        self.act("Clear knowledge index")
        self.assertFalse(self.h.all("docs"))
    def test_cards(self):
        (self.w/"study.txt").write_text("Algorithms are steps.")
        self.act("Index folder Workspace")
        self.e.ai=Mock(return_value=json.dumps({"cards":[dict(question="What?",answer="Steps",source=1)]}))
        self.act("Make flashcards about algorithms")
        self.assertIn("What?",self.act("quiz me").text)
        with self.assertRaises(Problem): self.act("card correct")
        self.assertIn("Steps",self.act("Reveal answer").text)
        self.act("card again")
        self.assertIn("No cards due",self.act("quiz me").text)
    def test_workflow(self):
        self.act("Save workflow Study: What time is it then My tasks")
        self.assertIn("2.",self.act("Test workflow Study").text)
        self.assertFalse(self.h.all("runs"))
        self.assertTrue(self.act("Run workflow Study").verified)
        self.assertEqual(self.h.read("runs","study")["state"],"complete")
        with self.assertRaises(Problem): self.act("Resume workflow Study")
    def test_recovery(self):
        self.act("Save workflow Daily: What time is it then My tasks")
        self.h.put("runs","daily",dict(next=1,state="between",version=1))
        self.act("Save workflow Daily: What time is it")
        self.assertIn("2.",self.act("Resume workflow Daily").text)
    def test_schedule(self):
        self.act("Save workflow Daily: What time is it")
        with self.assertRaises(Problem): self.act("Schedule workflow Daily every 2 minutes")
        self.act("Schedule workflow Daily every 10 minutes")
        self.h.timer=("daily",0,600,1)
        self.h.tick()
        self.e.thread.join(3)
        self.assertEqual(self.h.read("runs","daily")["state"],"complete")
        self.act("Save workflow Daily: My tasks")
        self.assertIsNone(self.h.timer)
        self.act("Schedule workflow Daily every 10 minutes")
        self.e.emergency()
        self.assertIsNone(self.h.timer)
    def test_failure_halts(self):
        self.act("Save workflow Daily: Open Calculator then My tasks")
        with patch.object(windows,"run",return_value=Result("unknown",False)):
            self.assertFalse(self.act("Run workflow Daily").verified)
        self.assertEqual(self.h.read("runs","daily")["next"],0)
    def test_denials(self):
        for x in ("Send money","Run workflow Demo","Install VLC","Buy a phone","Check google calendar","Open https://example.com"):
            with self.assertRaises(Problem): self.act("Save workflow Demo: "+x)
        self.act("Save workflow Demo: Open Calculator")
        self.e.cfg["apps"]=False
        with self.assertRaises(Problem): self.act("Run workflow Demo")
    def test_screen(self):
        from PIL import Image
        def frame(c):
            buf=io.BytesIO()
            Image.new("RGB",(5,5),c).save(buf,"PNG")
            return buf.getvalue()
        with patch.object(windows,"run",side_effect=[frame("black"),frame("white")]):
            self.act("Screen baseline")
            self.assertIn("100.000%",self.act("Compare screen").text)
        self.act("Forget screen")
        self.assertIsNone(self.h.screen)
    def test_watch(self):
        self.act("watch downloads")
        (self.root/"Downloads"/"sample.pdf").write_bytes(b"dummy")
        with patch.object(self.e.companion,"alert") as m:
            self.h.tick()
            m.assert_called_once()
        self.assertEqual(self.h.queued,"sample.pdf")
        with patch("jarvis.documents.read_document",return_value=("Java",False)):
            self.act("sort new PDF")
        self.assertTrue((self.w/"Programming-sample.pdf").is_file())
        self.act("stop watching downloads")
        self.assertIsNone(self.h.pdf)
    def test_cal(self):
        a,=planner.parse("Check Google Calendar",self.e.cfg)
        self.assertEqual(accounts.service_for(a),"calendar")
        event=dict(start={"dateTime":"2027-01-01T10:00:00Z"},end={"dateTime":"2027-01-01T11:00:00Z"})
        with patch.object(accounts,"call",side_effect=[{"id":"me"},{"items":[event,event]}]):
            self.assertIn("overlap",accounts.operate(None,a,self.e.stop,"me").text)
        with patch.object(accounts,"call",return_value={"id":"other"}):
            with self.assertRaises(Problem): accounts.operate(None,a,self.e.stop,"me")
    def test_expenses(self):
        p=self.w/"test.csv"
        p.write_text("date,category,amount\n2026-12-14,Food,20.50\n2026-12-15,Food,2.25")
        self.assertIn("Food  22.75",self.act("Analyze expenses test.csv").text)
        p.write_text("date,category,amount\n2026-12-14,Food,NaN")
        with self.assertRaises(Problem): self.act("Analyze expenses test.csv")
    def test_inventory(self):
        with patch.object(windows,"isolated",side_effect=[["a"],["b"]]):
            self.act("Check startup")
            self.assertIn("1 new rows",self.act("Check startup").text)
    def test_snapshot_structure(self):
        (self.w/"main.py").write_text("print(1)")
        fake=Mock()
        fake.CryptProtectData.side_effect=lambda b,*_:b
        fake.CryptUnprotectData.side_effect=lambda b,*_:("",b)
        with patch.dict(sys.modules,win32crypt=fake):
            self.act("Secure backup Workspace")
            self.act("Restore snapshot "+next(self.w.glob("*.jbackup")).name)
            self.assertEqual(next(self.w.glob("Recovered-*/main.py")).read_text(),"print(1)")
    def test_sheet(self):
        with patch.object(network,"research",return_value="header\n\nTitle\nText\nhttps://en.wikipedia.org/?curid=1"):
            self.act("Research spreadsheet Java, Python")
        self.assertTrue(next(self.w.glob("*.xlsx")).is_file())
    def test_meeting(self):
        (self.w/"sample.wav").write_bytes(b"dummy")
        with patch.object(windows,"isolated",return_value="[00:00] Hello"):
            self.act("Transcribe recording sample.wav")
        self.e.ai=Mock(return_value="Draft")
        self.assertIn("Draft",self.act("Meeting summary "+next(self.w.glob("Transcript*.txt")).name).text)
    def test_self(self):
        self.assertTrue(self.act("Self check").verified)
        self.e.cfg["telemetry"]=True
        self.h.sample()
        self.assertTrue(self.e.state()["hub"]["metrics"])
        self.e.configure(dict(self.e.cfg,telemetry=False))
        self.assertFalse(self.h.metrics)
    def test_layout(self):
        with patch.object(windows,"isolated",side_effect=[[[30,40,500,500],[]],[[10,10,600,600],[]],True,False]):
            self.act("Save layout Study: Notepad, Calculator")
            self.assertFalse(self.act("Restore layout Study").verified)
            self.e.cfg["screen"]=False
            with self.assertRaises(Problem): self.act("Restore layout Study")
    def test_wake_manual(self):
        with patch.object(Voice,"_tts"):
            v=Voice(self.e)
            v.manual=Mock()
            v._handle("Jarvis",False)
            self.assertEqual(v.manual.value,v.armed)
            self.assertGreater(v.until,time.monotonic())
    def test_papers(self):
        with patch.object(network,"get_public",return_value={"message":{"items":[{"DOI":"10.0000/demo","title":["Paper"]}]}}):
            self.assertIn("Paper",self.act("Find papers on scheduling").text)
    def test_readonly_github(self):
        with patch.object(network,"get_public",side_effect=[[],[],{"workflow_runs":[{"name":"Build","conclusion":"success"}]}]):
            self.assertIn("Build",self.act("Github activity example/demo").text)
    def test_popup(self):
        with patch("jarvis.hub.window_ids",side_effect=[{1},{1,2}]),patch.object(self.e.companion,"alert") as m:
            self.act("watch popups")
            self.h.tick()
            m.assert_called_once()
        self.act("stop watching popups")
        self.assertIsNone(self.h.popups)
    def test_proposed_flow(self):
        self.e.ai=Mock(return_value='{"steps":["Open Calculator","My tasks"]}')
        with patch.object(windows,"run") as launch:
            self.act("Design workflow Focus for studying")
            self.assertEqual(self.e.review.call_count,2)
            self.assertEqual(len(self.h.recipe("Focus")["steps"]),2)
            launch.assert_not_called()
        self.e.ai.return_value='{"steps":["Install VLC"]}'
        with self.assertRaises(Problem): self.act("Design workflow Test for media")
        self.assertIsNone(self.h.read("recipes","test"))
    def test_custom_role(self):
        self.act("Create agent Tutor: Explain difficult terms")
        self.assertIn("tutor",self.act("List agents").text)
        self.e.ai=Mock(return_value="Read the chapter.")
        self.assertIn("chapter",self.act("Consult Tutor about learning").text)
        with self.assertRaises(Problem): self.act("Create agent Testing: Other")
    def test_analytics(self):
        for i in range(2): self.e.journal.record("r","launch","failed",.25)
        self.assertIn("repeated issue",self.act("Workflow analytics").text)
