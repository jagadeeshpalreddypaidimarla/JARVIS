"""Windows user-session tray, lifecycle and opt-in sign-in shortcut."""
import os
from pathlib import Path
import queue
import sys
import threading
import time

from .core import Problem
from .models import status
from .network import connected

MUTEX=r"Local\JarvisDeskDesktopInstance"
REOPEN=r"Local\JarvisDeskShowDashboardV2"
OWNER="JARVIS Desktop - user sign-in launcher v2"
ROOT=Path(__file__).resolve().parents[1]


def sign_in(enabled=None):
    """Manage this installation's own shortcut. Leave other shortcuts untouched."""
    import pythoncom
    from win32com.shell import shell,shellcon
    import win32com.client
    pythoncom.CoInitialize()
    try:
        location=Path(shell.SHGetFolderPath(0,shellcon.CSIDL_STARTUP,None,0))/"JARVIS Desktop.lnk"
        app=ROOT/"app.py"
        binary=Path(sys.executable).with_name("pythonw.exe")
        if not binary.is_file() or not app.is_file():
            raise Problem("The local Windows launcher is unavailable. Run Install-and-Start.cmd.")
        ws=win32com.client.Dispatch("WScript.Shell")
        args='"'+str(app)+'" --signin'
        if location.is_symlink():
            raise Problem("Unexpected link at the sign-in shortcut location.")
        link=ws.CreateShortcut(str(location))
        if location.exists():
            if link.Description!=OWNER or Path(link.TargetPath)!=binary or link.Arguments!=args:
                raise Problem("A different JARVIS sign-in shortcut exists. Inspect it in shell:startup.")
            if enabled is False:
                location.unlink()
        elif enabled is True:
            link.TargetPath=str(binary)
            link.WorkingDirectory=str(ROOT)
            link.Arguments=args
            link.Description=OWNER
            link.Save()
        if enabled is not None and location.is_file()!=enabled:
            raise Problem("Could not verify the sign-in shortcut.")
        return location.is_file()
    finally:
        pythoncom.CoUninitialize()


class Desktop:
    def __init__(self,engine,window=None):
        self.engine=engine
        self.window=window
        self.done=threading.Event()
        self.refresh=threading.Event()
        self.requests=queue.Queue()
        self.exiting=False
        self.hidden=False
        self.has_tray=False
        self.at_login=False
        self.start_error=""
        self.icon=None
        self.capture_hidden=False
        self._login_lock=threading.Lock()
        engine.desktop=self

    def info(self):
        return {"tray":self.has_tray,"login":self.at_login,"error":self.start_error,"hidden":self.hidden}

    def set_login(self,enabled):
        if type(enabled)!=bool:
            raise Problem("Choose whether to start JARVIS at sign-in.")
        with self._login_lock:
            self.at_login=sign_in(enabled)
            self.start_error=""

    def show(self):
        if not self.exiting:
            self.requests.put("show")

    def hide(self):
        if not self.has_tray or self.exiting:
            raise Problem("Tray unavailable. Minimize JARVIS instead.")
        if self.engine.pending:
            raise Problem("Approve or cancel the pending request before hiding.")
        self.requests.put("hide")

    def attention(self):
        # Opening a review must not depend on a hidden WebView's JavaScript timers.
        self.show()

    def closing(self,*args):
        if self.exiting or not self.has_tray:
            return True
        if self.engine.pending:
            self.show()
        else:
            self.requests.put("hide")
        return False

    def quit(self):
        if not self.exiting:
            self.exiting=True
            self.engine.shutdown()
            self.requests.put("quit")

    def closed(self,*args):
        self.exiting=True
        self.done.set()
        self.refresh.set()
        self.engine.shutdown()
        if self.icon:
            try:
                self.icon.stop()
            except Exception:
                pass

    def capture(self,hide):
        if hide:
            self.capture_hidden=self.hidden
            if not self.capture_hidden:
                self.window.hide()
        elif not self.hidden and not self.capture_hidden and not self.exiting:
            self.window.show()

    def process(self,action):
        if action=="quit":
            self.window.destroy()
        elif action=="hide" and self.has_tray and not self.engine.pending:
            self.window.hide()
            self.hidden=True
        else:
            self.window.show()
            self.hidden=False
            try:
                self.window.restore()
            except Exception:
                pass

    def pump(self):
        while not self.done.is_set():
            try:
                action=self.requests.get(timeout=.25)
            except queue.Empty:
                continue
            try:
                self.process(action)
            except Exception:
                if action=="quit":
                    self.exiting=False
                self.engine.say("warning","Window action failed. Use the tray or reopen Start.cmd.")

    def _tray(self,at_boot):
        try:
            from pystray import Icon,Menu,MenuItem
            from PIL import Image,ImageDraw
            def symbol(active):
                image=Image.new("RGBA",(64,64))
                d=ImageDraw.Draw(image)
                color="#52efff" if active else "#fba653"
                d.ellipse((2,2,61,61),fill="#091829",outline=color,width=5)
                d.line([(21,17),(43,17),(43,37),(39,45),(29,47),(21,42)],fill=color,width=6)
                return image
            symbols=[symbol(False),symbol(True)]
            def talk():
                try: self.engine.voice.talk()
                except Problem as exc:
                    self.engine.say("warning",str(exc))
                    self.show()
            def resume():
                if not self.engine.voice.enabled:
                    self.engine.voice.start()
            menu=Menu(MenuItem("Open JARVIS",self.show,default=True),
                      MenuItem("Talk once",talk),MenuItem("Resume listening",resume),
                      MenuItem("Stop listening and cancel",self.engine.emergency),
                      Menu.SEPARATOR,MenuItem("Quit JARVIS",self.quit))
            self.icon=Icon("JarvisDesktop",symbols[0],"JARVIS • starting",menu)
            def ready(icon):
                if self.done.is_set():
                    icon.stop()
                    return
                try:
                    icon.visible=True
                    self.has_tray=True
                    if at_boot:
                        self.requests.put("hide")
                    last=None
                    while not self.done.wait(.4):
                        voice=self.engine.voice
                        active=bool(voice.enabled and voice.backend)
                        title="JARVIS • "+voice.status
                        if self.engine.pending:
                            title+=" • Approval needed"
                        if last!=(active,title):
                            icon.icon=symbols[int(active)]
                            icon.title=title
                            last=(active,title)
                except Exception:
                    self.has_tray=False
                    self.show()
                    icon.stop()
            self.icon.run(setup=ready)
        except Exception:
            pass
        finally:
            self.has_tray=False
            if not self.exiting:
                self.show()
                self.engine.say("warning","Tray unavailable. Use Minimize to keep listening. X now exits.")

    def prepare_ai(self,cfg):
        e=self.engine
        with e.lock:
            if e.cfg is not cfg or self.done.is_set(): return
            if not cfg["local"] or not cfg.get("preload"):
                self.prepared=None
                e.warm_status=""
                return
            name=cfg["local_model"]
            if e.models.get("state")!="ready":
                self.prepared=None
                e.warm_status="Waiting for the selected local model."
                return
            if getattr(self,"prepared",None)==name or e.busy or e.stop.is_set(): return
            self.prepared=name
            stop=e.stop
            e.warm_status="Loading "+name+" in the background…"
        from .network import warmup
        try:
            start=time.monotonic()
            ok=warmup(cfg,stop)
            note=f"Last preload completed in {time.monotonic()-start:.1f}s. Ollama may release idle models." if ok else "Preload unconfirmed. Ordinary requests remain available."
        except Exception:
            note="Preload unavailable. Try a normal question or restart Ollama."
        with e.lock:
            if e.cfg is cfg and not self.done.is_set():
                e.warm_status=note if not stop.is_set() else "Preload cancelled."
            elif e.cfg is not cfg: self.prepared=None

    def monitor(self):
        last=0
        while not self.done.is_set():
            force=self.refresh.is_set()
            self.refresh.clear()
            cfg=self.engine.cfg
            try:
                self.engine.online=connected() if cfg["mode"]=="auto" else False
                if force or time.monotonic()-last>=25 or not last:
                    self.engine.models=status(cfg)
                    self.prepare_ai(cfg)
                    last=time.monotonic()
            except Exception:
                self.engine.models={"state":"offline","models":[]}
            self.refresh.wait(6)

    def start(self,at_boot):
        if self.done.is_set():
            return
        for worker,args in ((self.engine.hub.loop,(self.done,)),(self.engine.companion.loop,(self.done,)),(self.pump,()),(self.monitor,()),(self._tray,(at_boot,))):
            threading.Thread(target=worker,args=args,daemon=True).start()
        try:
            with self._login_lock:
                self.at_login=sign_in()
        except Exception as exc:
            self.start_error=str(exc) if isinstance(exc,Problem) else "Cannot read Windows sign-in settings."
        with self.engine.lock:
            if not self.exiting and self.engine.journal.listening():
                self.engine.voice.start(remember=False)


def reopen_listener(desktop,handle):
    import win32event
    while not desktop.done.is_set():
        if win32event.WaitForSingleObject(handle,300)==win32event.WAIT_OBJECT_0:
            desktop.show()
