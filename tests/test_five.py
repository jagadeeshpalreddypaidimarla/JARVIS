from pathlib import Path
import http.client,json,threading,time,unittest,tempfile
from unittest.mock import patch,Mock
from jarvis import workflows,planner,network,studio,office,companion,documents
from jarvis.engine import Engine
from jarvis.voice import Voice
from jarvis.core import DEFAULTS,Step,Problem

class Five(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.p=Path(d.name)
        paths={n:self.p/n for n in ("Workspace","Documents","Downloads")}
        for p in paths.values(): p.mkdir()
        self.e=Engine(self.p,paths)
        self.addCleanup(self.e.journal.db.close)
        self.addCleanup(self.e.shutdown)
        self.e.review=Mock()
        self.e.online=True
        self.w=paths["Workspace"]
    def act(self,msg):
        step,=planner.parse(msg,self.e.cfg)
        self.e.plan=[step.describe()]
        return self.e.execute(step,False)
    def test_prompt(self):
        for text,types in [
            ("Open my Downloads folder and find the latest PDF",["open_file","latest"]),
            ("Take a screenshot and explain what is on my screen",["screenshot","describe_screen"]),
            ("Open VS Code and start my PersonalAI project",["project"]),
            ("Why is my laptop running slowly",["performance"]),
            ("Build me a complete AI-powered website and test it",["build_site"]),
            ("Prepare my complete hackathon project",["build_site"]),
            ("Close unnecessary applications",["restart_plan"]),
            ("Restart my computer after saving my work",["restart_plan"]),
            ("Check my laptop's performance",["performance"]),
            ("Open Chrome and search for the latest AI technologies",["search"])]:
            self.assertEqual([s.action for s in planner.parse(text,DEFAULTS)],types)
    def test_lists(self):
        self.act("Add task Study Java")
        self.assertIn("Study Java",self.act("My tasks").text)
        self.act("Complete task 1")
        self.assertNotIn("Study Java",self.act("My tasks").text)
        self.act("Remember I prefer English")
        self.assertIn("English",self.act("Show my memories").text)
        self.act("Forget memory 2")
        self.assertNotIn("English",self.act("Show my memories").text)
    def test_due(self):
        self.act("Remind me in 5 minutes to study")
        self.assertEqual(companion.due_now(self.e),[])
        with self.e.journal.db as db: db.execute("UPDATE personal SET due='2000-01-01'")
        self.assertEqual(companion.due_now(self.e),[(1,"study")])
        self.assertEqual(companion.due_now(self.e),[])
    def test_performance(self):
        self.assertIn("CPU",self.act("Check my laptop performance").text)
    @patch("jarvis.network.get_public",return_value="<p>Visible website contents for this test.</p>")
    def test_monitor(self,_):
        self.act("Watch https://example.com/ for changes")
        self.act("Start monitoring")
        self.assertTrue(self.e.companion.monitor)
        self.assertIsNotNone(self.e.companion.watch)
        self.e.emergency()
        self.assertFalse(self.e.companion.monitor)
        self.assertIsNone(self.e.companion.watch)
    def test_site(self):
        self.assertIn("Verified",self.act("Build an AI website named Study").text)
        self.assertTrue((self.w/"Study/index.html").is_file())
        with self.assertRaises(FileExistsError): self.act("Build an AI website named Study")
        (self.w/"Study/index.html").write_text("changed")
        with self.assertRaises(Problem): self.act("Test project Study")
    @patch('webbrowser.open')
    @patch('jarvis.network.model',return_value='Test reply')
    def test_local_server(self,ai,browser):
        studio.create(self.e,"Demo")
        self.act("Start server for Demo")
        server=self.e.companion.preview
        conn=http.client.HTTPConnection(server.host,timeout=3)
        conn.request("POST",server.url.split(server.host)[1]+"ask",body=b'{"topic":"Algorithms"}',headers={"Content-Type":"application/json","Origin":"http://"+server.host})
        self.assertEqual(json.loads(conn.getresponse().read())["text"],"Test reply")
        conn.close()
        self.e.emergency()
        self.assertIsNone(self.e.companion.preview)
        self.assertTrue(server.stop.is_set())
    def test_syntax(self):
        (self.w/"example.py").write_text("raise Exception('not executed')")
        self.assertIn("parsed",self.act("Check syntax example.py").text)
        (self.w/"example.py").write_text("if:")
        with self.assertRaises(Problem): self.act("Check syntax example.py")
    def test_permissions(self):
        with self.assertRaises(Problem): planner.parse("Add task Study",dict(DEFAULTS,changes=False))
        with self.assertRaises(Problem): planner.parse("Watch https://example.com",dict(DEFAULTS,mode="offline"))
        with self.assertRaises(Problem): planner.decode('{"steps":[{"action":"performance"}]}',DEFAULTS)
        with self.assertRaises(Problem): self.act("Build an AI website named ..")
    def test_copy(self):
        p=self.p/"Documents"/"Unit_1_OS.txt"
        p.write_text("one")
        (p.parent/"unit_2.txt").write_text("one")
        self.assertIn("1 duplicate groups",self.act("Find duplicates in Documents").text)
        self.act("Organize my notes from Documents")
        self.assertEqual(len(list(self.w.glob("Study-*/Unit-1/*.txt"))),1)
        self.assertTrue(p.is_file())
        self.act("Back up Documents")
        self.assertEqual(len(list(self.w.glob("Backup-*/Files/*.txt"))),2)
    def test_calendar(self):
        self.act("Schedule 2027-01-01 10:30 Project")
        self.assertIn("DTEND:20270101T113000",next(self.w.glob("*.ics")).read_text())
    def test_sheet(self):
        (self.w/"test.xlsx").write_bytes(documents.render(".xlsx","x\n2\n4"))
        import openpyxl
        b=openpyxl.Workbook()
        b.active.append([2])
        b.active.append([4])
        b.save(self.w/"test.xlsx")
        self.assertIn("mean 3",self.act("Analyze test.xlsx").text)
    def test_slides(self):
        try: import pptx
        except ImportError: self.skipTest("Optional Office support")
        self.e.ai=Mock(return_value=json.dumps({"slides":[dict(title="Topic",points=["Alpha","Beta"])]*3}))
        self.act("Create a presentation about algorithms")
        self.assertIn("Alpha",documents.extract(self.e.files.last,self.e.stop)[0])
    @patch("jarvis.network.research",return_value="Example research")
    def test_hackathon(self,_):
        self.e.ai=Mock(return_value="Draft project plan")
        self.act("Prepare hackathon project LearnAI about networks")
        self.assertTrue((self.w/"LearnAI/BRIEF.txt").exists())
        self.assertTrue(self.e.ai.call_args.kwargs["private"])
    @patch("jarvis.voice.Voice._tts")
    def test_hidden_wake(self,_):
        self.e.desktop=Mock(hidden=True)
        v=self.e.voice=Voice(self.e)
        v.tts_ok=True
        v.enabled=True
        v.speak=Mock()
        v._handle("Jarvis",False)
        v.speak.assert_called_once_with("Yes?")
        v._handle("hi",False)
        self.e.thread.join(2)
        self.assertIn("Hello",self.e.chat[-1]["text"])
        self.e.desktop.show.assert_not_called()
    @patch("jarvis.windows.run")
    def test_no_auto_restart(self,run):
        from jarvis.core import Result
        run.return_value=Result("windows")
        self.act("Restart my computer after saving my work")
        run.assert_called_once_with("windows",self.e.stop)
    def test_local_voice_answer(self):
        self.e.ai=Mock(return_value="A kernel manages resources.")
        self.e.submit("What is an OS kernel","microphone")
        self.e.thread.join(2)
        self.assertTrue(self.e.ai.call_args.kwargs["private"])
        self.e.review.assert_not_called()
        self.assertIn("kernel",self.e.chat[-1]["text"])
    def test_day(self):
        self.act("Remind me in fifteen minutes to revise")
        self.act("Remember I prefer afternoon sessions")
        self.e.ai=Mock(return_value="Suggested schedule")
        self.act("Plan my day")
        self.assertTrue(self.e.ai.call_args.kwargs["private"])
        self.assertIn("afternoon",self.e.ai.call_args.args[1])
        self.assertIn("revise",self.e.ai.call_args.args[1])
    def test_status(self):
        self.assertIn("Tray",self.act("Background status").speak)
    def test_watch_blocked(self):
        with self.assertRaises(Problem): self.act("Watch https://127.0.0.1/ for changes")
    def test_ics_refused(self):
        with self.assertRaises(Problem): self.act("Schedule 2027-11-01 11:00 Test\nATTENDEE:someone")
