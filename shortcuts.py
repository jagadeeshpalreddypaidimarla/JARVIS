"""Create or repair only shortcuts bearing this application's description."""
from pathlib import Path
import sys
from jarvis.desktop import ROOT,OWNER

LABEL="JARVIS 4 - desktop assistant"

def repair(link,location,owner,args):
    binary=Path(sys.executable).with_name("pythonw.exe")
    if not binary.is_file() or location.is_symlink():
        raise ValueError("Invalid launcher or destination")
    if location.exists() and link.Description!=owner:
        raise ValueError("This shortcut belongs to another program")
    link.TargetPath=str(binary)
    link.Arguments=args
    link.WorkingDirectory=str(ROOT)
    link.Description=owner
    link.IconLocation=str(binary)+",0"
    link.Save()

def main():
    import win32com.client
    from win32com.shell import shell,shellcon
    ws=win32com.client.Dispatch("WScript.Shell")
    def path(k,name):
        return Path(shell.SHGetFolderPath(0,k,None,0))/(name+".lnk")
    args='"'+str(ROOT/"app.py")+'"'
    items=[(path(k,"JARVIS 4"),LABEL,args) for k in (shellcon.CSIDL_DESKTOPDIRECTORY,shellcon.CSIDL_PROGRAMS)]
    old=path(shellcon.CSIDL_STARTUP,"JARVIS Desktop")
    if old.is_file() and not old.is_symlink() and ws.CreateShortcut(str(old)).Description==OWNER:
        if input("Point the existing JARVIS sign-in shortcut to this version? [Y/N] ").lower().strip()=="y":
            items.append((old,OWNER,args+" --signin"))
    for dest,owner,params in items:
        try:
            repair(ws.CreateShortcut(str(dest)),dest,owner,params)
            saved=ws.CreateShortcut(str(dest))
            if not dest.is_file() or saved.Arguments!=params or Path(saved.TargetPath)!=Path(sys.executable).with_name("pythonw.exe"):
                raise ValueError("Verification failed")
            print("Verified shortcut:",dest)
        except Exception as e:
            print("Could not verify shortcut",dest.name,type(e).__name__,"- use Start.cmd")
if __name__=="__main__":
    main()
