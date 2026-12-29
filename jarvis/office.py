"""Bounded local reports, verified copies and calendar drafts."""
from collections import defaultdict
from pathlib import Path
from datetime import datetime,timedelta,timezone
import io,os,re,uuid
from . import documents as doc
from .core import Problem,Result,check
from .files import blocked,clean,signature

def publish(e,stem,ext,data):
    raw="Workspace/"+stem+"-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")+ext
    p=e.files.path(raw)
    doc.publish(p,data,e.stop)
    if ext in doc.ALLOWED: e.files.last=p
    return Result("Saved and checksum verified · "+raw,evidence="sha256")

def calendar(e,stamp,title):
    try: start=datetime.strptime(stamp,"%Y-%m-%d %H:%M")
    except ValueError: raise Problem("Use Schedule 2027-01-15 16:30 Project meeting.") from None
    if "\n" in title or "\r" in title or len(title)>150: raise Problem("Use a short, single-line title.")
    local=lambda x:x.strftime("%Y%m%dT%H%M%S")
    title=title.replace("\\","\\\\").replace(",","\\,").replace(";","\\;")
    data=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//Local Assistant//EN","BEGIN:VEVENT",
          "UID:"+uuid.uuid4().hex+"@jarvis.local","DTSTAMP:"+local(datetime.now().astimezone( timezone.utc))+"Z",
          "DTSTART:"+local(start),"DTEND:"+local(start+timedelta(hours=1)),"SUMMARY:"+title,"END:VEVENT","END:VCALENDAR",""]
    r=publish(e,"Calendar",".ics","\r\n".join(data).encode())
    r.text+="\nOne-hour local calendar draft. Open the file to import it. No invitations sent."
    return r

def ppt():
    try: from pptx import Presentation
    except ImportError: raise Problem("Run Setup-Office.cmd with JARVIS closed for PowerPoint support.") from None
    return Presentation

def slides(e,topic,focus=""):
    import json
    make=ppt()
    raw=e.ai('Create a presentation as JSON with key slides containing 3 to 6 objects. Each has title and points, a list of 2 to 4 short factual bullet strings. Do not invent figures or citations. '+focus,topic,structured=True,private=bool(focus))
    try:
        rows=json.loads(raw)["slides"]
        if not isinstance(rows,list) or not 3<=len(rows)<=6: raise ValueError
        deck=make()
        title=deck.slides.add_slide(deck.slide_layouts[0])
        title.shapes.title.text=topic[:75]
        title.placeholders[1].text="JARVIS • AI draft for review"
        for row in rows:
            check(e.stop)
            if not isinstance(row["points"],list) or not 2<=len(row["points"])<=4: raise ValueError
            slide=deck.slides.add_slide(deck.slide_layouts[1])
            slide.shapes.title.text=row["title"].strip()[:62]
            frame=slide.placeholders[1].text_frame
            for i,line in enumerate(row["points"]):
                p=frame.add_paragraph() if i else frame.paragraphs[0]
                p.text=line.strip()[:130]
        buf=io.BytesIO()
        deck.save(buf)
        if len(make(io.BytesIO(buf.getvalue())).slides)!=len(rows)+1: raise ValueError
    except (ValueError,KeyError,AttributeError,TypeError): raise Problem("The AI slide data was incomplete. No file saved.") from None
    return publish(e,"Slides",".pptx",buf.getvalue())

def sheet(e,name):
    from openpyxl import load_workbook
    p=e.files.path(name,file=True,exists=True)
    if p.suffix.lower()!=".xlsx" or p.stat().st_size>15*1024*1024: raise Problem("Select an XLSX under 15 MB.")
    doc.safe_archive(p)
    b=load_workbook(p,read_only=True,data_only=True,keep_links=False)
    out=["First 8 sheets, 1,000 rows and 40 columns. Numeric cells only. Formula results can be missing or stale."]
    try:
        for w in b.worksheets[:8]:
            cols=defaultdict(list)
            for r in w.iter_rows(max_row=min(1000,w.max_row or 1000),max_col=min(40,w.max_column or 40),values_only=True):
                check(e.stop)
                for i,n in enumerate(r,1):
                    if type(n) in (int,float): cols[i].append(n)
            out.append(w.title+" · "+str(len(cols))+" numeric columns")
            for i,ns in cols.items():
                out.append(f"Column {i}: count {len(ns)}, total {sum(ns):.4g}, mean {sum(ns)/len(ns):.4g}, min {min(ns)}, max {max(ns)}")
    finally: b.close()
    return Result("\n".join(out)[:7600],evidence="xlsx-statistics")

def scan(e,folder):
    root=e.files.path(folder,directory=True)
    count=0
    for parent,dirs,files in os.walk(root):
        check(e.stop)
        dirs[:]=[d for d in dirs if not d.startswith((".","Study-","Backup-")) and not blocked(Path(parent)/d)][:50] if len(Path(parent).relative_to(root).parts)<4 else []
        for name in files:
            count+=1
            if count>4000: return
            try:
                p=e.files.path(e.files.label(Path(parent)/name),file=True,exists=True)
                if p.stat().st_size<=50*1024*1024: yield p
            except (OSError,Problem): continue

def duplicate(e,folder):
    sizes=defaultdict(list)
    for p in scan(e,folder): sizes[p.stat().st_size].append(p)
    total=0
    hashes=defaultdict(list)
    for size,group in sizes.items():
        if len(group)<2 or not size: continue
        for p in group:
            total+=size
            if total>512*1024*1024: break
            hashes[doc.digest(p,e.stop)].append(e.files.label(p))
    groups=["\n".join(g) for g in hashes.values() if len(g)>1]
    return Result("Limited checksum scan · no deletions. "+str(len(groups))+" duplicate groups found.\n"+"\n\n".join(groups)[:7200],evidence="sha256")

def copies(e,a,folder):
    items=[]
    total=0
    for p in scan(e,folder):
        if a=="study_copy" and p.suffix.lower() not in doc.READ: continue
        unit=re.search(r"(?i)\b(?:unit|module|chapter)[\s_-]*([1-9][0-9]?|iv|vi{0,3}|i{1,3})\b",p.stem.replace("_"," "))
        group=("Unit-"+unit[1].upper() if unit else "Unsorted") if a=="study_copy" else "Files"
        if len(items)>=60 or total+p.stat().st_size>150*1024*1024: break
        total+=p.stat().st_size
        items.append((p,group,signature(p)))
    if not items: raise Problem("No eligible files found in the scan limits.")
    name=("Study-" if a=="study_copy" else "Backup-")+datetime.now().strftime("%Y%m%d-%H%M%S")
    label="Workspace/"+name
    body="Copy only the following files to "+label+". Limited selection, not a complete backup.\n"+"\n".join(e.files.label(p)+" → "+g for p,g,_ in items)
    e.review("Review "+str(len(items))+" copies",body,a)
    check(e.stop)
    e.files.path(label).mkdir()
    for i,(p,group,sig) in enumerate(items,1):
        check(e.stop)
        if signature(e.files.path(e.files.label(p),exists=True,file=True))!=sig: raise Problem("A source changed. Check earlier copies.")
        e.files.path(label+"/"+group).mkdir(exist_ok=True)
        dest=e.files.new(label+"/"+group+"/"+str(i)+"-"+p.name)
        doc.publish(dest,p.read_bytes(),e.stop)
        if doc.digest(dest,e.stop)!=doc.digest(p,e.stop): raise Problem("Copy differs. Inspect "+label)
    return Result(f"{len(items)} copies verified in {label}. Original files retained. Limited selection.",evidence="sha256")
