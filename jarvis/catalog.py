"""Discover supported local apps. Never launch arbitrary text, shortcut arguments or a web fallback."""
from pathlib import Path
import difflib, os, re, time, unicodedata
from . import surface
from .core import Problem,Result,Step,check,redact

KINDS={"desktop_app","catalog"}
BLOCK=re.compile(r"(?i)uninstall|installation|installer|setup|updater|command prompt|powershell|terminal|registry editor|windows script|jarvis|pythonw?|administrative tools|windows security|[<>\r\n\u202a-\u202e\u2066-\u2069]")
PACKAGE=re.compile(r"[A-Za-z0-9._-]+_[a-zA-Z0-9]{13}![A-Za-z0-9._-]+")
ALIASES={"whatsup":"whatsapp","whatapp":"whatsapp","whatsappdesktop":"whatsapp","spotifymusic":"spotify","vscode":"visualstudiocode","vlc":"vlcmediaplayer","msteams":"microsoftteams","teams":"microsoftteams","word":"microsoftword","chrome":"googlechrome","edge":"microsoftedge","excel":"microsoftexcel","zoomworkplace":"zoom","telegramdesktop":"telegram"}
ALIASES.update({"photos":"microsoftphotos","linkdin":"linkedin","linkedinn":"linkedin","linkden":"linkedin","linkin":"linkedin","linklink":"linkedin","linkedinapp":"linkedin","whatsap":"whatsapp","watsapp":"whatsapp","spotfy":"spotify","telegrm":"telegram","discrd":"discord","notepadplusplus":"notepad++"})
def clean_text(s):
    return " ".join(unicodedata.normalize("NFKC",s).split())

def key(name):
    name=clean_text(name)
    name=re.sub(r"[^\w+#]","",name.casefold()).replace("_","")
    return ALIASES.get(name,name)

def explicit(s):
    s=clean_text(s)
    m=re.fullmatch(r"(?i)(?:open|start|run|launch) (?:installed |downloaded |desktop )?(?:app )?([\w +,()-]+?)\.exe",s)
    if m: return request(m[1])
    if re.fullmatch(r"(?i)(?:(?:open|start|launch|run) (?:the |my )?)?whats\s*app",s):
        return request("WhatsApp")
    if re.fullmatch(r"(?i)(?:open|launch|start) linked\s*in web",s):
        return Step("browse","https://www.linkedin.com/")
    # A single app label, including speech recognition with no verb.
    if not re.search(r"(?i)^(open|start|run|launch|bring|send|write|email|draft|install|delete|remove|close|inspect|scan|check|find|search|show|list|read|create|pay|buy|type|click|press|use|fill|whatsapp app |what|how|why|is|can)\b",s):
        m=re.fullmatch(r"(?i)(?:app|application) ([\w .,+#()'-]{1,65})|([\w .,+#()'-]{1,65}?) (?:app|application)",s)
        if m and not re.search(r"(?i)\b(?:and|then|saying|send|message|write|email)\b",s):
            return request(m[1] or m[2])
    m=re.fullmatch(r"(?i)(?:open|start|launch) (.+?) desktop",s)
    if m: return request(m[1])
    if re.fullmatch(r"(?i)(?:open|show|list|find|scan)(?: me)?(?: all)?(?: my| the)?(?: installed| downloaded| desktop)? (?:apps|applications|programs)",s):
        return Step("catalog")
    match=re.fullmatch(r"(?i)(?:search|find|list|show) (?:installed )?apps? (?:for |named )?(.{1,65})",s)
    if match: return Step("catalog",match[1])
    if re.search(r"(?i)\b(?:and|then|saying|message|write|send)\b",s): return None
    m=re.fullmatch(r"(?i)(?:open|launch|start|bring up|run)(?: up)?(?: the| my)? (?:(?:installed |downloaded |desktop |windows )?(?:app|application|program) (.+?)|(.+?) (?:desktop |installed |windows )?(?:app|application|program))(?: please| for me)?",s)
    if m:
        target=m[1] or m[2]
        if m[1]: target=re.sub("(?i)^(?:for|called|named) ","",target)
        if target.casefold() in {"store","installed"} or s.lower().startswith("open my app "): return None
        return request(target)
    return None

def request(target):
    target=clean_text(target)
    if not key(target) or len(target)>100 or re.search(r'[\\/:<>|;"&\n]',target) or BLOCK.search(target):
        raise Problem("Use a simple installed app name. Try List installed apps.")
    return Step("desktop_app",target)

def register(rows,label,kind,target):
    label=label.strip()
    if not label or len(label)>100 or not key(label) or BLOCK.search(label) or redact(label)!=label: return
    if kind=="package" and not PACKAGE.fullmatch(target): return
    row=(label,kind,target)
    if row not in rows: rows.append(row)

def add_exe(rows,label,raw):
    """Resolve a local executable without processing argument strings."""
    if not isinstance(raw,str) or not re.fullmatch(r'[A-Za-z]:\\[^"\r\n:]+\.exe',raw,re.I): return
    if BLOCK.search(Path(raw).stem): return
    try:
        path=surface.installed_path(raw)
        register(rows,label,"exe",str(path))
    except (Problem,OSError,ValueError,RuntimeError): pass

def app_paths(rows):
    import winreg as reg
    for hive in (reg.HKEY_CURRENT_USER,reg.HKEY_LOCAL_MACHINE):
        for view in (reg.KEY_WOW64_64KEY,reg.KEY_WOW64_32KEY):
            try:
                with reg.OpenKey(hive,r"Software\Microsoft\Windows\CurrentVersion\App Paths",0,reg.KEY_READ|view) as root:
                    for i in range(min(1500,reg.QueryInfoKey(root)[0])):
                        try:
                            name=reg.EnumKey(root,i)
                            if not name.lower().endswith(".exe"): continue
                            with reg.OpenKey(root,name,0,reg.KEY_READ|view) as item:
                                raw,typ=reg.QueryValueEx(item,"")
                            if typ==reg.REG_EXPAND_SZ: raw=reg.ExpandEnvironmentStrings(raw)
                            if typ not in (reg.REG_SZ,reg.REG_EXPAND_SZ): continue
                            raw=raw.strip().strip('"')
                            if Path(raw).name.casefold()==name.casefold(): add_exe(rows,Path(raw).stem,raw)
                        except (OSError,ValueError): continue
            except OSError: continue

def extra_apps(rows):
    # Pick up common user installations even when no Start menu link was created.
    for var,relative,name in [
        ("APPDATA","Spotify/Spotify.exe","Spotify"),("APPDATA","Telegram Desktop/Telegram.exe","Telegram"),
        ("APPDATA","Zoom/bin/Zoom.exe","Zoom"),("LOCALAPPDATA","Google/Chrome/Application/chrome.exe","Google Chrome"),
        ("LOCALAPPDATA","BraveSoftware/Brave-Browser/Application/brave.exe","Brave"),
        ("LOCALAPPDATA","Programs/Microsoft VS Code/Code.exe","Visual Studio Code")]:
        if os.getenv(var): add_exe(rows,name,str(Path(os.environ[var])/relative))
    if os.getenv("LOCALAPPDATA"):
        folder=Path(os.environ["LOCALAPPDATA"])/"Discord"
        try:
            versions=[x for x in folder.glob("app-*") if re.fullmatch(r"app-\d+(?:\.\d+){1,4}",x.name) and (x/"Discord.exe").is_file()]
            if versions:
                current=max(versions,key=lambda x:tuple(map(int,x.name[4:].split("."))))
                add_exe(rows,"Discord",str(current/"Discord.exe"))
        except (OSError,ValueError): pass
    # Aliases point only to the files explicitly chosen through Add-App.
    try:
        for alias,item in list(surface.apps().items())[:200]:
            if isinstance(item,list) and len(item)==2 and isinstance(item[0],str) and re.fullmatch("[a-z][a-z0-9 -]{0,38}",alias):
                register(rows,alias,"saved",item[0])
    except (OSError,ValueError,Problem): pass

def discover():
    import win32com.client as com
    from win32com.shell import shell,shellcon
    rows=[]
    try:
        folder=com.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
        for item in folder.Items():
            try:
                path=item.Path or ""
                if not PACKAGE.fullmatch(path):
                    try: appid_value=item.ExtendedProperty("System.AppUserModel.ID")
                    except Exception: appid_value=""
                    if isinstance(appid_value,str) and PACKAGE.fullmatch(appid_value): path=appid_value
                if PACKAGE.fullmatch(path): register(rows,item.Name,"package",path)
                else: add_exe(rows,item.Name,path)
            except Exception: continue
    except Exception: pass
    app_paths(rows)
    extra_apps(rows)
    try: ws=com.Dispatch("WScript.Shell")
    except Exception: return sorted(rows,key=lambda x:x[0].lower())
    for place in (shellcon.CSIDL_PROGRAMS,shellcon.CSIDL_COMMON_PROGRAMS,getattr(shellcon,"CSIDL_DESKTOPDIRECTORY",16),getattr(shellcon,"CSIDL_COMMON_DESKTOPDIRECTORY",25)):
        try: root=Path(shell.SHGetFolderPath(0,place,None,0))
        except Exception: continue
        if not re.match(r"^[A-Za-z]:",str(root)): continue
        links=root.rglob("*.lnk") if place in (shellcon.CSIDL_PROGRAMS,shellcon.CSIDL_COMMON_PROGRAMS) else root.glob("*.lnk")
        for link in links:
            try:
                if link.is_symlink() or BLOCK.search(link.stem): continue
                sc=ws.CreateShortcut(str(link))
                if sc.Arguments.strip(): continue
                path=sc.TargetPath
                if not path or not re.match(r"^[a-zA-Z]:\\",path) or not path.lower().endswith(".exe"): continue
                add_exe(rows,link.stem,path)
            except Exception: continue
    return sorted(rows,key=lambda x:x[0].lower())

def ranked(rows,query):
    q=key(query)
    best={}
    for row in rows:
        name,kind,target=row
        label=key(name)
        score=difflib.SequenceMatcher(None,q,label,autojunk=False).ratio()
        if len(q)==len(label) and len(q)>=5:
            diffs=[i for i,c in enumerate(q) if c!=label[i]]
            if len(diffs)==2 and q[diffs[0]]==label[diffs[1]] and q[diffs[1]]==label[diffs[0]]:
                score=max(score,.91)
        if min(len(q),len(label))>=4 and q in {key(w) for w in name.split()}: score=max(score,.86)
        identity=target.casefold()
        if identity not in best or score>best[identity][0]: best[identity]=(score,row)
    return sorted(best.values(),key=lambda x:(-x[0],x[1][0].casefold()))

def listing(rows,query):
    if not rows: raise Problem("No apps found. Try Add-App.cmd and register the installed executable.")
    filtered=list(dict.fromkeys(n for n,k,t in rows if not query or key(query) in key(n) or query.casefold() in n.casefold()))
    similar=False
    if not filtered:
        filtered=[row[0] for score,row in ranked(rows,query)[:5] if score>=.5]
        similar=True
    if not filtered: raise Problem("No matching names. Try List installed apps or use Add-App.cmd.")
    return Result(("Similar names" if similar else "Supported names")+" • "+str(len(filtered))+" matches. Say Open app followed by a name.\n"+
                  "\n".join(filtered)[:6200]+"\nUse Find apps for NAME to narrow results.",evidence="desktop-catalog")

def choose(rows,query):
    request(query)
    exact=[r for r in rows if clean_text(r[0]).casefold()==clean_text(query).casefold()]
    hits=exact or [r for r in rows if key(r[0])==key(query)]
    if len(hits)==1: return hits[0]
    if len(hits)>1:
        if len(set(r[2].casefold() for r in hits))==1 and len(set(hits))==len(hits): return hits[0]
        raise Problem("More than one match. Use an exact name or register a unique alias using Add-App.cmd. "+", ".join(r[0] for r in hits[:6]))
    possible=ranked(rows,query)
    if possible:
        score,row=possible[0]
        second=possible[1][0] if len(possible)>1 else 0
        n=min(len(key(query)),len(key(row[0])))
        if n>=4 and score>=(.78 if n>=6 else .80) and score-second>=.095:
            return row
    similar=[r[0] for score,r in possible[:5] if score>=.48]
    raise Problem("No unique match for "+query+". "+("Try Open app followed by one of these names: "+", ".join(similar) if similar else "Try List installed apps or Add-App.cmd."))

def appid(pid):
    import ctypes as c
    k=c.WinDLL("kernel32",use_last_error=True)
    k.OpenProcess.restype=c.c_void_p
    h=k.OpenProcess(0x1000,False,pid)
    if not h: return ""
    try:
        b=c.create_unicode_buffer(1024)
        length=c.c_uint(len(b))
        return b.value if k.GetApplicationUserModelId(c.c_void_p(h),c.byref(length),b)==0 else ""
    finally:
        k.CloseHandle(c.c_void_p(h))

def matching(kind,target):
    from .windows import windows
    import psutil,win32process
    for h,name,title in windows():
        try:
            pid=win32process.GetWindowThreadProcessId(h)[1]
            if kind=="package" and appid(pid).casefold()==target.casefold(): return h
            if kind=="exe" and name==Path(target).name.lower() and Path(psutil.Process(pid).exe()).resolve()==Path(target): return h
        except (OSError,psutil.Error): continue
    return None

def native(action,t,data):
    from .windows import spawn
    import win32gui as gui
    rows=discover()
    if action=="store_list":
        return listing([r for r in rows if r[1]=="package"],"")
    if action=="store_app":
        packaged=[r for r in rows if r[1]=="package"]
        if any(key(r[0])==key(t) for r in packaged):rows=packaged
    if action=="catalog": return listing(rows,t)
    name,kind,target=choose(rows,t)
    saved=kind=="saved"
    if saved:
        if str(surface.lookup(name))!=target: raise Problem("Registered app changed. Check Add-App.cmd.")
    current=(name,kind,target,surface.digest(Path(target)) if kind in ("exe","saved") else "")
    if data is None: return current
    if data!=current: raise Problem("App changed after review. Check the installed copy and retry.")
    if saved: kind="exe"
    h=matching(kind,target)
    if not h:
        if kind=="package" and PACKAGE.fullmatch(target):
            spawn("Explorer","shell:AppsFolder\\"+target)
        elif kind=="exe":
            import subprocess
            p=surface.lookup(name) if saved else surface.installed_path(target)
            if str(p)!=target or surface.digest(p)!=current[3]: raise Problem("File changed. Review again.")
            subprocess.Popen([str(p)],cwd=str(p.parent),shell=False,env={k:v for k,v in os.environ.items() if k.upper() not in {"OPENAI_API_KEY","JARVIS_WA_TOKEN"}})
        else: raise Problem("Invalid application registration.")
        for i in range(32):
            time.sleep(.24)
            h=matching(kind,target)
            if h: break
    if not h: return Result("Requested "+name+". Could not verify a matching desktop window. Check the taskbar.",False)
    if gui.IsIconic(h): gui.ShowWindow(h,9)
    try: gui.SetForegroundWindow(h)
    except Exception: pass
    if not gui.IsWindowVisible(h) or gui.IsIconic(h): return Result("The window is still hidden. Check the taskbar.",False)
    return Result(name+(" is in front." if gui.GetForegroundWindow()==h else " has a visible window. Select it on the taskbar."),evidence="desktop-identity")
