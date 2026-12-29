"""Private store, activity samples, revisioned macros and safe checkpoints."""
import json,os,time,threading,re,hashlib
from collections import deque
from datetime import datetime
from pathlib import Path
from .core import check,Problem,Result,Step,validate
from . import team

SAFE={"performance","clock","agenda","latest","find","launch","windows","background","hardware","duplicates","integrity","structure","syntax","backup","sheet","study_copy","desktop_app","open_file","inspect","organize","screen_help","screenshot"}
AUTO={"performance","clock","agenda","background","launch","latest"}

class Hub:
    def __init__(self,e):
        self.e=e
        self.db=e.journal.db
        self.lock=e.journal.lock
        self.card=("",False)
        self.agent="Idle"
        self.model=""
        self.events=deque(maxlen=12)
        self.metrics=deque(maxlen=80)
        self.screen=None
        self.timer=None
        self.pdf=None
        self.popups=None
        self.queued=None
        with self.lock,self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS hub(bucket TEXT,name TEXT,body TEXT,modified REAL,PRIMARY KEY(bucket,name))")
    def put(self,bucket,key,data):
        raw=json.dumps(data,ensure_ascii=False)
        with self.lock,self.db:
            self.db.execute("INSERT OR REPLACE INTO hub VALUES(?,?,?,?)",(bucket,key,raw,time.time()))
            if self.db.execute("SELECT body FROM hub WHERE bucket=? AND name=?",(bucket,key)).fetchone()!=(raw,):
                raise Problem("Storage verification failed.")
    def read(self,bucket,key,default=None):
        with self.lock:
            row=self.db.execute("SELECT body FROM hub WHERE bucket=? AND name=?",(bucket,key)).fetchone()
        return json.loads(row[0]) if row else default
    def all(self,bucket):
        with self.lock:
            rows=self.db.execute("SELECT name,body FROM hub WHERE bucket=? ORDER BY modified DESC LIMIT 200",(bucket,)).fetchall()
        return [(name,json.loads(raw)) for name,raw in rows]
    def search(self,bucket,q):
        return "\n".join(k+" · "+str(x) for k,x in self.all(bucket) if q.casefold() in (k+" "+str(x)).casefold())[:4500]
    def stage(self,name,msg):
        with self.e.lock:
            self.agent=name
            self.events.append((time.strftime("%H:%M:%S"),name,msg))
            self.e.current=name+" · "+msg
    def state(self):
        timer=self.timer
        return dict(agent=self.agent if self.e.busy else "Idle",model=self.model if self.e.busy else "",
            events=list(self.events),metrics=list(self.metrics),timer=timer[0] if timer else "",
            pdf=self.pdf is not None,popups=self.popups is not None,has_frame=self.screen is not None)
    def stop(self):
        self.timer=self.pdf=self.popups=self.queued=self.screen=None
    def sample(self):
        import psutil
        from .companion import battery
        bat=battery(psutil)
        counters=psutil.net_io_counters()
        sample=[int(time.time()),psutil.cpu_percent(),psutil.virtual_memory().percent,psutil.disk_usage(Path.home().anchor).percent,
                round(bat.percent) if bat else -1,(counters.bytes_sent+counters.bytes_recv) if counters else 0]
        with self.e.lock:
            if self.e.cfg["telemetry"] and not self.e.stop.is_set(): self.metrics.append(sample)
    def loop(self,done):
        last=0
        while not done.wait(3):
            try:
                if self.e.cfg["telemetry"] and not self.e.stop.is_set(): self.sample()
                if time.monotonic()-last>=12:
                    last=time.monotonic()
                    self.tick()
            except Exception:
                self.e.say("warning","A background observation failed. Check permissions or turn off the watch.")
                done.wait(45)
    def tick(self):
        e=self.e
        if e.stop.is_set(): return
        timer=self.timer
        if timer and time.time()>=timer[1] and not e.busy:
            name,at,seconds,version=timer
            with e.lock:
                if e.stop.is_set() or self.timer is not timer or e.busy: return
                self.timer=None
                try: rec=self.recipe(name)
                except Problem: return e.companion.alert("Timer stopped. Check permissions and saved steps.")
                if rec["version"]!=version:
                    return e.companion.alert("Scheduled workflow changed. Schedule it again.")
                self.timer=(name,time.time()+seconds,seconds,version)
                e.submit("Run workflow "+name,"scheduler")
        watch=self.pdf
        if watch is not None and e.cfg["files"]:
            now=pdf_names(e)
            found=now-watch
            if self.pdf is watch:
                self.pdf=now
                if found:
                    self.queued=sorted(found)[0]
                    e.companion.alert(f"{len(found)} new PDF(s). Say Sort new PDF to review the first.")
        windows=self.popups
        if windows is not None and e.cfg["screen"]:
            now=window_ids()
            if self.popups is windows:
                self.popups=now
                if now-windows: e.companion.alert("New visible window detected. Say List windows to inspect.")
    def compile(self,body):
        from . import planner
        lines=[x.strip() for x in re.split(r"(?i)\s+then\s+|\n|;",body) if x.strip()]
        if not 1<=len(lines)<=8: raise Problem("Give one to eight commands separated by then.")
        steps=[]
        for line in lines:
            if re.match(r"(?i)^(save|run|schedule|resume|test) workflow",line): raise Problem("Nested workflows are disabled.")
            parsed=planner.parse(line,self.e.cfg)
            if not parsed or any(s.action not in SAFE for s in parsed): raise Problem("Unsupported step. Try Open Calculator then Check laptop performance.")
            steps+=parsed
        validate(steps,self.e.cfg)
        return [vars(s) for s in steps]
    def recipe(self,name,version=None):
        records=self.read("recipes",name.casefold(),[])
        if not records: raise Problem("No saved workflow with that name.")
        rec=records[-1] if version is None else next((r for r in records if r["version"]==version),None)
        if not rec: raise Problem("Saved version no longer available.")
        if self.compile(rec["body"])!=rec["steps"]: raise Problem("Action meanings changed. Review and save the workflow again.")
        return rec
    def flow(self,a,name,value):
        e=self.e
        name=name.casefold()
        if a=="list_flows":
            return Result("\n".join(k+" v"+str(v[-1]["version"])+" · "+v[-1]["body"] for k,v in self.all("recipes"))[:7000] or "No saved workflows.")
        if a=="stop_timer": self.timer=None; return Result("Recurring workflow off.")
        if a=="save_flow":
            steps=self.compile(value)
            history=self.read("recipes",name,[])
            n=history[-1]["version"]+1 if history else 1
            timer=self.timer
            if timer and timer[0]==name: self.timer=None
            self.put("recipes",name,history[-9:]+[dict(version=n,body=value,steps=steps)])
            return Result(f"Saved {name} v{n} with {len(steps)} checked steps.",evidence="recipe-readback")
        cp=self.read("runs",name)
        if a=="resume_flow" and (not cp or cp["state"]=="complete"): raise Problem("No unfinished run.")
        rec=self.recipe(name,cp["version"] if a=="resume_flow" else None)
        plan=[Step(**s) for s in rec["steps"]]
        desc="\n".join(f"{i+1}. "+s.describe() for i,s in enumerate(plan))
        if a=="dry_run": return Result("Validated permissions and command structure. No actions started.\n"+desc)
        if a=="schedule_flow":
            if any(s.action not in AUTO for s in plan) or not 5<=int(value)<=1440:
                raise Problem("Use 5–1440 minutes and only clock, performance, background, tasks, latest file or built-in app launches.")
            e.review("Approve recurring actions?",desc+"\nEvery "+value+" minutes while running. Replaces the previous timer.",a)
            with e.lock:
                check(e.stop)
                self.timer=(name,time.time()+int(value)*60,int(value)*60,rec["version"])
            return Result("Timer active for "+name+". Say Stop schedule to cancel.")
        start=cp["next"] if a=="resume_flow" else 0
        auto=getattr(e,"source","")=="scheduler"
        if auto and any(s.action not in AUTO for s in plan): raise Problem("Scheduled action no longer allowed.")
        if not auto or e.cfg["review"]:
            e.review("Resume from step "+str(start+1) if start else "Run saved workflow?",desc+"\nCheck the previous result before repeating an interrupted step.",a)
        if a=="resume_flow" and cp["state"]=="running" and plan[start].action not in AUTO:
            raise Problem("Prior step outcome is unknown. Inspect the target before starting a fresh workflow.")
        e.plan=[s.describe() for s in plan]
        out=[]
        for i in range(start,len(plan)):
            check(e.stop)
            item=plan[i]
            e.index=i+1
            self.stage(team.owner(item.action),f"{i+1}/{len(plan)} · "+item.action)
            self.put("runs",name,dict(version=rec["version"],next=i,state="running"))
            e.journal.record(e.id,item.action,"running")
            outer=e.plan
            e.plan=[item.describe()]
            try:
                result=e.execute(item,False)
            except Exception:
                e.journal.record(e.id,item.action,"failed")
                raise
            finally: e.plan=outer
            e.journal.record(e.id,item.action,"verified" if result.verified else "unverified")
            if not result.verified: return Result(result.text+"\nStopped at step "+str(i+1),False)
            out.append(str(i+1)+". "+result.text[:500])
            self.put("runs",name,dict(version=rec["version"],next=i+1,state="complete" if i+1==len(plan) else "between"))
        return Result("\n".join(out),speak="Workflow complete.",evidence="step-results")

def window_ids():
    from .windows import windows
    return {h for h,app,title in windows()}

def pdf_names(e):
    from .files import blocked
    root=e.files.path("Downloads",directory=True)
    return {f.name for f in root.glob("*.pdf") if not blocked(f) and f.is_file()}

def sort_pdf(e):
    from .files import clean
    from .documents import read_document
    name=e.hub.queued
    if not name: raise Problem("No pending new PDF.")
    p=e.files.path("Downloads/"+clean(name),file=True,exists=True)
    text,_=read_document(p,e.stop)
    check(e.stop)
    labels={"Networks":r"\b(tcp|router|network|osi)\b","Programming":r"\b(class|java|python|compiler|programming)\b","Algorithms":r"\b(algorithm|knapsack|complexity|dijkstra)\b","Math":r"\b(matrix|calculus|theorem)\b"}
    scores={k:len(re.findall(v,text[:6000],re.I)) for k,v in labels.items()}
    subject=max(scores,key=scores.get) if max(scores.values()) else "Unsorted"
    dest="Workspace/"+subject+"-"+p.name
    e.files.new(dest)
    return e.execute(Step("move",e.files.label(p),dest),False)
