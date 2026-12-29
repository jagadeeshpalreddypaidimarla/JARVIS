from tkinter import Tk,filedialog
from jarvis import surface as s
from jarvis.core import Problem
import json,re

def main():
    root=Tk()
    root.withdraw()
    raw=filedialog.askopenfilename(title="Choose a trusted installed app (main EXE, not an installer)",filetypes=[("Application","*.exe")])
    root.destroy()
    if not raw: return
    p=s.trusted_selection(raw)
    d=s.apps()
    name=input("Choose a short English name: ").strip().lower()
    if name in d or not re.fullmatch("[a-z][a-z0-9 -]{0,38}",name): raise Problem("Choose a new unique alias.")
    if input("Register "+str(p)+" as "+name+"? Y/N ").lower()=="y":
        d[name]=[str(p),s.digest(p)]
        s.BASE.mkdir(parents=True,exist_ok=True)
        s.APPS_FILE.write_text(json.dumps(d,indent=2),encoding="utf-8")
        print("Try: Open my app "+name)
if __name__=="__main__":
    try: main()
    except Problem as e: print(e)
