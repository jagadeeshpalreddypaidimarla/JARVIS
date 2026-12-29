"""Read-only diagnostics. Does not enable the mic, type, open other applications or alter settings."""
import importlib
import json
import os
from pathlib import Path
import platform
import sys
import threading
from http.client import HTTPConnection

from jarvis import windows
from jarvis.network import connected
from jarvis.voice import MODEL


def probe(name,fn):
    try:
        value=fn()
        print("OK     ",name, "" if value is None else str(value))
    except Exception as exc:
        print("CHECK  ",name,type(exc).__name__)


def voices():
    import win32com.client
    return str(win32com.client.Dispatch("SAPI.SpVoice").GetVoices().Count)+" SAPI voice(s)"


def mic():
    import sounddevice as sd
    from jarvis.listener import audio_format
    rate,channels=audio_format(sd)
    return f"Supported format {rate} Hz, {channels} channel(s)"


def ollama():
    c=HTTPConnection("127.0.0.1",11434,timeout=3)
    try:
        c.request("GET","/api/tags")
        models=json.loads(c.getresponse().read(200000))["models"]
        return ", ".join(m["name"] for m in models) or "No downloaded models"
    finally:
        c.close()


def webview2():
    for folder in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"):
        if not os.environ.get(folder):
            continue
        for p in (Path(os.environ[folder])/"Microsoft/EdgeWebView/Application").glob("*/msedgewebview2.exe"):
            if p.is_file():
                return p.parent.name
    raise FileNotFoundError()


def main():
    print(platform.platform(),sys.version.split()[0],platform.machine())
    if os.name!="nt":
        raise SystemExit("Run this check on Windows.")
    for m in ("webview","pystray","win32gui","psutil","pypdf","docx","openpyxl","PIL","pywinauto","screen_brightness_control","pycaw.pycaw"):
        probe(m,lambda:importlib.import_module(m).__name__)
    probe("WebView2 in a default location",webview2)
    probe("Network indicator",lambda:"online" if connected() else "offline")
    probe("Windows worker",lambda:windows.run("windows",threading.Event()).text.splitlines()[0])
    probe("Speech output",voices)
    print("Optional components")
    probe("Microphone format",mic)
    probe("Whisper package",lambda:importlib.import_module("faster_whisper").__version__)
    print("Voice model files", "present" if (MODEL/"model.bin").is_file() else "absent")
    print("OpenAI key", "configured" if os.environ.get("OPENAI_API_KEY") else "absent")
    print("Tesseract", "found" if (Path(os.environ["ProgramFiles"])/"Tesseract-OCR/tesseract.exe").is_file() else "optional, not found")
    probe("Ollama",ollama)
    for app in windows.EXES:
        probe(app,lambda:"installed" if windows.installed(app) else "unknown")
    print("CHECK for optional components can be ignored if you do not use them.")

if __name__=="__main__":
    main()
