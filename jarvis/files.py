"""Named roots, conservative path resolution and reversible file operations."""
import os
import re
import stat
import time
from dataclasses import dataclass
from pathlib import Path

from .core import BASE, Problem, check
from .documents import ALLOWED, GROUPS, READ, digest

SENSITIVE = re.compile(r"(?i)(?:password|passcode|private.?key|api.?key|secrets?|credentials?|access.?token|cookies?|recovery.?codes?|wallet|^(?:desktop\.ini|thumbs\.db)$)")
RESERVED = re.compile(r"(?i)^(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)(?:\.|$)")


def roots():
    result = {"Workspace": BASE/"Files"}
    result["Workspace"].mkdir(parents=True, exist_ok=True)
    for name in ("Downloads","Documents","Desktop"):
        p = Path.home()/name
        if os.name=="nt":
            import winreg
            key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            field = {"Documents":"Personal", "Downloads":"{374DE290-123F-4565-9164-39C4925E467B}"}.get(name,name)
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key) as k:
                    p = Path(os.path.expandvars(winreg.QueryValueEx(k,field)[0]))
            except OSError:
                pass
        if p.is_absolute() and not str(p).startswith("\\") and p.is_dir():
            result[name]=p
    return result


def clean(name):
    if (not name or len(name)>160 or name.startswith((".","~"," ")) or name.endswith((" ",".")) or
        re.search(r'[\x00-\x1f<>:"/\\|?*\u202a-\u202e\u2066-\u2069]',name) or
        RESERVED.search(name) or SENSITIVE.search(name)):
        raise Problem("Private, reserved or unsafe path. Use a regular name inside an approved folder.")
    return name


def blocked(p):
    try:
        meta = p.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(meta.st_mode) or bool(getattr(meta,"st_file_attributes",0) & (0x400 | 0x2 | 0x4)) or (stat.S_ISREG(meta.st_mode) and meta.st_nlink>1)


@dataclass(frozen=True)
class Transfer:
    source: Path
    dest: Path
    signature: tuple
    copy: bool = False


def signature(p):
    s=p.stat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)


class Files:
    def __init__(self, places=None):
        self.places = places if places is not None else roots()
        self.last = None
        self.undo = []

    def path(self, raw, *, file=False, exists=False, directory=False):
        if raw.lower() in ("it","that","that file","the file","this file","latest result"):
            if not self.last:
                raise Problem("First find or create a file, or provide its path.")
            raw = self.label(self.last)
        bits=raw.replace("\\","/").split("/")
        root=next((key for key in self.places if key.lower()==bits[0].lower()),None)
        if root:
            bits.pop(0)
        elif bits[0].lower() in ("downloads","documents","desktop","workspace"):
            raise Problem("That Windows folder isn't available on this device.")
        base=self.places[root or "Workspace"]
        if len(bits)>15 or blocked(base) or not base.is_dir():
            raise Problem("Use a local, accessible root without links or cloud placeholders.")
        p=base
        for bit in bits:
            p=p/clean(bit)
            if blocked(p):
                raise Problem("Links, hidden items, reparse points and placeholders are blocked.")
        if not p.resolve().is_relative_to(base.resolve()):
            raise Problem("Path outside the approved folder.")
        if file and (not bits or p.suffix.lower() not in ALLOWED or p.is_dir()):
            raise Problem("Choose a supported document, image or media file.")
        if (exists and not p.exists()) or (directory and not p.is_dir()):
            raise Problem("No matching item. Bare names use Workspace. Try Downloads/name.pdf.")
        return p

    def label(self,p):
        for name,base in self.places.items():
            if p==base:
                return name
            if p.is_relative_to(base):
                return name+"/"+p.relative_to(base).as_posix()
        raise Problem("Item outside the approved folders.")

    def new(self,name):
        p=self.path(name,file=True)
        if p.exists() or not p.parent.is_dir():
            raise Problem("Choose an unused file name and an existing parent folder. Nothing was overwritten.")
        return p

    def find(self, term, folder, latest, stop):
        term=term.casefold().strip()
        extensions=READ if latest and term.lstrip(".") in {"document","documents"} else ALLOWED
        if latest and term.lstrip(".") in {"file","document","files","documents"}:
            term=""
        scan=[self.path(folder,directory=True)] if folder else list(self.places.values())
        found={}
        limited=False
        count=0
        start=time.monotonic()
        while scan:
            check(stop)
            p=scan.pop()
            try:
                if blocked(p):
                    limited=True
                    continue
                with os.scandir(p) as entries:
                    for entry in entries:
                        count+=1
                        if count>15000 or time.monotonic()-start>9:
                            return sorted(found, key=found.get, reverse=True)[:12],True
                        if count%50==0:
                            check(stop)
                        q=Path(entry.path)
                        try:
                            clean(q.name)
                            if blocked(q):
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                if self.label(q).count("/")<8:
                                    scan.append(q)
                                else:
                                    limited=True
                            elif (entry.is_file(follow_symlinks=False) and q.suffix.lower() in extensions and
                                  ((not term or q.suffix.lower()=="."+term.lstrip(".")) if latest else term in q.name.casefold())):
                                found[q]=entry.stat().st_mtime_ns
                        except (Problem,OSError):
                            continue
            except OSError:
                limited=True
        return sorted(found,key=found.get, reverse=True)[:12],limited

    def plan(self,a,t,v,stop):
        if a=="undo":
            if not self.undo:
                raise Problem("No reversible move from this session.")
            items=list(reversed(self.undo))
        elif a=="organize":
            base=self.path("Downloads",directory=True)
            items=[]
            for q in sorted(base.iterdir(),key=lambda p:p.name.casefold()):
                check(stop)
                group=next((k for k,s in GROUPS.items() if q.suffix.lower() in s),None)
                if not group or blocked(q) or not q.is_file():
                    continue
                try:
                    clean(q.name)
                except Problem:
                    continue
                dest=self.path("Downloads/"+group+"/"+q.name,file=True)
                if dest.exists():
                    raise Problem("Name collision at "+self.label(dest)+". Resolve it first. No moves started.")
                items.append(Transfer(q,dest,signature(q)))
                if len(items)==50:
                    break
            if not items:
                return []
        else:
            q=self.path(t,file=True,exists=True)
            if a=="rename":
                dest=q.with_name(clean(v))
            else:
                dest=self.path(v)
                if dest.is_dir():
                    dest=dest/q.name
            items=[Transfer(q,dest,signature(q),a=="copy")]
        for item in items:
            self.preflight(item, a=="organize")
        return items

    def preflight(self,item,folders=False):
        src=self.path(self.label(item.source),file=True,exists=True)
        dst=self.path(self.label(item.dest), file=True)
        if src.suffix.lower()!=dst.suffix.lower():
            raise Problem("Keep the file extension. Use Convert for a different format.")
        if signature(src)!=item.signature or dst.exists() or (not folders and not dst.parent.is_dir()):
            raise Problem("File changed, destination exists or folder missing. Check the items and try again.")
        if src.stat().st_size>512*1024*1024:
            raise Problem("File exceeds the 512 MiB transfer limit.")

    def apply(self,items,a,stop):
        if a!="undo" and items and not items[0].copy:
            self.undo=[]
        for item in items:
            check(stop)
            self.preflight(item, a=="organize")
            src,dst=item.source,item.dest
            if a=="organize":
                dst.parent.mkdir(exist_ok=True)
            before=digest(src,stop)
            self.preflight(item)
            check(stop)
            if item.copy:
                with src.open("rb") as fi, dst.open("xb") as fo:
                    while chunk:=fi.read(1024*512):
                        check(stop)
                        fo.write(chunk)
            else:
                if os.name=="nt":
                    os.rename(src,dst)  # Windows fails on existing targets.
                else:
                    os.link(src,dst)
                    os.unlink(src)
                if a=="undo":
                    self.undo.pop()
                else:
                    self.undo.append(Transfer(dst,src,signature(dst)))
            if (not dst.is_file() or src.exists()!=item.copy or digest(dst,stop)!=before):
                raise Problem("Transfer could not be verified. Inspect source and destination.")
            self.last=dst
