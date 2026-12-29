"""One microphone owner in a child process. Streams only local text and status to JARVIS."""
import os
import re
import queue
import time
from pathlib import Path


def audio_format(sd,device=None):
    """Choose mono 16 kHz when available or use the device's native sample rate."""
    info=sd.query_devices(device,kind="input")
    failures=[]
    for rate in dict.fromkeys((16000,int(info["default_samplerate"]),48000,44100)):
        if not 8000<=rate<=192000:
            continue
        for channels in range(1,min(2,int(info["max_input_channels"]))+1):
            try:
                sd.check_input_settings(device=device,channels=channels,samplerate=rate,dtype="float32")
                return rate,channels
            except Exception as exc:
                failures.append(type(exc).__name__)
    raise RuntimeError("Unsupported input format")


def as_16k(samples,rate):
    import numpy as np
    if rate==16000:
        return samples
    size=round(len(samples)*16000/rate)
    return np.interp(np.arange(size)*rate/16000,np.arange(len(samples)),samples).astype("float32")


def transcript(parts):
    text=" ".join(p.text.strip() for p in parts if p.no_speech_prob<.65 and getattr(p,"avg_logprob",0)>-1.05).strip()
    words=re.findall(r"\w+",text.casefold())
    for n in range(3,len(words)//2+1):
        if any(words[i:i+n]==words[i+n:i+2*n] for i in range(len(words)-2*n+1)):
            return ""
    return text


def calibrate(model,samples,language):
    import numpy as np
    samples=np.asarray(samples,dtype=np.float32)
    if not len(samples) or not np.isfinite(samples).all(): return "No usable microphone data.",None
    peak=float(np.max(np.abs(samples)))
    level="Input peak %.1f%%. "%(peak*100)
    if peak<.001:
        return level+"Almost silent. Check the mute key, Windows input and microphone selection.",None
    blocks=samples[:len(samples)//480*480].reshape(-1,480)
    if len(blocks)<30: return level+"Incomplete recording. Try Test mic again.",None
    rms=np.sqrt(np.mean(blocks**2,axis=1))
    floor,voice=np.percentile(rms,[20,95])
    if voice<.00045 or voice<max(.0004,floor)*2.4 or sum(rms>max(.0004,floor*2.4))<7:
        return level+"Cannot separate speech from background sound. Check the selected mic and input volume. Pause briefly, then say Open Calculator once.",None
    samples=samples*min(20,.25/peak) if peak<.25 else samples
    parts,_=model.transcribe(samples,language=None if language=="auto" else language,
        beam_size=3,temperature=0.0,condition_on_previous_text=False,vad_filter=True,
        vad_parameters={"min_silence_duration_ms":350})
    text=transcript(parts)
    if not text:
        return level+"Speech unclear or repeated. Try a closer microphone. No settings changed.",None
    if re.findall(r"\w+",text.casefold())!=["open","calculator"]:
        return level+"Test heard: "+text[:160]+". For calibration say Open Calculator once in English. No command ran.",None
    gain=max(1.,min(12.,.018/float(voice),.002/max(float(floor),.00001)))
    return level+f"Test heard: Open Calculator. Listening gain {gain:.1f}x until microphone restart. Click Talk once and repeat to run it.",gain


def mic_report(model,samples,language):
    return calibrate(model,samples,language)[0]


def whisper(send,model_dir,language,threshold):
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    import numpy as np
    import sounddevice as sd
    from faster_whisper import WhisperModel
    from .voice import Segmenter
    alias=threshold[3] if isinstance(threshold,tuple) and len(threshold)>3 else ""
    threshold,selected,manual=threshold[:3] if isinstance(threshold,tuple) else (threshold,"",None)
    devices={str(i)+" · "+d["name"]:i for i,d in enumerate(sd.query_devices()) if d["max_input_channels"]>0}
    send(("devices",list(devices)))
    if selected and selected not in devices:
        raise ValueError("Input device missing")
    device=devices.get(selected)
    model=WhisperModel(str(model_dir),device="cpu",compute_type="int8",cpu_threads=4,local_files_only=True)
    rate,channels=audio_format(sd,device)
    audio=queue.Queue(145)
    def callback(indata,frames,timing,status):
        try:
            audio.put_nowait((time.monotonic(),indata[:,0].copy()))
        except queue.Full:
            pass
    seg=Segmenter()
    last_level=0
    armed=0
    trial=[]
    noise=.001
    gain=1.
    with sd.InputStream(device=device,channels=channels,samplerate=rate,dtype="float32",blocksize=round(rate*.03),callback=callback) as stream:
        send(("ready","Whisper"))
        while True:
            try:
                captured,frame=audio.get(timeout=3)
                if time.monotonic()-captured>2:
                    seg=Segmenter()
                    continue
            except queue.Empty:
                raise RuntimeError("No input frames") from None
            if not stream.active:
                raise RuntimeError("Disconnected microphone")
            level=float(np.sqrt(np.mean(frame*frame)))
            if time.monotonic()-last_level>.08:
                last_level=time.monotonic()
                send(("level",min(1.0,level*11)))
            if manual is not None and manual.value<0:
                if captured < -manual.value:
                    continue
                trial.append(frame)
                if captured+manual.value<5:
                    continue
                manual.value=0
                seg=Segmenter()
                armed=0
                send(("processing",True))
                try:
                    report,boost=calibrate(model,as_16k(np.concatenate(trial),rate),language)
                    if boost is not None:
                        gain=boost
                        noise=.001
                except Exception as exc:
                    report="Local recognition error: "+type(exc).__name__+". Run Setup-Voice.cmd."
                trial.clear()
                while True:
                    try: audio.get_nowait()
                    except queue.Empty: break
                send(("processing",False))
                send(("test",report))
                continue
            if manual is not None and manual.value>armed:
                armed=manual.value
                seg=Segmenter()
            if captured<armed:
                continue
            once=0<armed<=captured<armed+10
            level*=gain
            if not seg.frames and level<threshold/1000:
                noise=.96*noise+.04*min(level,noise*1.4)
            trigger=min(threshold/1000,.0025) if once else max(threshold/1000,noise*1.4)
            frames=seg.push(frame,level>trigger)

            if not frames:
                continue
            send(("processing",True))
            if once:
                manual.value=0
                armed=0
            samples=as_16k(np.concatenate(frames),rate)
            peak=float(np.max(np.abs(samples)))
            if 0<peak<.25:
                samples*=min(max(10,2*gain),.25/peak)
            parts,_=model.transcribe(samples,
                language=None if language=="auto" else language,
                beam_size=3 if once else 1,temperature=0.0,condition_on_previous_text=False,vad_filter=True,
                hotwords=(alias+", " if alias else "")+"Jarvis, Calculator, Notepad, Brave, Chrome, VS Code, PDF, WhatsApp, Spotify, Telegram, Zoom, Discord" if language=="en" else None,
                vad_parameters={"min_silence_duration_ms":350})
            text=transcript(parts)
            send(("processing",False))
            if text:
                send(("utterance",(text[:4001],captured-len(frames)*.03,captured)))
            else:
                send(("missed",True))


def system_speech(send,language):
    """Offline .NET Framework recognizer. Availability varies by installed speech packs."""
    import clr
    clr.AddReference("System.Speech")
    from System import TimeSpan
    from System.Speech.Recognition import SpeechRecognitionEngine, DictationGrammar
    languages=list(SpeechRecognitionEngine.InstalledRecognizers())
    candidates=[r for r in languages if language=="auto" or r.Culture.TwoLetterISOLanguageName==language]
    if not candidates:
        raise RuntimeError("No matching Windows speech pack")
    engine=SpeechRecognitionEngine(candidates[0])
    try:
        engine.LoadGrammar(DictationGrammar())
        engine.SetInputToDefaultAudioDevice()
        send(("ready","Windows Speech"))
        while True:
            result=engine.Recognize(TimeSpan.FromMilliseconds(900))
            send(("level",min(1.0,float(engine.AudioLevel)/100)))
            if result is not None and float(result.Confidence)>=.50:
                send(("text",str(result.Text)[:4001]))
    finally:
        engine.Dispose()


def listen_worker(pipe,folder,language,threshold):
    import sys
    if sys.stdout is None:
        sys.stdout=open(os.devnull,"w")
    if sys.stderr is None:
        sys.stderr=open(os.devnull,"w")
    os.environ.pop("OPENAI_API_KEY",None)
    os.environ.pop("JARVIS_WA_TOKEN",None)
    try:
        root=Path(folder)
        issue="Voice model missing"
        if all((root/f).is_file() for f in ("model.bin","tokenizer.json","config.json")):
            try:
                whisper(pipe.send,root,language,threshold)
                return
            except (BrokenPipeError,EOFError):
                return
            except Exception as exc:
                issue="Whisper "+type(exc).__name__
        if isinstance(threshold,tuple) and threshold[1]:
            pipe.send(("error",issue+" · Check the selected input or choose Windows default"))
            return
        pipe.send(("fallback",issue))
        try:
            system_speech(pipe.send,language)
        except Exception as exc:
            pipe.send(("error",issue+" / Windows Speech "+type(exc).__name__))
    except (BrokenPipeError,EOFError,OSError):
        pass
    finally:
        pipe.close()
