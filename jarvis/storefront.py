"""Microsoft Store only. No free-form executable, URL, shell or installation options."""
import os,re,subprocess,time,unicodedata
from pathlib import Path
from urllib.parse import quote
from .core import TOOLS,Step,Result,Problem,Cancelled,check
from . import catalog,windows

KINDS={"store_list","store_home","store_search","store_get","store_get_open"}
TOOLS.update({a:("apps",True,"" if a in {"store_home","store_list"} else "Store name") for a in KINDS})
STORE=r"(?:(?:microsoft|micro soft|miscroft|microsft|microsof|windows|ms) )?(?:store|dstore)"
ID=r"(?:9[A-Z0-9]{11}|XP[A-Z0-9]{12})"
def query(text):
    text=catalog.clean_text(text)
    if (not re.fullmatch(r"[\w][\w .+&'()-]{0,79}",text) or text.startswith("_") or
        re.search(r"(?i)\.(exe|bat|cmd|msi|ps1|com|zip|net|org|dll|vbs|js)$|--|\b(?:pay|buy|purchase|payment|transfer|send|then|checkout|banking|password|wallet)\b",text)
        or catalog.BLOCK.search(text)):
        raise Problem("Use a simple app name only. Web addresses, files, payments and extra commands are unsupported.")
    return text

def parse(s,standard):
    s=catalog.clean_text(s)
    def m(p):return re.fullmatch(p,s,re.I)
    if m(r"(?:list|show) (?:all )?(?:my )?(?:installed )?"+STORE+r" (?:apps|applications)"):return Step("store_list")
    if x:=m(r"(?:open|launch|start) (?:the )?"+STORE+r" (?:app|application) (.+)"):
        return Step("store_app",catalog.request(x[1]).target)
    if m(r"(?:open|launch|start) (?:the )?"+STORE+r"(?: app)?"):return Step("store_home")
    if x:=m(r"(?:search|find|open|show)(?: the)? "+STORE+r" (?:for |and search for )?(.+)"):
        if x[1].lower().startswith("app "): return catalog.request(x[1][4:])
        return Step("store_search",query(x[1]))
    if x:=m(r"(?:find|search for|show) (.+?) (?:in|on) (?:the )?"+STORE):
        return Step("store_search",query(x[1]))
    if x:=m(r"(?:open|launch|start) (?:the )?(.+?)(?: app)? (?:from|installed from) (?:the )?"+STORE):
        return catalog.request(x[1])
    if x:=m(r"(?:open|launch|start) (?:the )?(?:downloaded|installed) (.+?)(?: app)?"):
        t=re.sub(r"(?i)^(?:app|application|program) ","",x[1])
        if t.lower() in ("apps","programs","applications"): return Step("catalog")
        return catalog.request(t)
    if not m(r"(?:download|install|get) .+"): return None
    if re.match(r"(?i)download (?:pdf |https?://)",s):return None
    if s.lower().startswith("get ") and not re.match(r"(?i)get (?:the )?app ",s) and not m(r"get .+ from (?:the )?"+STORE):return None
    if s.lower().startswith("install ") and s[8:].lower() in standard:return None
    x=m(r"(?:install|download|get) (?:and install )?(and (?:open|launch|start) )?(?:the )?(?:app )?(.+?)(?: app)?(?: (?:from|using|on|in) (?:the )?"+STORE+r")?( and (?:open|launch|start)(?: it)?)?")
    if not x:return None
    return Step("store_get_open" if x[1] or x[3] else "store_get",query(x[2]))

def link(name="",pid=""):
    if pid:
        if not re.fullmatch(ID,pid):raise Problem("Invalid Store identifier.")
        return "ms-windows-store://pdp/?ProductId="+pid
    if not name:return "ms-windows-store://home"
    return "ms-windows-store://search/?query="+quote(query(name),safe="")

def show(e,name="",pid="",reason=""):
    uri=link(name,pid)
    check(e.stop)
    try: os.startfile(uri)
    except (AttributeError,OSError):raise Problem("Windows could not open Microsoft Store. Check the Store app in Start.") from None
    return Result((reason+"\n" if reason else "")+"Requested Microsoft Store"+(" for "+name if name else "")+". Check its window."+
                  (" Verify publisher and price. Choose Get or Install only for a free app you trust. Then say Open app "+name+"." if name else ""),False)

def winget(verb,token,stop):
    if verb=="search": args=["search","--query",query(token)]
    elif verb in ("show","list","install") and re.fullmatch(ID,token):
        args=[verb,"--id",token,"--exact"]
    else: raise Problem("Invalid Store operation.")
    args+=["--source","msstore","--disable-interactivity"]
    if verb=="install":args+=["--no-upgrade"]
    exe=Path(os.environ.get("LOCALAPPDATA",""))/"Microsoft/WindowsApps/winget.exe"
    if os.name!="nt" or not exe.is_absolute() or not exe.is_file():raise Problem("WinGet is unavailable.")
    check(stop)
    with subprocess.Popen([str(exe),*args],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,shell=False,creationflags=subprocess.CREATE_NO_WINDOW,
            env={k:v for k,v in os.environ.items() if k.upper() not in {"OPENAI_API_KEY","JARVIS_WA_TOKEN"}}) as proc:
        deadline=time.monotonic()+(600 if verb=="install" else 40)
        while True:
            try:
                data,_=proc.communicate(timeout=.3)
                check(stop)
                return proc.returncode,data.decode("utf-8","replace")[:150000]
            except subprocess.TimeoutExpired:
                if stop.is_set() or time.monotonic()>deadline:
                    proc.kill()
                    proc.communicate()
                    check(stop)
                    raise Problem("WinGet timed out. Check Microsoft Store before retrying.")

def clean(raw):
    raw=re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]","",raw)
    return "".join(c for c in raw.replace("\r","\n") if c in "\n\t" or unicodedata.category(c)[0]!="C")

def products(raw):
    rows={}
    for line in clean(raw).splitlines():
        x=re.fullmatch(r"\s*(.{1,100}?)\s+("+ID+r")\s+\S+.*",line)
        if not x:continue
        name,pid=x.groups()
        if "…" in name or "..." in name:continue
        try: name=query(name)
        except Problem:continue
        rows[pid]=name
    return rows

def details(raw,pid):
    text=clean(raw)
    publisher=re.search(r"(?im)^[ \t]*Publisher[ \t]*:[ \t]*([^\n]{1,150})$",text)
    title=re.search(r"(?im)^[ \t]*Found[ \t]+([^\n]{1,100}?)\s+\["+re.escape(pid)+r"\][ \t]*$",text)
    if not publisher or not title or not publisher[1].strip():return None
    return query(title[1]),publisher[1].strip()

def listed(pid,stop):
    code,text=winget("list",pid,stop)
    return code==0 and bool(re.search(r"(?<![\w])"+pid+r"(?![\w])",clean(text),re.I))

def operate(e,s):
    name=s.target; stop=e.stop
    if not e.cfg["apps"]:raise Problem("Enable Apps first.")
    if s.action=="store_list":
        if e.cfg["review"]:e.review("List packaged Windows apps?","Display installed packaged names locally.",s.action)
        return windows.run("store_list",stop)
    if s.action=="store_home":
        e.review("Open Microsoft Store?","Open the Windows Store home page.",s.action)
        return show(e)
    name=query(name)
    if not e.cfg["web"] or e.cfg["mode"]=="offline" or not e.online:raise Problem("Store search requires Automatic mode, internet and web access.")
    e.review("Search Microsoft Store?",name+"\nSend this name to Microsoft Store. Installation requires a separate decision.",s.action)
    check(stop)
    if s.action=="store_search":return show(e,name)
    pid=""
    try:
        e.current="Looking up Microsoft Store products"
        code,raw=winget("search",name,stop)
        rows=products(raw) if not code else {}
        matches=[id for id,n in rows.items() if n.casefold()==name.casefold() or name.upper()==id]
        if len(matches)!=1:
            suggestions="\n".join(n+"  ·  "+id for id,n in list(rows.items())[:6])
            hint="Use the exact listing name or type Install and open followed by the Store ID.\n"+suggestions if suggestions else "If WinGet needs Store terms, run Check-Store.cmd once."
            return show(e,name,reason="No single exact product identified. Nothing installed.\n"+hint)
        pid=matches[0]
        code,raw=winget("show",pid,stop)
        metadata=details(raw,pid) if not code else None
        if not metadata or metadata[0].casefold()!=rows[pid].casefold():
            return show(e,name,pid,"Could not verify the product and publisher. Nothing installed.")
        title,publisher=metadata
        installed=listed(pid,stop)
    except Cancelled:raise
    except (Problem,OSError):
        return show(e,name,pid,"Automatic Store lookup unavailable. Nothing installed. Try Check-Store.cmd.")
    if not installed:
        e.review("Install from Microsoft Store?",f"{title}\nPublisher · {publisher}\nStore ID · {pid}\n{link(pid=pid)}\n\nOnly approve a free app you trust. JARVIS cannot verify price. No purchase, agreement acceptance or upgrade is automated. Windows may ask you to continue. Stop cannot undo an installation already started.",s.action)
        check(stop)
        code,raw=winget("show",pid,stop)
        if code or details(raw,pid)!=metadata:raise Problem("Store listing changed or is unavailable. No install started.")
        e.current="Waiting for Microsoft Store installation"
        try:
            rc,_=winget("install",pid,stop)
            check(stop)
            installed=listed(pid,stop)
        except Cancelled:raise
        except (OSError,Problem):
            return Result("Installation outcome unknown. Check Microsoft Store and Start before retrying.",False)
        if not installed:
            return show(e,title,pid,"Installation unverified. Check Start first. Windows may require sign-in or agreements. No automatic retry.")
    note="WinGet lists "+title+" as installed."
    if s.action=="store_get_open":
        check(stop)
        e.say("result",note)
        e.journal.record(e.id,"store_install_check","verified",detail="msstore-id")
        try:
            return e.execute(catalog.request(title),False)
        except Cancelled: raise
        except Problem as ex: return Result(note+" Opening could not be verified. "+str(ex),False)
    return Result(note+" Say Open app "+title+".",evidence="msstore-id")
