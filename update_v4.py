"""In-place V4 update with originals checked and preserved."""
import ctypes,hashlib,json,shutil
from pathlib import Path
from tkinter import Tk,filedialog
from datetime import datetime

BASE=Path(__file__).resolve().parent
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def install(root):
    if root==BASE or not (root/".venv/Scripts/python.exe").is_file():
        raise ValueError("Select the existing installed JARVIS 4.x, 5 or 6.x folder with Start.cmd and .venv.")
    manifest=json.loads((BASE/"changes.json").read_text())
    todo=[]
    for name,(old,new) in manifest.items():
        src=BASE/name
        dest=root/name
        if (not src.resolve().is_relative_to(BASE) or not dest.resolve().is_relative_to(root)
                or dest.is_symlink() or digest(src)!=new):
            raise ValueError("Unrecognized update. Extract the original ZIP again.")
        current=digest(dest) if dest.exists() else None
        if current==new: continue
        if current not in old: raise ValueError("Changed or missing original: "+name+". Keep your edits and use a separate install.")
        todo.append((src,dest,name,current))
    if not todo: return print("Already updated.")
    if input("Update "+str(root)+" and back up changed originals? Y/N ").strip().lower()!="y": return
    backup=root/("backup-before-7.1-"+datetime.now().strftime("%Y%m%d-%H%M%S"))
    backup.mkdir()
    for src,dest,name,old in todo:
        if old:
            (backup/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(dest,backup/name)
            if digest(backup/name)!=old: raise ValueError("Backup check failed.")
    done=[]
    try:
        for src,dest,name,old in todo:
            done.append((dest,name,old))
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(src,dest)
            if digest(dest)!=digest(src): raise ValueError("File verification failed.")
    except Exception:
        for dest,name,old in reversed(done):
            if old: shutil.copy2(backup/name,dest)
            else: dest.unlink(missing_ok=True)
        raise
    print("Update verified. Open Start.cmd in",root)
    print("Original files backed up in",backup)

if __name__=="__main__":
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    lock=kernel.CreateMutexW(None,False,r"Local\JarvisDeskDesktopInstance")
    if not lock or ctypes.get_last_error()==183:
        raise SystemExit("Quit JARVIS from the tray first, then retry.")
    dialog=Tk()
    dialog.withdraw()
    target=filedialog.askdirectory(title="Select your OLD installed JARVIS 4.x, 5 or 6.x folder containing Start.cmd")
    dialog.destroy()
    if target:
        try: install(Path(target).resolve())
        except (OSError,ValueError) as e: print("Update stopped:",e)
