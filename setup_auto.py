"""One-time interactive setup. This is never called by the voice command processor."""
from pathlib import Path
import os
import subprocess
import sys
import time

from jarvis.core import BASE,Journal
from jarvis.desktop import MUTEX,sign_in
from jarvis.models import installed,inventory

def ask(text):
    return input(text+" [Y/N] ").strip().casefold() in {"y","yes"}


def configure_model(cfg,only_ai=False):
    if not cfg["local"] and not only_ai:
        print("Local AI is disabled in your saved settings. Built-in commands are ready.")
        return
    binary=Path(os.environ["LOCALAPPDATA"])/"Programs/Ollama/ollama.exe"
    env={k:v for k,v in os.environ.items() if k.upper() not in {"OPENAI_API_KEY","JARVIS_WA_TOKEN"}}
    env["OLLAMA_HOST"]="127.0.0.1:11434"
    model=cfg["local_model"]
    names=inventory()
    if names is None and binary.is_file():
        app=binary.with_name("ollama app.exe")
        if app.is_file() and ask("Ollama is closed. Open the installed Ollama desktop app?"):
            subprocess.Popen([str(app)],cwd=app.parent,env=env,shell=False)
            for _ in range(16):
                time.sleep(.8)
                names=inventory()
                if names is not None:
                    break
    if names is None:
        print("Ollama is not responding. Built-in commands and voice don't need it.")
        print("For free-form questions, install and open Ollama from https://ollama.com/download/windows")
        print("Then run Setup-Local-AI.cmd. You can skip this for now.")
        return
    if not installed(model,names):
        print("The selected local model is missing:",model)
        if names:
            print("Installed models you can choose in Settings:",", ".join(names))
        if model!="qwen2.5:3b" or not binary.is_file():
            print("Choose an installed text model in Settings or pull the selected model in Ollama.")
            return
        if not ask("Download qwen2.5:3b for free-form questions now? This uses several GB of disk space."):
            return
        result=subprocess.run([str(binary),"pull","qwen2.5:3b"],cwd=binary.parent,env=env,shell=False,timeout=3600)
        if result.returncode or not installed(model,inventory() or []):
            print("The model download was not verified. Run Setup-Local-AI.cmd to retry later.")
            return
    print("Local text model detected:",model)
    if only_ai and binary.is_file() and not installed("moondream",inventory() or []):
        if ask("Also download moondream for local screen descriptions?"):
            subprocess.run([str(binary),"pull","moondream"],cwd=binary.parent,env=env,shell=False,timeout=3600)
            print("Vision model detected." if installed("moondream",inventory() or []) else "Vision model not verified.")


def main():
    import win32api,win32event,winerror
    only_ai="--models" in sys.argv
    handle=win32event.CreateMutex(None,False,MUTEX)
    if win32api.GetLastError()==winerror.ERROR_ALREADY_EXISTS:
        print("JARVIS is already running. Quit it from the tray or close the older version first.")
        return 1
    store=Journal(BASE)
    try:
        if not only_ai:
            store.remember_listening(True)
            try:
                if sign_in():
                    print("Starting JARVIS at sign-in is already enabled.")
                elif ask("Run JARVIS in the tray and listen automatically when you sign in to Windows?"):
                    sign_in(True)
                    print("Sign-in shortcut verified. Change this anytime in Settings.")
            except Exception as exc:
                print("Sign-in setup unavailable:",type(exc).__name__,"- use Settings after launch.")
        try:
            configure_model(store.get(),only_ai)
        except (OSError,subprocess.SubprocessError) as exc:
            print("Optional AI setup could not finish:",type(exc).__name__)
            print("Run Setup-Local-AI.cmd later. Built-in commands do not require Ollama.")
        if not only_ai:
            print("Starting JARVIS. Try 'Hey Jarvis, open Calculator' when Listening appears.")
    finally:
        store.db.close()
        win32api.CloseHandle(handle)
    return 0

if __name__=="__main__":
    sys.exit(main())
