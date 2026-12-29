import unittest
from unittest.mock import Mock
from types import SimpleNamespace
from jarvis.listener import calibrate,transcript
try: import numpy as np
except ImportError: np=None

@unittest.skipIf(np is None,"Voice optional")
class Quiet(unittest.TestCase):
    def audio(self):
        x=np.zeros(80000)
        x[16000:32000]=.003*np.sin(np.arange(16000)*.1)
        x[20000]=.013
        return x
    def model(self,text):
        m=Mock()
        m.transcribe.return_value=([SimpleNamespace(text=text,no_speech_prob=.1,avg_logprob=-.3)],None)
        return m
    def test_quiet(self):
        text,gain=calibrate(self.model("Open calculator."),self.audio(),"en")
        self.assertIn("1.3%",text)
        self.assertGreater(gain,1)
        self.assertLessEqual(gain,12)
    def test_repeat(self):
        text,gain=calibrate(self.model("I don't know if I can do it. I don't know if I can do it."),self.audio(),"en")
        self.assertIsNone(gain)
        self.assertIn("unclear",text)
    def test_noise(self):
        m=Mock()
        self.assertIsNone(calibrate(m,np.random.default_rng(3).normal(0,.003,80000),"en")[1])
        m.transcribe.assert_not_called()
    def test_wrong(self):
        self.assertIsNone(calibrate(self.model("Hello"),self.audio(),"en")[1])
