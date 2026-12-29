"""Bounded read-only Windows inventories and user-directed public research."""
from .core import Result,Problem,check,redact
from . import network,office,documents,windows
from urllib.parse import urlencode
from collections import Counter
import io,csv,re,time,hashlib

# Only class/property constants are used. No commands, credentials or arguments.
TABLES={
 "services":("Win32_Service","Name State StartMode"),
 "drivers":("Win32_PnPSignedDriver","DeviceName DriverVersion IsSigned"),
 "devices":("Win32_PnPEntity","Name PNPClass Status"),
 "printers":("Win32_Printer","Name WorkOffline Default"),
 "startup":("Win32_StartupCommand","Name Location"),
 "gpu":("Win32_VideoController","Name DriverVersion CurrentHorizontalResolution CurrentVerticalResolution"),
 "network":("Win32_NetworkAdapter","Name NetEnabled NetConnectionStatus Speed"),
 "bluetooth":("Win32_PnPEntity","Name PNPClass Status"),
}
def inventory_worker(pipe,kind):
    try:
        import pythoncom
        pythoncom.CoInitialize()
        from win32com.client import GetObject
        rows=[]
        if kind=="errors":
            import win32evtlog as ev
            for group in ("System","Application"):
                log=ev.OpenEventLog(None,group)
                try:
                    events=ev.ReadEventLog(log,ev.EVENTLOG_BACKWARDS_READ|ev.EVENTLOG_SEQUENTIAL_READ,0) or []
                    counts=Counter((x.SourceName,x.EventID&65535) for x in events[:200] if x.EventType==ev.EVENTLOG_ERROR_TYPE)
                    rows += [f"{group} · {src} · event {num} · {cnt} times" for (src,num),cnt in counts.most_common(20)]
                finally: ev.CloseEventLog(log)
            if not rows: rows=["No errors found in the newest sampled batches."]
        elif kind=="sensors":
            for ns in ("LibreHardwareMonitor","OpenHardwareMonitor"):
                try:
                    obj=GetObject("winmgmts:\\\\.\\root\\"+ns)
                    for x in obj.ExecQuery("SELECT Name,Value,SensorType FROM Sensor"):
                        tag=str(x.SensorType)
                        if tag in ("Temperature","Fan") or (tag=="Load" and "gpu" in str(x.Name).lower()):
                            rows.append(f"{x.Name} · {x.Value} "+{"Temperature":"°C","Fan":"RPM","Load":"%"}[tag])
                except Exception: continue
                if rows: break
        else:
            cls,props=TABLES[kind]
            obj=GetObject("winmgmts:\\\\.\\root\\cimv2")
            for x in obj.ExecQuery("SELECT "+props.replace(" ",",")+" FROM "+cls):
                if kind=="bluetooth" and str(x.PNPClass).lower()!="bluetooth": continue
                rows.append(" · ".join(str(x.Properties_(k).Value)[:85] for k in props.split()))
                if len(rows)>=350: break
        pipe.send((bool(rows),sorted(set(rows)) if rows else "No rows or compatible sensor provider available."))
    except Exception:
        pipe.send((False,"Inventory unavailable. Check permissions or hardware support."))
    finally: pipe.close()

def inventory(e,kind):
    rows=windows.isolated(inventory_worker,kind,e.stop,22)
    label=TABLES.get(kind,("",kind))[1]
    detail=f"{label} · {len(rows)} sampled rows\n"
    if kind in ("startup","services","drivers","devices"):
        digest={hashlib.sha256(r.encode()).hexdigest() for r in rows}
        prev=e.hub.read("inventory",kind)
        if prev is not None: detail+=f"Compared with last sample · {len(digest-set(prev))} new rows, {len(set(prev)-digest)} missing. A changed row counts as both.\n"
        else: detail+="First baseline.\n"
        e.hub.put("inventory",kind,sorted(digest))
    return Result(detail+redact("\n".join(rows[:60]))[:6100],evidence="windows-sample")

def graph(e):
    entries=[]
    from .files import signature
    from .vault import words
    for label,item in e.hub.all("docs"):
        check(e.stop)
        try:
            if list(signature(e.files.path(label,exists=True,file=True)))!=item["signature"]: continue
        except (OSError,Problem): continue
        terms=words(item["text"][:6000])
        entries.append((label,{w for w in terms if len(w)>4},hashlib.sha256(item["text"].encode()).digest()))
        if len(entries)>=80: break
    edges=[]
    freq=Counter(w for _,ws,_ in entries for w in ws)
    for i,(name,ws,digest) in enumerate(entries):
        check(e.stop)
        for other,vs,d2 in entries[:i]:
            overlap=ws&vs
            if digest==d2: edges.append((2,name,other,"identical indexed excerpts"))
            elif len(overlap)>=2:
                tags=sorted(overlap,key=lambda x:(freq[x],x))[:5]
                edges.append((len(overlap)/len(ws|vs),name,other,", ".join(tags)))
    return Result("Suggested links by word overlap, up to 80 current indexed documents\n"+("\n".join(f"{n} ↔ {o} · {tags}" for _,n,o,tags in sorted(edges,reverse=True)[:20]) or "No links found. Index a folder with related documents first."),evidence="word-overlap")

def public(e,a,t,stop):
    if not e.online: raise Problem("Internet access is required.")
    if a=="papers":
        data=network.get_public("https://api.crossref.org/works?"+urlencode({"query.bibliographic":t,"rows":6,"select":"DOI,title,published,publisher"}),stop)
        rows=[]
        for x in data.get("message",{}).get("items",[]):
            doi=x.get("DOI","")
            if x.get("title") and doi.startswith("10."):
                rows.append(str(x["title"][0])[:260]+"\n"+str(x.get("publisher",""))[:100]+" · https://doi.org/"+doi)
        return Result("Crossref metadata · verify relevance and full text separately.\n"+("\n\n".join(rows) or "No matches returned."),evidence="metadata")
    if a=="repo_activity":
        rows=[]
        for endpoint in ("issues","pulls","actions/runs"):
            check(stop)
            data=network.get_public("https://api.github.com/repos/"+t+"/"+endpoint+"?per_page=5",stop)
            if endpoint=="actions/runs":
                lines=[str(x.get("name"))+" · "+str(x.get("conclusion") or x.get("status")) for x in data.get("workflow_runs",[])]
            else: lines=[f"#{x['number']} {x['title']}" for x in data if endpoint!="issues" or "pull_request" not in x]
            rows.append(endpoint+"\n"+("\n".join(lines) or "No items in sample."))
        return Result(redact("\n\n".join(rows))[:5600],evidence="github-sample")
    topics=[q.strip() for q in t.split(",")]
    if not 2<=len(topics)<=5 or any(not 1<=len(q)<=75 for q in topics): raise Problem("Give two to five short topics separated by commas.")
    buf=io.StringIO(newline="")
    output=csv.writer(buf)
    output.writerow(["Topic","Source title","Extract (English Wikipedia, CC BY-SA)","Reference"])
    for q in topics:
        check(stop)
        pages=network.research(q,stop).split("\n\n")[1:]
        count=0
        for excerpt in pages:
            title,_,rest=excerpt.partition("\n")
            body,_,link=rest.rpartition("\n")
            if body and link.startswith("https://en.wikipedia.org/?curid="):
                output.writerow([q,title,body,link]); count+=1
        if not count: raise Problem("Incomplete source response. Try a different topic.")
    return documents.render(".xlsx",buf.getvalue())

def layout_worker(pipe,args):
    try:
        import win32api,win32gui,win32con
        app,expected=args
        monitors=[tuple(win32api.GetMonitorInfo(x[0])["Work"]) for x in win32api.EnumDisplayMonitors()]
        if expected is None:
            matches=windows.windows(app)
            if len(matches)!=1: raise Problem("Open a single window for each application.")
            hwnd=matches[0][0]
            rect=tuple(win32gui.GetWindowRect(hwnd))
            if win32gui.IsIconic(hwnd) or win32gui.IsZoomed(hwnd):
                raise Problem("Use ordinary unmaximized windows when saving a layout.")
            if not any(x<=rect[0]+20<r and y<=rect[1]+20<b for x,y,r,b in monitors):
                raise Problem("Move the window title bar onto a visible display.")
            pipe.send((True,[list(rect),[list(x) for x in monitors]]))
        else:
            rect,old=expected
            if [list(x) for x in monitors]!=old: raise Problem("Display layout changed. Save a fresh layout.")
            x,y,r,b=rect
            if not (100<=r-x<=15000 and 50<=b-y<=9000 and any(l<=x+20<rr and t<=y+20<bb for l,t,rr,bb in monitors)):
                raise Problem("Invalid saved window bounds.")
            hwnd=windows.one(app)
            win32gui.ShowWindow(hwnd,win32con.SW_RESTORE)
            if windows.one(app)!=hwnd: raise Problem("Window changed. Recheck before retrying.")
            win32gui.SetWindowPos(hwnd,0,x,y,r-x,b-y,win32con.SWP_NOACTIVATE|win32con.SWP_NOZORDER|win32con.SWP_ASYNCWINDOWPOS)
            ok=windows.until(lambda: windows.one(app)==hwnd and all(abs(u-v)<=4 for u,v in zip(win32gui.GetWindowRect(hwnd),rect)),2)
            pipe.send((True,bool(ok)))
    except Problem as ex: pipe.send((False,str(ex)))
    except Exception: pipe.send((False,"Could not check window coordinates. Inspect the open applications."))
    finally: pipe.close()

def layout(e,a,t,v):
    from .core import app_name
    if not all(e.cfg[k] for k in ("screen","apps","files","changes","controls")): raise Problem("Allow screen, apps, files, file changes and controls for layouts.")
    key=t.casefold()
    if a=="save_layout":
        apps=list(dict.fromkeys(app_name(x.strip()) for x in v.split(",")))
        if not 1<=len(apps)<=6: raise Problem("Choose one to six built-in applications.")
        e.review("Save positions for open windows?",key+" · "+", ".join(apps)+"\nReplaces the previous layout with this name.",a)
        data={app:windows.isolated(layout_worker,(app,None),e.stop,10) for app in apps}
        check(e.stop)
        e.hub.put("layout",key,data)
        return Result(f"Saved {len(apps)} window positions.")
    data=e.hub.read("layout",key)
    if not data: raise Problem("Use Save layout Study: Notepad, Calculator first.")
    e.review("Move these open windows?",key+" · "+", ".join(data.keys())+"\nStops on the first mismatch. Earlier windows may have moved.",a)
    for app,saved in data.items():
        check(e.stop)
        if not windows.isolated(layout_worker,(app_name(app),saved),e.stop,10):
            return Result("Could not verify position for "+app+". Inspect the layout.",False)
    return Result(f"Verified {len(data)} open window positions.",evidence="rect-readback")
