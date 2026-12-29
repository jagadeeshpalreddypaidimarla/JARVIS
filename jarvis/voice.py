"""Opt-in, in-memory microphone and interruptible Windows speech."""
import os
import multiprocessing as mp
import queue
import re
import threading
import time
from collections import deque

from .core import BASE, Problem, redact
from .listener import listen_worker
from .planner import STOP, normalize

from pathlib import Path
ACCURACY=Path(__file__).resolve().parents[1]/"use-small.flag"
MODEL=BASE/"Speech"/("small" if ACCURACY.is_file() else "base")
WAKE=re.compile(r"^\s*(?:(?:hey|hi|okay|ok|hello|हेलो|हे|హే)[\s,.!]+)?(?:jarvis|jarves|jarv[ie]s|jar vus|jar vis|जार्विस|जारविस|జార్విస్)(?=$|[\s,.!?:-])[\s,.!?:-]*",re.I)


def intent(text,follow=False,speaking=False):
    text=text.strip()
    # A near match can greet, but cannot arm a command or unlock actions.
    if not speaking and re.fullmatch(r"(?i)(?:hey[ ,]+)?(?:angelvis|jarviss|jervis)[\s,.!]+(?:hi|hello|hey)[.?! ]*",text):
        return "command","hi"
    matched=WAKE.match(text)
    payload=text[matched.end():] if matched else text
    if normalize(payload).casefold() in STOP and (matched or follow or speaking or normalize(payload).lower() in {"stop","stop now","stop jarvis","stop listening","emergency stop"}):
        return "stop",""
    if speaking and not matched:
        return "ignore",""
    if not matched and not follow:
        return "ignore",""
    if not payload:
        return "wake",""
    return "command",payload


class Segmenter:
    """30 ms frames with pre-roll and a bounded silence tail."""
    def __init__(self):
        self.before=deque(maxlen=10)
        self.frames=[]
        self.loud=self.quiet=0

    def push(self,block,active):
        if not self.frames:
            self.before.append(block)
            self.loud=self.loud+1 if active else 0
            if self.loud>=3:
                self.frames=list(self.before)
                self.before.clear()
            return
        self.frames.append(block)
        self.quiet=0 if active else self.quiet+1
        if active:
            self.loud+=1
        if self.quiet>=13 or len(self.frames)>=550:
            frames=self.frames if self.loud>=6 else None
            self.frames=[]
            self.quiet=self.loud=0
            return frames


class Voice:
    def __init__(self,engine):
        self.engine=engine
        self.enabled=False
        self.level=0.0
        self.until=0
        self.generation=0
        self.status="Muted"
        self.speaking=False
        self.voices=[]
        self.speech=queue.Queue()
        self.tts_ok=False
        self.backend=""
        self.issue=""
        self.cancel=threading.Event()
        self._speech_epoch=0
        self.devices=[]
        self.feedback=""
        self.armed=0
        self.last_spoken=0
        self.started_speech=0
        self.manual=None
        self.testing=False
        self.zero_since=None
        self.peak=0
        self.guard=threading.Lock()
        threading.Thread(target=self._tts,daemon=True).start()

    def state(self):
        return dict(voice_model=MODEL.name,testing=self.testing,devices=self.devices,feedback=("Tap Talk once again to retry." if self.armed and self.until<time.monotonic() else self.feedback),peak=self.peak,on=self.enabled,level=self.level,status=self.status,backend=self.backend,issue=self.issue,
                    awake=self.enabled and time.monotonic()<self.until,
                    speaking=self.speaking,voices=list(self.voices),tts=self.tts_ok,installed=(MODEL/"model.bin").is_file())

    def interrupt(self):
        self._speech_epoch+=1
        if self.tts_ok:
            self.speech.put(None)

    def speak(self,text):
        if self.tts_ok and self.engine.cfg["speech"] and not self.engine.stop.is_set():
            self.speech.put((self._speech_epoch,redact(text)[:420]))

    def follow(self):
        if self.enabled and self.engine.cfg["follow"]:
            self.until=time.monotonic()+10

    def mute(self,remember=True):
        with self.engine.lock:
            self.generation+=1
            self.cancel.set()
            self.enabled=False
            self.backend=""
            self.issue=""
            self.until=0
            self.level=0
            self.status="Muted"
            self.armed=0
            self.feedback=""
            self.testing=False
            self.peak=0
            self.interrupt()
            if remember:
                self.engine.journal.remember_listening(False)

    def listen(self):
        with self.engine.lock:
            if self.enabled:
                self.mute()
            else:
                self.start()

    def start(self,remember=True):
        with self.engine.lock:
            if self.enabled:
                return
            if remember:
                self.engine.journal.remember_listening(True)
            self.enabled=True
            self.generation+=1
            self.cancel=threading.Event()
            self.status="Starting microphone"
            self.issue=""
            if not self.engine.busy:
                if self.engine.stop.is_set(): self.engine.stop=threading.Event()
                self.engine.current="Ready"
            threading.Thread(target=self._listen,args=(self.generation,self.cancel),daemon=True).start()

    def test_input(self):
        with self.engine.lock:
            if self.engine.busy or self.backend!="Whisper" or not self.enabled or self.manual is None:
                raise Problem("Wait for Whisper to be ready and finish any active task.")
            self.interrupt()
            self.until=self.armed=0
            self.testing=True
            self.feedback="Pause 1 second. Say Open Calculator once. Test only."
            self.manual.value=-time.monotonic()

    def talk(self):
        with self.engine.lock:
            if self.testing:
                raise Problem("Finish the microphone test first.")
            if self.engine.busy:
                raise Problem("A task is active. Stop it first.")
            if not self.enabled or not self.backend:
                raise Problem("Resume listening and wait for the microphone to be ready.")
            self.interrupt()
            self.armed=time.monotonic()
            self.until=self.armed+10
            if self.manual is not None:
                self.manual.value=self.armed
            self.feedback="Speak one command now, without Hey Jarvis."
            if self.engine.desktop:
                self.engine.desktop.show()

    def restart(self):
        with self.engine.lock:
            self.mute(remember=False)
            self.start(remember=False)

    def _tts(self):
        if os.name!="nt":
            return
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            speaker=win32com.client.Dispatch("SAPI.SpVoice")
            available=speaker.GetVoices()
            tokens={available.Item(i).GetDescription():available.Item(i) for i in range(available.Count)}
            self.voices=list(tokens)
            default=speaker.Voice
            self.tts_ok=True
            while True:
                try:
                    msg=self.speech.get(timeout=.09)
                except queue.Empty:
                    if self.speaking and speaker.WaitUntilDone(0):
                        self.speaking=False
                        self.last_spoken=time.monotonic()
                        self.follow()
                    continue
                if msg is None:
                    speaker.Speak("",1|2|16)
                    self.speaking=False
                else:
                    epoch,msg=msg
                    if epoch!=self._speech_epoch:
                        continue
                    speaker.Voice=tokens.get(self.engine.cfg["voice"],default)
                    self.started_speech=time.monotonic()
                    self.speaking=True
                    speaker.Speak(msg,1|2|16)
        except Exception:
            self.tts_ok=False
            self.speaking=False
            self.engine.say("system","Windows SAPI speech unavailable. Text responses remain enabled.")

    def _handle(self,text,was_speaking):
        alias=self.engine.cfg.get("wake_alias","")
        if isinstance(alias,str) and alias:
            text=re.sub(r"(?i)^\s*hey[ ,]+"+re.escape(alias)+r"(?=$|[\s,.!?:-])","Hey Jarvis",text)
        kind,command=intent(text,time.monotonic()<self.until,was_speaking or self.speaking)
        if kind=="ignore":
            self.feedback="Speech detected. Try Talk once and say Open app followed by the name."
            return
        if kind=="stop":
            self.engine.emergency()
        elif kind=="wake":
            self.feedback="Wake word heard. Speak your command."
            self.armed=time.monotonic()
            self.interrupt()
            self.until=self.armed+10
            if self.manual is not None: self.manual.value=self.armed
            if self.tts_ok and self.engine.cfg["speech"]:
                self.speak("Yes?")
            elif os.name=="nt" and self.engine.cfg["speech"]:
                try:
                    import winsound
                    winsound.MessageBeep()
                except (OSError,RuntimeError):
                    pass
        elif kind=="command" and self.engine.busy:
            self.feedback="Already working. Say Stop to cancel."
            if self.engine.pending and self.engine.desktop:
                self.engine.desktop.attention()
        elif kind=="command" and not self.engine.busy:
            self.interrupt()
            self.until=0
            self.armed=0
            self.feedback="Command received. Check the conversation."
            try:
                self.engine.submit(command,"microphone")
            except Problem as exc:
                self.engine.say("warning",str(exc))

    def _dispatch(self,version,event):
        # Stop takes the same lock, so a late transcript cannot unmute or launch a task.
        with self.engine.lock:
            if version!=self.generation or not self.enabled:
                return
            kind,value=event
            if kind=="test":
                self.testing=False
                self.feedback=redact(value)
                self.engine.say("system",self.feedback)
                return
            if self.testing and kind in {"utterance","text","missed"}:
                return
            if kind=="devices":
                self.devices=value
            elif kind=="missed":
                self.feedback="Speech unclear. Try Talk once or change your microphone."
            elif kind=="utterance":
                text,start,end=value
                if self.armed and end<self.armed:
                    return
                echo=self.started_speech and end>=self.started_speech and (self.speaking or start<self.last_spoken)
                if echo and intent(text,False,True)[0]!="stop" and not WAKE.match(text):
                    return
                pending=self.engine.pending
                if isinstance(pending,dict) and pending.get("phrase") and WAKE.match(text.strip()):
                    from .messages import exact
                    phrase=WAKE.sub("",text.strip())
                    if normalize(phrase).lower() in STOP:
                        self.engine.emergency()
                        return
                    if start>=pending["created"] and not echo and not self.speaking and exact(phrase,pending["phrase"]):
                        try:
                            self.engine.decide(pending["token"],True)
                        except Problem:
                            self.feedback="Review expired. Check before retrying."
                    else:
                        self.feedback="Wait for silence. Repeat the full phrase shown, or cancel."
                    return
                self._handle(text,self.speaking)
            elif kind=="ready":
                self.backend=value
                self.status="Listening"
                self.issue="" if value=="Whisper" else "Using Windows Speech. Run Setup-Voice.cmd for Whisper."
            elif kind=="level":
                if not value:
                    if self.zero_since is None: self.zero_since=time.monotonic()
                    elif time.monotonic()-self.zero_since>6 and not self.testing and self.backend=="Whisper":
                        self.feedback="No input signal. Check the mic mute key, then choose another input in Settings."
                else:
                    self.zero_since=None
                    if self.feedback.startswith("No input signal"): self.feedback="Signal detected. Try Test mic."
                self.level=value
                self.peak=max(value,self.peak*.82)
            elif kind=="processing":
                self.status="Transcribing" if value else "Listening"
            elif kind=="fallback":
                self.status="Trying Windows Speech"
                self.backend=""
            elif kind=="text":
                self._handle(value,self.speaking)

    def _session(self,version,cancel):
        ctx=mp.get_context("spawn")
        reader,writer=ctx.Pipe(duplex=False)
        cfg=self.engine.cfg
        self.manual=ctx.RawValue("d",0.0)
        child=ctx.Process(target=listen_worker,args=(writer,str(MODEL),cfg["language"],(cfg["sensitivity"],cfg["mic_device"],self.manual,cfg.get("wake_alias",""))),daemon=True)
        try:
            child.start()
            writer.close()
            deadline=time.monotonic()+75
            while not cancel.is_set():
                if reader.poll(.08):
                    kind,value=reader.recv()
                    if kind=="error":
                        return value
                    deadline=time.monotonic()+(90 if kind in ("processing","fallback") else 30)
                    self._dispatch(version,(kind,value))
                elif time.monotonic()>deadline:
                    return "Microphone stopped responding"
                elif not child.is_alive():
                    return "Voice worker exited"
            return ""
        finally:
            reader.close()
            writer.close()
            if child.pid is not None:
                if child.is_alive():
                    child.terminate()
                child.join(2)
                if child.is_alive():
                    child.kill()
                    child.join(1)
                if not child.is_alive():
                    child.close()

    def _listen(self,version,cancel):
        with self.guard:
            failures=0
            while not cancel.is_set():
                began=time.monotonic()
                try:
                    issue=self._session(version,cancel)
                except Exception as exc:
                    issue="Voice worker "+type(exc).__name__
                with self.engine.lock:
                    if cancel.is_set() or version!=self.generation:
                        return
                    if time.monotonic()-began>60:
                        failures=0
                    delay=(4,10,20,45,60)[min(failures,4)]
                    self.level=0
                    self.backend=""
                    self.testing=False
                    self.status="Retrying microphone"
                    self.issue=issue+". Check Windows input, microphone permissions and Setup-Voice.cmd."
                    if not failures:
                        self.engine.say("warning",self.issue+" Retrying automatically. Stop cancels retries.")
                        if self.engine.desktop and self.engine.desktop.hidden:
                            self.engine.desktop.show()
                    failures+=1
                cancel.wait(delay)
