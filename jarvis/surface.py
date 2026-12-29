"""Selected desktop and browser controls. Never dispatch free-form input or screen coordinates."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from .core import BASE,Problem,Result,Step,check,redact

APPS_FILE=BASE/"my-apps.json"
KINDS={"scan_window","fill_field","use_button","my_app"}
PRIVATE=re.compile(r"(?i)pass(?:word|code)|otp|one.time|authenticat|sign.in|log.in|security code|credit|debit|pay(?:ment|pal)?\b|wallet|bank|card|checkout|billing|order total|purchase|cvv|\bpin\b|\bupi\b|address and search|address bar|terminal|powershell|command prompt|developer tools|console|script|run command|recovery|token|api key")
BUTTONS={"search","next page","previous page","show more","load more","zoom in","zoom out","refresh","back","forward","find","home","play","pause","mute","unmute","next slide","previous slide","play video","pause video","filter","sort"}
UNSAFE={"cmd","powershell","pwsh","wt","windowsterminal","conhost","python","pythonw","wscript","cscript","regedit","mmc","taskmgr","keepass","1password","bitwarden","windowssecurity"}
def parse(s):
    m=re.fullmatch(r"(?i)(?:open|launch) my app ([a-z][a-z0-9 -]{0,38})",s)
    if m: return Step("my_app",m[1].lower())
    m=re.fullmatch(r"(?i)(?:scan|inspect|check) (?:window|app|application) (.{2,90})",s)
    if m: return Step("scan_window",m[1])
    m=re.fullmatch(r"(?i)(?:click|press|use) (?:the )?(.+?)(?: button)?",s)
    if m and m[1].casefold() in BUTTONS: return Step("use_button",m[1])
    m=re.fullmatch(r"(?i)fill (?:the )?([a-z][a-z0-9 -]{0,50}?) field with (.+)",s)
    if m: return Step("fill_field",m[1],m[2])
    m=re.fullmatch(r"(?i)(?:fill|write in) field (\w{1,10}) (?:with |saying )?(.+)",s)
    b=re.fullmatch(r"(?i)(?:use|press|click) button (\w{1,10})",s)
    if m or b:
        n=(m or b)[1].lower()
        n=dict(zip("one two three four five six seven eight nine ten".split(),map(str,range(1,11)))).get(n,n)
        if not re.fullmatch("[1-9][0-9]?",n): raise Problem("Use a control number from Scan window.")
        return Step("fill_field" if m else "use_button",n,m[2] if m else "")
    return None

def installed_path(raw):
    p=Path(raw).resolve(strict=True)
    roots=[Path(os.environ[k]).resolve() for k in ("ProgramFiles","ProgramFiles(x86)") if os.environ.get(k)]
    if os.environ.get("LOCALAPPDATA"):
        roots.append((Path(os.environ["LOCALAPPDATA"])/"Programs").resolve())
    if os.environ.get("APPDATA"):
        roots.extend((Path(os.environ["APPDATA"])/name).resolve() for name in ("Spotify","Telegram Desktop","Zoom/bin"))
    if os.environ.get("LOCALAPPDATA"):
        roots.extend((Path(os.environ["LOCALAPPDATA"])/name).resolve() for name in ("Google/Chrome/Application","BraveSoftware/Brave-Browser/Application"))
    if os.environ.get("LOCALAPPDATA") and p.name.casefold()=="discord.exe" and re.fullmatch(r"app-\d+(?:\.\d+){1,4}",p.parent.name):
        if p.parent.parent==Path(os.environ["LOCALAPPDATA"])/"Discord": roots.append(p.parent)
    if (p.suffix.lower()!=".exe" or not p.is_file() or p.stem.lower() in UNSAFE or
        not any(p.is_relative_to(root) for root in roots) or re.search("(?i)setup|unins|install|update|helper",p.name)):
        raise Problem("Choose an installed desktop program under Program Files or LocalAppData/Programs, excluding installers and helpers.")
    return p

def trusted_selection(raw):
    """Additional local app folders are allowed only after manual registration and a hash check."""
    try: return installed_path(raw)
    except Problem: pass
    path=Path(raw).resolve(strict=True)
    if (os.name!="nt" or not re.fullmatch("[A-Za-z]:",path.drive) or len(path.parts)<3
        or path.parts[1].lower() not in {"apps","applications","program files","program files (x86)","games","portableapps"}
        or not path.is_file() or path.suffix.lower()!=".exe" or path.stem.casefold() in UNSAFE
        or re.search(r"(?i)setup|unins|install|update|helper|powershell|script|cmd\.exe|terminal|password|wallet|bank",path.name)):
        raise Problem("Choose the main installed EXE under Program Files, LocalAppData/Programs or a local drive's Apps or Games folder.")
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(path.anchor)!=3: raise Problem("Choose a local fixed drive.")
    return path

def apps():
    if not APPS_FILE.is_file(): return {}
    data=json.loads(APPS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data,dict): raise Problem("Invalid saved app list.")
    return data

def digest(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def lookup(name):
    try:
        raw,sha=apps()[name]
        p=trusted_selection(raw)
        if digest(p)==sha: return p
    except (OSError,KeyError,TypeError,ValueError): pass
    raise Problem("Missing or changed app. Register a new alias with Add-App.cmd.")

def launch(name,expected,stop):
    from .windows import windows
    import psutil
    p=lookup(name)
    if str(p)!=expected: raise Problem("Registered app changed.")
    check(stop)
    subprocess.Popen([str(p)],cwd=str(p.parent),shell=False,env={k:v for k,v in os.environ.items() if k.upper() not in {"OPENAI_API_KEY","JARVIS_WA_TOKEN"}})
    import win32process
    for _ in range(35):
        check(stop)
        for h,exe,_ in windows():
            if exe!=p.name.lower(): continue
            try:
                if Path(psutil.Process(win32process.GetWindowThreadProcessId(h)[1]).exe())==p:
                    return Result("A matching application window is visible.",evidence="executable-window")
            except (psutil.Error,OSError): pass
        stop.wait(.2)
    return Result("Launch requested. A matching window could not be verified.",False)

def locate(a,t,scan):
    if re.fullmatch("[1-9][0-9]?",t):
        return int(t)-1
    role="Edit" if a=="fill_field" else "Button"
    ids=[i for i,item in enumerate(scan["items"]) if item[0]==role and item[1].casefold()==t.casefold()]
    if len(ids)!=1: raise Problem("No unique match. Use the number shown by Scan app.")
    return ids[0]

def preview(step,scan):
    if step.action=="my_app":
        path=str(lookup(step.target))
        return "Launch this registered executable without arguments?\n"+path,path
    if step.action=="scan_window":
        return "Read visible control labels locally. Hide sensitive windows first.",None
    if not scan or time.monotonic()-scan["time"]>180:
        raise Problem("Run Scan window followed by the app or page title first.")
    index=locate(step.action,step.target,scan)
    if not 0<=index<len(scan["items"]): raise Problem("No such control. Scan the window again.")
    entry=scan["items"][index]
    if entry[0]!=("Edit" if step.action=="fill_field" else "Button"):
        raise Problem("Check the field or button number.")
    title=scan["identity"][3]
    return ("Window: "+title+"\n"+entry[0]+": "+entry[1]+
            "\nCheck the current page and account. Apps and pages can transmit input immediately. No undo.",scan)

def collect(query):
    from .windows import windows,tree
    import win32gui as gui,win32process
    visible=windows()
    exact=[r for r in visible if Path(r[1]).stem.lower()==query.lower() and not gui.IsIconic(r[0])]
    found=[(h,exe) for h,exe,title in (exact or visible) if
           (query.lower() in title.lower() or query.lower()==Path(exe).stem.lower()) and
           not gui.IsIconic(h) and Path(exe).stem.lower() not in UNSAFE]
    if len(found)!=1: raise Problem("Use List windows and specify one unique, non-minimized window title.")
    h,exe=found[0]
    title=gui.GetWindowText(h)
    if not title or PRIVATE.search(title) or redact(title)!=title:
        raise Problem("Sensitive or unidentified window. Use it manually.")
    items=[]
    controls=[]
    for x in tree(h).descendants(depth=20)[:1800]:
        try:
            info=x.element_info
            role=info.control_type
            if role not in {"Edit","Button"} or not x.is_visible() or not x.is_enabled() or info.element.CurrentIsPassword: continue
            label=info.name.strip()
            if not label or len(label)>100 or PRIVATE.search(label) or redact(label)!=label: continue
            if role=="Button" and label.lower() not in BUTTONS: continue
            if role=="Edit" and (x.iface_value.CurrentIsReadOnly or x.iface_value.CurrentValue!=""): continue
            rid=tuple(info.element.GetRuntimeId())
            if not rid: continue
            items.append((role,label,rid))
            controls.append(x)
            if len(items)==50: break
        except Exception: continue
    if not items: raise Problem("No supported empty fields or navigation buttons were exposed. Try Read visible text.")
    ident=(h,exe,win32process.GetWindowThreadProcessId(h)[1],title)
    return dict(identity=ident,items=items,query=query,time=time.monotonic()),controls

def native(a,t,v,saved):
    import win32gui as gui
    if a=="scan_window":
        scan,_=collect(t)
        return scan
    if a not in {"fill_field","use_button"} or not saved: raise Problem("Scan first.")
    preview(Step(a,t,v),saved)
    current,controls=collect(saved["query"])
    if current["identity"]!=saved["identity"] or current["items"]!=saved["items"]:
        raise Problem("The page or controls changed. Scan again.")
    index=locate(a,t,saved)
    x=controls[index]
    if a=="fill_field":
        if not v.strip() or len(v)>500 or any(ord(c)<32 for c in v) or x.iface_value.CurrentValue!="":
            raise Problem("Use one short line in a blank field.")
        x.iface_value.SetValue(v)
        if x.iface_value.CurrentValue==v:
            return Result("Field value verified. No submit command issued.",evidence="uia-value")
        return Result("Value could not be verified. Check the window.",False)
    if x.element_info.name.strip().lower() not in BUTTONS: raise Problem("Button unavailable.")
    x.iface_invoke.Invoke()
    return Result("Button invocation requested. Check the resulting page before proceeding.",False)
