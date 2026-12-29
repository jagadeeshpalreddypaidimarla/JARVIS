"""Launch with Start.cmd on Windows. The JS bridge intentionally has no generic dispatch."""
import multiprocessing
import os
from pathlib import Path
import threading

from jarvis.core import Problem
from jarvis.engine import Engine
from jarvis.desktop import Desktop, MUTEX, REOPEN, reopen_listener
import sys
from jarvis.voice import Voice


def reply(fn,*args):
    try:
        fn(*args)
        return ""
    except Problem as exc:
        return str(exc)
    except Exception as exc:
        return "Request failed ("+type(exc).__name__+")."


class Bridge:
    def __init__(self,engine):
        self._engine=engine

    def snapshot(self):
        return self._engine.state()

    def submit(self,message):
        return reply(self._engine.submit,message)

    def review(self,token,approved):
        return reply(self._engine.decide,token,approved)

    def test_input(self):
        return reply(self._engine.voice.test_input)

    def talk(self):
        return reply(self._engine.voice.talk)

    def microphone(self):
        return reply(self._engine.voice.listen)

    def hide_window(self):
        return reply(self._engine.desktop.hide)

    def quit_app(self):
        return reply(self._engine.desktop.quit)

    def login(self,enabled):
        return reply(self._engine.desktop.set_login,enabled)

    def stop(self):
        return reply(self._engine.emergency)

    def save(self,settings):
        return reply(self._engine.configure,settings)

    def clear(self):
        return reply(self._engine.clear)


def shortcut(engine,quit_event):
    import ctypes as ct
    from ctypes import wintypes
    ui=ct.windll.user32
    engine.hotkey=bool(ui.RegisterHotKey(None,781,0x4003,ord("J")))
    engine.talkkey=bool(ui.RegisterHotKey(None,782,0x4003,0x20))
    if not engine.hotkey:
        engine.say("warning","Ctrl + Alt + J unavailable. Use Stop or Escape in this window.")
    msg=wintypes.MSG()
    awake=ct.windll.kernel32.SetThreadExecutionState
    awake.argtypes=[ct.c_uint32]
    awake.restype=ct.c_uint32
    try:
        while not quit_event.wait(.04):
            desired=bool(engine.cfg["keep_awake"] and engine.voice.enabled and engine.voice.backend)
            if desired!=engine.keep_active and awake(0x80000000 | int(desired)):
                engine.keep_active=desired
            while ui.PeekMessageW(ct.byref(msg),None,0x0312,0x0312,1):
                if msg.wParam==781:
                    engine.emergency()
                elif msg.wParam==782:
                    if reply(engine.voice.talk):
                        engine.desktop.show()
    finally:
        awake(0x80000000)
        for hook in (781,782):
            ui.UnregisterHotKey(None,hook)


def main():
    if os.name!="nt":
        raise SystemExit("The desktop app requires Windows 11 x64. Run python -m unittest discover for portable tests.")
    import ctypes as ct
    import win32api,win32event,winerror
    os.environ["HF_HUB_OFFLINE"]="1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
    at_boot="--signin" in sys.argv[1:]
    tray_requested="--tray" in sys.argv[1:]
    mutex=win32event.CreateMutex(None,False,MUTEX)
    existing=win32api.GetLastError()==winerror.ERROR_ALREADY_EXISTS
    if existing:
        if not at_boot:
            try:
                import win32con
                signal=win32event.OpenEvent(getattr(win32con,"EVENT_MODIFY_STATE",0x0002),False,REOPEN)
                win32event.SetEvent(signal)
                win32api.CloseHandle(signal)
            except Exception:
                ct.windll.user32.MessageBoxW(None,"Close the previous JARVIS window, then run Start.cmd again.","JARVIS is already open",0x40)
        return
    signal=win32event.CreateEvent(None,False,False,REOPEN)
    engine=Engine()
    if at_boot and not engine.journal.listening():
        return
    import webview
    engine.voice=Voice(engine)
    desktop=Desktop(engine)
    page=Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
    window=webview.create_window("JARVIS   /   Personal assistant",html=page,js_api=Bridge(engine),
                                 width=1240,height=810,min_size=(880,620),background_color="#070c14")
    desktop.window=window
    engine.silence_screen=desktop.capture
    window.events.closing+=desktop.closing
    window.events.closed+=desktop.closed
    loaded=threading.Event()
    def mark_loaded(*args):
        loaded.set()
    window.events.loaded+=mark_loaded
    def launch():
        loaded.wait(2)
        if desktop.done.is_set():
            return
        threading.Thread(target=shortcut,args=(engine,desktop.done),daemon=True).start()
        threading.Thread(target=reopen_listener,args=(desktop,signal),daemon=True).start()
        desktop.start(at_boot or (tray_requested and engine.journal.listening()))
    try:
        webview.start(launch,gui="edgechromium",debug=False,private_mode=True)
    finally:
        if not desktop.done.is_set():
            desktop.closed()
        win32api.CloseHandle(mutex)


if __name__=="__main__":
    multiprocessing.freeze_support()
    if sys.stdout is None:
        sys.stdout=open(os.devnull,"w")
    if sys.stderr is None:
        sys.stderr=open(os.devnull,"w")
    try:
        main()
    except Exception as exc:
        if os.name=="nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,"Startup failed ("+type(exc).__name__+"). Run Check-Windows.cmd or Install-and-Start.cmd.","JARVIS",0x10)
        raise
