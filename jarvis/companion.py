"""Local dashboard-independent status sampling, opt-in alerts and persistent personal lists."""
from datetime import datetime, timedelta
import hashlib, os, threading, time
from pathlib import Path
from .core import Problem,Result,check
from . import network

def battery(ps):
    try: return ps.sensors_battery()
    except (AttributeError,OSError,NotImplementedError,ps.Error): return None

def performance(stop):
    import psutil as ps
    initial={}
    for p in ps.process_iter():
        try:
            x=p.cpu_times()
            initial[p.pid]=(p.create_time(),x.user+x.system)
        except (ps.Error,OSError): pass
    io=ps.net_io_counters()
    ps.cpu_percent()
    start=time.monotonic()
    stop.wait(.75)
    check(stop)
    cpu=ps.cpu_percent()
    dt=max(.01,time.monotonic()-start)
    io2=ps.net_io_counters()
    procs=[]
    for p in ps.process_iter():
        try:
            created,base=initial[p.pid]
            if created!=p.create_time() or not p.pid: continue
            x=p.cpu_times()
            procs.append((max(0,x.user+x.system-base)*100/dt/(ps.cpu_count() or 1),p.memory_info().rss,p.name()))
        except (KeyError,ps.Error,OSError): pass
    ram=ps.virtual_memory()
    disk=ps.disk_usage(Path.home().anchor)
    bat=battery(ps)
    def rank(idx):
        return ", ".join(n+" ("+(f"{c:.1f}%" if idx==0 else f"{m/1048576:.0f} MB")+")" for c,m,n in sorted(procs,key=lambda x:x[idx],reverse=True)[:5])
    head=f"CPU {cpu:.0f}%, memory {ram.percent:.0f}%, system drive {disk.free/2**30:.1f} GB free."
    rows=[head,"Largest CPU samples · "+rank(0),"Largest working sets · "+rank(1),
          f"RAM available {ram.available/2**30:.1f} GB of {ram.total/2**30:.1f} GB",
          "Battery "+(f"{bat.percent:.0f}% "+("plugged in" if bat.power_plugged else "on battery") if bat else "unavailable")]
    if io and io2:
        rows.append(f"All network adapters · receive {max(0,io2.bytes_recv-io.bytes_recv)/dt/1024:.1f} KB/s, send {max(0,io2.bytes_sent-io.bytes_sent)/dt/1024:.1f} KB/s")
    if ram.percent>=85: rows.append("Memory pressure is high. Save work and close unused tabs or apps from the memory list.")
    if cpu>85: rows.append("CPU load is high. Repeat this check in a minute to see whether the load persists.")
    if disk.percent>=90: rows.append("Low free disk space. Review large files and backups.")
    rows.append("Short sample only. This does not establish the cause of a slowdown or measure hardware health.")
    return Result("\n".join(rows),speak=head,evidence="psutil-sample")

def local_list(e,a,t,v):
    store=e.journal
    with store.lock,store.db as db:
        db.execute("CREATE TABLE IF NOT EXISTS personal(id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT, body TEXT, due TEXT, done INTEGER DEFAULT 0)")
        if a in {"remember","todo","remind"}:
            if not 1<=len(t.strip())<=500: raise Problem("Use 1–500 characters.")
            due=""
            if a=="remind":
                if not 1<=int(v)<=43200: raise Problem("Choose 1 to 43,200 minutes.")
                due=(datetime.now()+timedelta(minutes=int(v))).isoformat(timespec="seconds")
            n=db.execute("INSERT INTO personal(kind,body,due) VALUES(?,?,?)",(a,t,due)).lastrowid
            if db.execute("SELECT body FROM personal WHERE id=?",(n,)).fetchone()!=(t,): raise Problem("Could not verify the entry.")
            return Result("Saved #"+str(n)+(" · "+due.replace("T"," ") if due else "")+" · "+t,speak="Saved.",evidence="sqlite-readback")
        if a in {"complete","forget"}:
            sql="DELETE FROM personal WHERE id=? AND kind='remember'" if a=="forget" else "UPDATE personal SET done=1 WHERE id=? AND done=0 AND kind!='remember'"
            if db.execute(sql,(int(t),)).rowcount!=1: raise Problem("No matching active entry. Check the number.")
            return Result("Updated entry #"+t,evidence="sqlite-rowcount")
        kind="kind='remember'" if a=="memories" else "kind!='remember'"
        rows=db.execute("SELECT id,body,due FROM personal WHERE done=0 AND "+kind+" ORDER BY due='',due,id LIMIT 50").fetchall()
        return Result("\n".join(f"#{n}  {due.replace('T',' ')}  {text}" for n,text,due in rows) or "No active entries.",speak=f"You have {len(rows)} entries in this view.",evidence="sqlite-list")

def due_now(e):
    store=e.journal
    with store.lock,store.db as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='personal'").fetchone(): return []
        rows=db.execute("SELECT id,body FROM personal WHERE kind='remind' AND done=0 AND due<=?",(datetime.now().isoformat(),)).fetchall()
        db.executemany("UPDATE personal SET kind='todo' WHERE id=?",[(n,) for n,_ in rows])
        return rows

class Companion:
    def __init__(self,e):
        self.e=e
        self.cancel=threading.Event()
        self.monitor=False
        self.next_sample=0
        self.watch=None
        self.preview=None
        self.guard=threading.RLock()

    def halt(self):
        with self.guard:
            self.cancel.set()
            self.monitor=False
            self.watch=None
            if self.preview:
                self.preview.close()
                self.preview=None

    def alert(self,msg):
        e=self.e
        e.say("system",msg)
        if e.desktop and e.desktop.icon:
            try: e.desktop.icon.notify("Open JARVIS for details.","JARVIS alert")
            except Exception: pass
        if e.voice and e.voice.enabled and not e.busy:
            e.voice.speak("You have a JARVIS alert. Check your dashboard.")

    def loop(self,done):
        while not done.wait(5):
            try:
                e=self.e
                if e.voice and e.voice.enabled and e.cfg['files'] and not e.stop.is_set():
                    for n,body in due_now(e): self.alert(f"Reminder #{n} · {body}")
                if self.monitor and time.monotonic()>=self.next_sample:
                    import psutil
                    self.next_sample=time.monotonic()+60
                    b=battery(psutil)
                    issues=[]
                    if b and b.percent<=15 and not b.power_plugged: issues.append("Battery at or below 15%")
                    if psutil.virtual_memory().percent>=90: issues.append("Memory use at or above 90%")
                    if psutil.disk_usage(Path.home().anchor).percent>=95: issues.append("Less than 5% free disk space")
                    if issues and self.monitor:
                        self.alert(". ".join(issues))
                        self.next_sample+=540
                w=self.watch
                if w and e.online and e.cfg["web"] and e.cfg["mode"]=="auto" and time.monotonic()>=w[2]:
                    w[2]=time.monotonic()+900
                    try: new=page_hash(w[0],self.cancel)
                    except Exception:
                        if self.watch is w: self.alert("Website check failed. Next attempt in 15 minutes.")
                    else:
                        if self.watch is w and new!=w[1]:
                            w[1]=new
                            self.alert("Page text changed · "+w[0])
            except Exception:
                if not done.is_set(): self.e.say("warning","A background check failed. Will retry.")
                done.wait(55)

def page_hash(url,stop):
    parser=network.Article()
    parser.feed(network.get_public(url,stop,True))
    text=" ".join(parser.lines).strip()
    if not text: raise Problem("No static text to monitor.")
    return hashlib.sha256(text.encode()).hexdigest()

def hardware():
    """Read-only queries in the timeout-limited Windows worker."""
    from win32com.client import GetObject
    lines=[]
    def query(namespace,sql):
        try:
            service=GetObject("winmgmts:{impersonationLevel=impersonate}!\\\\.\\"+namespace)
            return list(service.ExecQuery(sql))[:12]
        except Exception:
            return []
    def attr(row,key,default=None):
        try: return row.Properties_(key).Value
        except Exception: return default
    for row in query(r"root\cimv2","SELECT Caption,Version,LastBootUpTime FROM Win32_OperatingSystem"):
        lines.append(str(attr(row,"Caption"))+" · "+str(attr(row,"Version"))+" · boot date "+str(attr(row,"LastBootUpTime"))[:8])
    status={0:"Healthy",1:"Warning",2:"Unhealthy",5:"Unknown"}
    for row in query(r"root\Microsoft\Windows\Storage","SELECT FriendlyName,HealthStatus FROM MSFT_PhysicalDisk"):
        lines.append(str(attr(row,"FriendlyName"))+" · reported health "+status.get(attr(row,"HealthStatus"),"unknown"))
    if not any("reported health" in x for x in lines): lines.append("Physical drive health unavailable.")
    design={attr(r,"InstanceName"):attr(r,"DesignedCapacity") for r in query(r"root\wmi","SELECT InstanceName,DesignedCapacity FROM BatteryStaticData")}
    for r in query(r"root\wmi","SELECT InstanceName,FullChargedCapacity FROM BatteryFullChargedCapacity"):
        d=design.get(attr(r,"InstanceName"))
        cap=attr(r,"FullChargedCapacity")
        if d and cap and 0<cap/d<1.5: lines.append(f"Battery full/design capacity estimate {100*cap/d:.1f}%")
    if not any("capacity estimate" in x for x in lines): lines.append("Battery capacity estimate unavailable.")
    for ns in [r"root\LibreHardwareMonitor",r"root\OpenHardwareMonitor"]:
        for r in query(ns,"SELECT Name,Value FROM Sensor WHERE SensorType='Temperature'"):
            name=attr(r,"Name") or ""
            value=attr(r,"Value")
            if "cpu" in name.lower() and isinstance(value,(int,float)) and 0<value<130: lines.append(f"{name} · {value:.1f} °C")
        if any("°C" in x for x in lines): break
    if not any("°C" in x for x in lines): lines.append("No compatible CPU temperature provider.")
    fixes=[attr(r,"HotFixID") for r in query(r"root\cimv2","SELECT HotFixID FROM Win32_QuickFixEngineering")]
    if fixes: lines.append("Sample of installed fixes (not a pending-update check) · "+", ".join(str(x) for x in fixes[:6]))
    if all("unavailable" in v or v.startswith("No compatible") for v in lines):
        return Result("\n".join(lines),False)
    return Result("\n".join(lines),evidence="windows-management")
