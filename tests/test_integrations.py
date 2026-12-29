"""Adapter contracts with simulated Windows components. No real desktop changes."""
import io
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from jarvis import network, planner, windows
from jarvis.core import DEFAULTS, Problem, Result, Step, preferences, validate
from jarvis.engine import Engine


class Policy(unittest.TestCase):
    def test_routine(self):
        cfg=preferences({"routine":"Open Brave\nOpen Workspace\nFind my latest PDF"})
        self.assertEqual(planner.parse("run my routine",cfg),
                         [Step("launch","Brave"),Step("open_file","Workspace"),Step("latest","PDF")])

    def test_no_dynamic_routine(self):
        for value in ("","Type my text","Open unknown application","What is AI?","Run my routine","Open Chrome\n"*9):
            with self.assertRaises(Problem):
                preferences({"routine":value})

    def test_routine_rechecks_current_permissions(self):
        with self.assertRaises(Problem):
            planner.parse("Run my routine",preferences({"apps":False}))

    def test_cross_permissions(self):
        with self.assertRaises(Problem):
            validate([Step("open_file","Workspace")],{**DEFAULTS,"apps":False})
        with self.assertRaises(Problem):
            validate([Step("press","Calculator","One")],{**DEFAULTS,"screen":False})

    def test_whole_plan_preflight(self):
        with self.assertRaises(Problem):
            planner.parse("Open Notepad then set volume to 200",DEFAULTS)


class NativeContracts(unittest.TestCase):
    def setUp(self):
        self.gui=Mock()
        patched=patch.dict(sys.modules,{"win32gui":self.gui})
        patched.start()
        self.addCleanup(patched.stop)

    def test_already_open(self):
        with patch.object(windows,"windows",return_value=[(111,"notepad.exe","Untitled")]),patch.object(windows,"spawn") as spawn:
            self.assertTrue(windows.native("launch","Notepad").verified)
            spawn.assert_not_called()

    def test_launch_waits(self):
        with patch.object(windows,"windows",side_effect=[[],[],[(44,"code.exe","Code")]]),patch.object(windows,"spawn") as spawn:
            self.assertTrue(windows.native("launch","VS Code").verified)
            spawn.assert_called_once_with("VS Code")

    def test_duplicate_window_refusal(self):
        with patch.object(windows,"windows",return_value=[(1,"X","x"),(2,"Y","y")]):
            with self.assertRaises(Problem):
                windows.native("window","Chrome","close")
            self.gui.PostMessage.assert_not_called()

    def test_restore(self):
        self.gui.GetWindowPlacement.return_value=(0,1,0,0,0)
        with patch.object(windows,"one",return_value=1):
            self.assertTrue(windows.native("window","Edge","restore").verified)
        self.gui.ShowWindow.assert_called_once_with(1,9)

    def test_close_does_not_kill(self):
        self.gui.IsWindow.return_value=False
        with patch.object(windows,"one",return_value=22):
            self.assertTrue(windows.native("window","Notepad","close").verified)
            self.gui.PostMessage.assert_called_once_with(22,0x10,0,0)

    def test_browser(self):
        with patch.object(network,"address",return_value="93.184.216.34"),patch.object(windows,"spawn") as spawn,patch.object(windows,"until",return_value=False),patch.object(windows.time,"sleep"):
            result=windows.native("search","AI and ML","Brave")
            self.assertFalse(result.verified)
            spawn.assert_called_once_with("Brave","https://www.google.com/search?q=AI+and+ML")

    def test_button_filter(self):
        with patch.object(windows,"one",return_value=1),patch.object(windows,"tree") as tree:
            tree.return_value.descendants.return_value=[]
            with self.assertRaises(Problem):
                windows.native("press","Notepad","Save")

    def test_brightness(self):
        sbc=Mock()
        sbc.get_brightness.return_value=[39]
        with patch.dict(sys.modules,{"screen_brightness_control":sbc}):
            self.assertTrue(windows.native("brightness","40").verified)
            sbc.set_brightness.assert_called_once_with(40,display=0)

    def test_volume(self):
        module=Mock()
        endpoint=module.AudioUtilities.GetSpeakers.return_value.EndpointVolume
        endpoint.GetMasterVolumeLevelScalar.return_value=.42
        with patch.dict(sys.modules,{"pycaw":Mock(),"pycaw.pycaw":module}):
            self.assertTrue(windows.native("volume","42").verified)
            endpoint.SetMasterVolumeLevelScalar.assert_called_once_with(.42,None)

    def test_no_shell_or_key_inheritance(self):
        with patch.dict(os.environ,{"OPENAI_API_KEY":"test-value"}),patch.object(windows,"installed",return_value="fixed.exe"),patch.object(windows.subprocess,"Popen") as proc:
            windows.spawn("Brave","https://example.com")
            self.assertFalse(proc.call_args.kwargs["shell"])
            self.assertNotIn("OPENAI_API_KEY",proc.call_args.kwargs["env"])


class SessionFlows(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d=Path(folder.name)
        self.e=Engine(self.d,{"Workspace":self.d})
        self.addCleanup(self.e.journal.db.close)

    def execute(self,text):
        self.e.submit(text)
        deadline=time.monotonic()+10
        while self.e.busy and time.monotonic()<deadline:
            pending=self.e.state()["pending"]
            if pending:
                self.e.decide(pending["token"],True)
            self.e.thread.join(.02)
        self.assertFalse(self.e.busy)
        self.assertNotEqual(self.e.chat[-1]["role"],"warning",self.e.chat[-1])

    def test_convert(self):
        (self.d/"test.txt").write_text("Document body")
        self.execute("Convert test.txt to docx")
        self.execute("Read it")
        self.assertIn("Document body",self.e.chat[-1]["text"])

    def test_screenshot_and_vision(self):
        from PIL import Image
        stream=io.BytesIO()
        Image.new("RGB",(20,20),"navy").save(stream,"PNG")
        with patch.object(windows,"run",return_value=stream.getvalue()),patch.object(network,"model",return_value="A blue square") as model:
            self.execute("Take a screenshot")
            self.assertEqual(self.e.files.last.read_bytes(),stream.getvalue())
            self.execute("Describe image it")
            self.assertTrue(model.call_args.kwargs["image"])
            self.assertFalse(model.call_args.kwargs.get("cloud"))

    def test_private_question_stays_local(self):
        self.e.online=True
        self.e.configure({**DEFAULTS,"cloud":True})
        (self.d/"doc.txt").write_text("The correct answer is 42.")
        with patch.dict(os.environ,{"OPENAI_API_KEY":"test"}),patch.object(network,"model",return_value="42") as model:
            self.execute("Ask doc.txt: what is the answer?")
            self.assertFalse(model.call_args.kwargs.get("cloud"))
            self.assertIn("42",self.e.chat[-1]["text"])

    def test_changed_read_target(self):
        p=self.d/"protected.txt"
        p.write_text("sample")
        self.e.submit("Read protected.txt")
        for _ in range(100):
            pending=self.e.state()["pending"]
            if pending:
                break
            time.sleep(.01)
        self.assertTrue(pending)
        p.write_text("a different file")
        self.e.decide(pending["token"],True)
        self.e.thread.join(2)
        self.assertIn("changed during review",self.e.chat[-1]["text"])
        self.assertNotIn("a different file",str(self.e.chat))

    def test_expired_nonce(self):
        self.e.submit("Create a file named held.txt")
        for _ in range(100):
            pending=self.e.state()["pending"]
            if pending:
                break
            time.sleep(.01)
        self.assertTrue(pending)
        pending["expires"]=0
        with self.assertRaises(Problem):
            self.e.decide(pending["token"],True)
        self.e.emergency()
        self.e.thread.join(2)
        self.assertFalse((self.d/"held.txt").exists())


if __name__=="__main__":
    unittest.main()
