"""Portable background-mode tests with simulated audio, tray, network and desktop devices."""
import http.client
import io
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from app import Bridge
from jarvis import network,models
from jarvis.core import DEFAULTS,Problem,Journal
from jarvis.desktop import Desktop
from jarvis.engine import Engine
from jarvis.listener import audio_format,as_16k
from jarvis.voice import Voice,intent


def simulated_input(pipe,folder,language,threshold):
    # Runs in another process, without opening a real microphone.
    pipe.send(("ready","Test microphone"))
    pipe.send(("text","Hey Jarvis, hi"))
    time.sleep(10)


def until(check,seconds=6):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        if check():
            return True
        time.sleep(.025)
    return False


class BackgroundTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.e=Engine(self.path,{"Workspace":self.path})
        self.addCleanup(self.e.journal.db.close)
        with patch.object(Voice,"_tts",lambda self:None):
            self.v=self.e.voice=Voice(self.e)
        self.addCleanup(self.e.shutdown)
        self.win=Mock()
        self.d=Desktop(self.e,self.win)
        self.b=Bridge(self.e)

    def test_greetings_use_no_provider(self):
        with patch.object(network,"model",side_effect=AssertionError("Unexpected AI call")) as call:
            for text in ("hi","hey","Hey Jarvis!","Hey Jarvis, hello.","Hi Jarvis","Hello","Can you hear me?","నమస్తే"):
                with self.subTest(text=text):
                    self.e.submit(text)
                    self.e.thread.join(3)
                    self.assertIn("Hello",self.e.chat[-1]["text"])
            call.assert_not_called()

    def test_stop_without_wake_or_during_speech(self):
        for command in ("Stop","Hey Jarvis stop!", "Emergency stop","stop listening"):
            self.assertEqual(intent(command)[0],"stop")
        self.assertEqual(intent("never stop reading")[0],"ignore")

    def test_saved_stop_and_late_transcript(self):
        with patch.object(self.v,"_listen"):
            self.v.start()
            self.assertTrue(self.e.journal.listening())
            generation=self.v.generation
            self.e.emergency()
            self.assertFalse(self.e.journal.listening())
            self.v._dispatch(generation,("text","Hey Jarvis create a folder named Late"))
            self.assertFalse((self.path/"Late").exists())
            self.assertFalse(self.e.busy)
            with patch.object(self.v,"start") as start,patch.object(threading.Thread,"start"),patch("jarvis.desktop.sign_in",return_value=True):
                self.d.start(True)
                start.assert_not_called()
            self.assertFalse(self.v.enabled)
            self.b.microphone()
            self.assertTrue(self.v.enabled)
            self.assertTrue(self.e.journal.listening())

    def test_remember_across_sessions(self):
        self.e.journal.remember_listening(True)
        second=Journal(self.path)
        try:
            self.assertTrue(second.listening())
            second.save(DEFAULTS)
            self.assertTrue(self.e.journal.listening())
            self.e.emergency()
            self.assertFalse(second.listening())
        finally:
            second.db.close()

    def test_settings_do_not_silence_mic(self):
        with patch.object(self.v,"_listen"):
            self.v.start()
            n=self.v.generation
            self.e.configure({**self.e.cfg,"review":True})
            self.assertEqual(self.v.generation,n)
            self.e.configure({**self.e.cfg,"language":"te"})
            self.assertGreater(self.v.generation,n)
            self.assertTrue(self.v.enabled)
            self.e.emergency()
            self.e.configure({**self.e.cfg,"language":"en"})
            self.assertFalse(self.v.enabled)
            self.assertFalse(self.e.journal.listening())

    def test_requested_autostart(self):
        self.e.journal.remember_listening(True)
        with patch.object(threading.Thread,"start"),patch("jarvis.desktop.sign_in",return_value=True):
            self.d.start(True)
            self.assertTrue(self.v.enabled)
            self.assertTrue(self.d.at_login)

    def test_close_hides_only_with_tray(self):
        self.assertTrue(self.d.closing())
        with self.assertRaises(Problem):
            self.d.hide()
        self.d.has_tray=True
        self.assertFalse(self.d.closing())
        self.d.process(self.d.requests.get_nowait())
        self.assertTrue(self.d.hidden)
        self.win.hide.assert_called_once()
        self.e.submit("Hey Jarvis, show dashboard")
        self.d.process(self.d.requests.get_nowait())
        self.win.show.assert_called_once()
        self.assertFalse(self.d.hidden)

    def test_quit_exits_and_retains_explicit_preference(self):
        self.e.journal.remember_listening(True)
        self.d.has_tray=True
        self.d.quit()
        self.assertTrue(self.d.closing())
        self.d.process(self.d.requests.get_nowait())
        self.win.destroy.assert_called_once()
        self.assertTrue(self.e.journal.listening())

    def test_review_interrupts_hidden_mode(self):
        self.d.hidden=True
        self.d.has_tray=True
        self.e.submit("Create a file named held.txt")
        self.d.process(self.d.requests.get(timeout=3))
        self.assertFalse(self.d.hidden)
        self.assertIsNotNone(self.e.pending)
        self.assertTrue(self.b.hide_window())
        self.assertFalse((self.path/"held.txt").exists())
        self.b.stop()
        self.e.thread.join(2)
        self.assertFalse((self.path/"held.txt").exists())
        self.assertFalse(self.e.busy)

    def test_login_switch(self):
        with patch("jarvis.desktop.sign_in",side_effect=[True,False]) as access:
            self.assertEqual(self.b.login(True),"")
            self.assertTrue(self.b.snapshot()["desktop"]["login"])
            self.b.login(False)
            self.assertFalse(self.b.snapshot()["desktop"]["login"])
            self.assertTrue(self.b.login("yes"))
            self.assertEqual(access.call_count,2)

    def test_retry_is_cancelled(self):
        with patch.object(self.v,"_session",return_value="input disappeared") as call:
            self.v.start()
            self.assertTrue(until(lambda:self.v.status=="Retrying microphone"))
            self.b.stop()
            self.assertTrue(until(lambda:not self.v.guard.locked()))
            self.assertEqual(call.call_count,1)
            self.assertEqual(self.v.status,"Muted")

    def test_real_child_lifecycle_without_hardware(self):
        with patch("jarvis.voice.listen_worker",simulated_input):
            self.v.start()
            try:
                self.assertTrue(until(lambda:any("Hello" in m["text"] for m in self.e.chat),12))
                self.assertEqual(self.v.backend,"Test microphone")
            finally:
                self.b.stop()
                self.assertTrue(until(lambda:not self.v.guard.locked(),4))
            self.assertFalse(self.e.journal.listening())

    def test_no_tray_capture_reveal(self):
        self.d.hidden=True
        self.d.capture(True)
        self.d.capture(False)
        self.win.show.assert_not_called()

    def test_packet_never_becomes_plan_on_stop(self):
        self.v.enabled=True
        self.v._dispatch(self.v.generation,("text","stop"))
        self.assertFalse(self.v.enabled)
        self.assertFalse(self.e.busy)
        self.assertTrue(self.e.stop.is_set())


class VoiceAndModelTests(unittest.TestCase):
    def test_native_input_rate(self):
        sd=Mock()
        sd.query_devices.return_value={"default_samplerate":48000,"max_input_channels":2}
        sd.check_input_settings.side_effect=[ValueError(),ValueError(),None]
        self.assertEqual(audio_format(sd),(48000,1))

    def test_audio_resample(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Optional voice package numpy unavailable")
        for rate in [44100,48000,16000]:
            samples=np.zeros(rate,dtype="float32")
            self.assertEqual(len(as_16k(samples,rate)),16000)

    def test_offline_when_no_service(self):
        with patch("http.client.HTTPConnection.request",side_effect=ConnectionRefusedError):
            self.assertEqual(models.status(DEFAULTS)["state"],"offline")

    def test_installed_models(self):
        with patch("http.client.HTTPConnection") as connection:
            response=connection.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=json.dumps({"models":[{"name":"qwen2.5:3b"},{"name":"remote:cloud"},{"name":"local:latest"},{"name":"secret","remote_host":"elsewhere"}]}).encode()
            names=models.inventory()
            self.assertEqual(names,["local:latest","qwen2.5:3b"])
            self.assertTrue(models.installed("local",names))
            self.assertEqual(models.status(DEFAULTS)["state"],"ready")
            self.assertEqual(models.status({**DEFAULTS,"local_model":"absent"})["state"],"missing")
            connection.assert_called_with("127.0.0.1",11434,timeout=2.5)

    def test_model_missing_404(self):
        with patch("http.client.HTTPConnection") as connection,patch("jarvis.models.inventory",return_value=[]):
            connection.return_value.getresponse.return_value.status=404
            with self.assertRaisesRegex(Problem,"qwen2.5:3b is missing"):
                network.model(DEFAULTS,"sys","hi",threading.Event())

    def test_ollama_disabled(self):
        with patch("jarvis.models.inventory") as search:
            self.assertEqual(models.status({**DEFAULTS,"local":False})["state"],"disabled")
            search.assert_not_called()

    def test_404_when_endpoint_missing(self):
        with patch("http.client.HTTPConnection") as connection,patch("jarvis.models.inventory",return_value=["qwen2.5:3b"]):
            connection.return_value.getresponse.return_value.status=404
            with self.assertRaisesRegex(Problem,"restart Ollama"):
                network.model(DEFAULTS,"sys","hello",threading.Event())

if __name__=="__main__":
    unittest.main()
