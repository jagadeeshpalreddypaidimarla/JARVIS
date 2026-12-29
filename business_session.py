"""Launch one session with credentials entered privately at the console."""
from getpass import getpass
import os,re,subprocess,sys
from pathlib import Path
import win32event,win32api,winerror
from jarvis.desktop import MUTEX

def main():
    lock=win32event.CreateMutex(None,False,MUTEX)
    running=win32api.GetLastError()==winerror.ERROR_ALREADY_EXISTS
    win32api.CloseHandle(lock)
    if running: return print("Quit JARVIS from the tray before starting a Business session.")
    print("For an authorized Meta WhatsApp Business Cloud API sender only. No personal WhatsApp passwords.")
    sender=input("Meta phone number ID (not your mobile number): ").strip()
    if not re.fullmatch("[0-9]{5,30}",sender): return print("Invalid sender ID.")
    token=getpass("Access token (hidden, this launch only): ").strip()
    if not token or not token.isascii() or any(ord(c)<33 or ord(c)>126 for c in token):
        return print("Invalid token.")
    base=Path(__file__).resolve().parent
    subprocess.Popen([str(Path(sys.executable).with_name("pythonw.exe")),str(base/"app.py")],cwd=base,
        env=dict(os.environ,JARVIS_WA_PHONE_ID=sender,JARVIS_WA_TOKEN=token))
    print("Launch requested. Check that the review says WhatsApp Business and shows your sender ID.")
if __name__=="__main__": main()
