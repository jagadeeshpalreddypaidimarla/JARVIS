"""Windows adapters. Only named, installed applications and narrow UI patterns are supported."""
import io
import multiprocessing as mp
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.parse as url

from .core import BROWSERS, Problem, Result, app_name, check

EXES = {
    "Notepad":["notepad.exe"], "Calculator":["calculatorapp.exe","calculator.exe","calc.exe"],
    "Paint":["mspaint.exe","paintapp.exe"], "Explorer":["explorer.exe"],
    "Chrome":["chrome.exe"], "Edge":["msedge.exe"], "Brave":["brave.exe"], "Firefox":["firefox.exe"],
    "VS Code":["code.exe"], "Word":["winword.exe"], "Excel":["excel.exe"], "PowerPoint":["powerpnt.exe"]
}
REL = {"Chrome":"Google/Chrome/Application/chrome.exe", "Edge":"Microsoft/Edge/Application/msedge.exe",
       "Brave":"BraveSoftware/Brave-Browser/Application/brave.exe","Firefox":"Mozilla Firefox/firefox.exe",
       "VS Code":"Microsoft VS Code/Code.exe",
       **{k:"Microsoft Office/root/Office16/"+EXES[k][0] for k in ("Word","Excel","PowerPoint")}}


def installed(app):
    win=Path(os.environ.get("SystemRoot",r"C:\Windows"))
    if app=="Explorer":
        paths=[win/"explorer.exe"]
    elif app not in REL:
        exe={"Calculator":"calc.exe","Notepad":"notepad.exe","Paint":"mspaint.exe"}[app]
        paths=[win/"System32"/exe]
        if app=="Paint":
            paths.append(Path(os.environ["LOCALAPPDATA"])/"Microsoft/WindowsApps/mspaint.exe")
    else:
        paths=[Path(os.environ[x])/REL[app] for x in ("ProgramFiles","ProgramFiles(x86)","LOCALAPPDATA") if os.environ.get(x)]
        paths.append(Path(os.environ["LOCALAPPDATA"])/"Programs"/REL[app])
    for p in paths:
        if p.is_absolute() and p.is_file():
            return str(p)
    raise Problem(app+" was not found in a standard installation folder.")


def spawn(app,*args):
    exe=installed(app)
    env={k:v for k,v in os.environ.items() if k.upper() not in {"OPENAI_API_KEY","JARVIS_WA_TOKEN"}}
    subprocess.Popen([exe,*args],cwd=str(Path(exe).parent),shell=False,env=env,close_fds=True)


def windows(app=None):
    import psutil
    import win32gui as g
    import win32process
    result=[]
    def visit(h,_):
        if not g.IsWindowVisible(h) or not g.GetWindowTextLength(h):
            return
        try:
            pid=win32process.GetWindowThreadProcessId(h)[1]
            proc=psutil.Process(pid)
            name=proc.name().casefold()
            if app and name not in EXES[app]:
                if app!="Calculator" or name!="applicationframehost.exe":
                    return
                ids=[]
                g.EnumChildWindows(h,lambda c,_:ids.append(win32process.GetWindowThreadProcessId(c)[1]) or True,None)
                if not any(psutil.pid_exists(i) and psutil.Process(i).name().lower() in EXES[app] for i in ids):
                    return
            if app=="Explorer" and g.GetClassName(h)!="CabinetWClass":
                return
            if app and app!="Calculator":
                path=Path(proc.exe()).resolve()
                packaged=app in {"Notepad","Paint"} and str(path).lower().startswith(
                    str(Path(os.environ["ProgramFiles"])/"WindowsApps").lower()+"\\microsoft.")
                if not packaged and path!=Path(installed(app)).resolve():
                    return
            result.append((h,name,g.GetWindowText(h)[:150]))
        except (psutil.Error,OSError,Problem):
            return
    g.EnumWindows(visit,None)
    return result


def one(app):
    found=windows(app)
    if len(found)!=1:
        raise Problem(f"Expected one visible {app} window. Found {len(found)}. Open one window and retry.")
    return found[0][0]


def until(test,seconds=6):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        answer=test()
        if answer:
            return answer
        time.sleep(.15)
    return False


def tree(h):
    from pywinauto import Desktop
    return Desktop(backend="uia").window(handle=h).wrapper_object()


def capture():
    from PIL import ImageGrab
    stream=io.BytesIO()
    image=ImageGrab.grab(all_screens=True)
    image.save(stream,format="PNG")
    return stream.getvalue()


def ocr_image(data, executable=None):
    from PIL import Image
    im=Image.open(io.BytesIO(data))
    if im.width*im.height>35000000:
        raise Problem("Image too large for OCR.")
    im.thumbnail((4800,3200))
    image=io.BytesIO()
    im.convert("RGB").save(image,format="PNG")
    exe=executable or Path(os.environ["ProgramFiles"])/"Tesseract-OCR"/"tesseract.exe"
    if not Path(exe).is_file():
        raise Problem("Install Tesseract OCR in Program Files to use Read my screen.")
    opts=dict(creationflags=subprocess.CREATE_NO_WINDOW) if os.name=="nt" else {}
    proc=subprocess.run([str(exe),"stdin","stdout","-l","eng"],input=image.getvalue(),
                        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=15,**opts)
    text=proc.stdout.decode("utf-8","replace").strip()
    if proc.returncode or not text:
        raise Problem("No readable English text. Check Tesseract and its English language data.")
    return text[:5000]


def note(body):
    import ctypes as ct
    import win32gui as g
    # Never send global keystrokes. Insert at end in a visible, empty native editor only.
    if not windows("Notepad"):
        spawn("Notepad")
    if not until(lambda:windows("Notepad")):
        raise Problem("No Notepad window appeared.")
    h=one("Notepad")
    def editors():
        found=[]
        def visit(child,_):
            if g.IsWindowVisible(child) and g.GetClassName(child).lower() in {"edit","richeditd2dpt","richedit50w"}:
                found.append(child)
            return True
        g.EnumChildWindows(h,visit,None)
        return found
    matches=until(editors,3)
    if not matches or len(matches)!=1:
        raise Problem("Select one blank Notepad tab. No specific editor could be verified.")
    edit=matches[0]
    send=ct.windll.user32.SendMessageW
    send.argtypes=[ct.c_void_p,ct.c_uint,ct.c_size_t,ct.c_void_p]
    send.restype=ct.c_ssize_t
    def contents():
        length=send(edit,14,0,None)
        if length>16000 or length<0:
            raise Problem("Select an empty tab in Notepad.")
        buf=ct.create_unicode_buffer(length+2)
        send(edit,13,len(buf),ct.cast(buf,ct.c_void_p))
        return buf.value.replace("\r\n","\n").replace("\r","\n")
    if contents() or not g.IsChild(h,edit) or one("Notepad")!=h:
        raise Problem("Select an empty Notepad tab first. Existing text is protected.")
    payload=ct.create_unicode_buffer(body.replace("\r\n","\n").replace("\n","\r\n"))
    send(edit,0xB1,0,0)
    send(edit,0xC2,1,ct.cast(payload,ct.c_void_p))
    if contents()!=body.replace("\r\n","\n"):
        return Result("Text insertion could not be verified. Inspect Notepad before retrying.",False)
    return Result("Verified the text in Notepad. It is still unsaved.",evidence="editor-readback")


def controls(action,app,label):
    import win32gui as g
    h=one(app)
    root=tree(h)
    nodes=[x for x in root.descendants(depth=8) if x.element_info.control_type in
           ("Button","MenuItem","MenuBar","TabItem","CheckBox","ComboBox") and x.is_visible() and x.window_text()]
    if action=="inspect":
        if not nodes:
            raise Problem("No accessible controls were found.")
        return Result("Visible controls in "+app+" (up to 75)\n"+"\n".join(
            x.element_info.control_type+"  •  "+x.window_text()[:90] for x in nodes[:75]),evidence="uia-list")
    allowed={"Notepad":{"file","edit","view"},
             "Calculator":set("zero one two three four five six seven eight nine plus minus divide multiply equals clear backspace decimal separator point".split())|{"divide by","multiply by","decimal separator"}}
    if label.lower() not in allowed.get(app,set()):
        raise Problem("Only Calculator keys and Notepad File, Edit or View menus can be activated.")
    matched=[x for x in nodes if x.window_text().strip().casefold()==label.casefold() and x.is_enabled()]
    if len(matched)!=1 or not g.IsWindow(h) or one(app)!=h:
        raise Problem("No unique enabled control with that exact accessible name. Try Inspect first.")
    x=matched[0]
    if app=="Notepad":
        pattern=x.iface_expand_collapse
        pattern.Expand()
        success=until(lambda:pattern.CurrentExpandCollapseState==1,2)
    else:
        def display():
            return tuple(z.window_text() for z in root.descendants(control_type="Text") if z.element_info.automation_id=="CalculatorResults")
        before=display()
        x.iface_invoke.Invoke()
        success=until(lambda: bool(before) and bool(display()) and display()!=before,2)
    if not success:
        return Result("Control requested. No matching display change detected. Inspect the window.",False)
    return Result("Observed a change in "+app+" after "+label+".",evidence="uia-change")


def browse(action,t,v):
    from .network import address,public_url
    link=t if action=="browse" else "https://www.google.com/search?"+url.urlencode({"q":t})
    parts=public_url(link)
    address(parts.hostname)
    browser=app_name(v) if v else ""
    if browser:
        spawn(browser,link)
    else:
        os.startfile(link)
    # A handoff is not proof of a loaded page. Only claim the URL if UIA can see it.
    def observed():
        for b in ([browser] if browser else sorted(BROWSERS)):
            for h,_,_ in windows(b)[:2]:
                try:
                    for box in tree(h).descendants(control_type="Edit",depth=9):
                        label=box.window_text().lower()
                        if not ("address" in label or "search or enter" in label):
                            continue
                        value=box.iface_value.CurrentValue
                        if value.rstrip("/") in (link.rstrip("/"),link.removeprefix("https://").rstrip("/")):
                            return b
                except Exception:
                    continue
        return False
    time.sleep(.65)
    seen=until(observed,3)
    if seen:
        return Result("Verified the address in "+seen+". Page content was not checked.",evidence="address-bar")
    return Result("Sent the address to Windows. I couldn't verify it in a browser address bar.",False)


def native(action,t="",v="",data=None):
    import win32gui as g
    if action in {"read_clip","editors","focus_text","copy_text","copy_selected","select_text","paste_text","type_text","append_text"}:
        from .textboxes import native as box
        return box(action,t,v,data)
    if action in {"lab_layout","lab_scroll","lab_mark"}:
        from .lab import native as assist
        return assist(action,t,v,data)
    if action=="hardware":
        from .companion import hardware
        return hardware()
    if action in {"desktop_app","catalog","store_app","store_list"}:
        from .catalog import native as local
        return local(action,t,data)
    if action in {"scan_window","fill_field","use_button"}:
        from .surface import native as surface_native
        return surface_native(action,t,v,data)
    if action in {"accessible","shortcut","point","store_app"}:
        from .actions import desktop_action
        return desktop_action(action,t,v)
    if action=="capture":
        return capture()
    if action=="ocr":
        return Result("Local OCR • check for recognition errors\n"+ocr_image(data or capture()),evidence="ocr-text")
    if action=="windows":
        found=windows()
        return Result(f"{len(found)} visible windows\n"+"\n".join(n+"  •  "+title for _,n,title in found[:40]),evidence="window-list")
    if action=="note":
        return note(t)
    if action in {"browse","search"}:
        return browse(action,t,v)
    if action=="open_file":
        p=Path(t)
        if p.is_dir():
            spawn("Explorer",str(p))
            import win32com.client
            def match_folder():
                for w in win32com.client.Dispatch("Shell.Application").Windows():
                    try:
                        if Path(w.Document.Folder.Self.Path)==p:
                            return True
                    except Exception:
                        continue
                return False
            ok=until(match_folder)
        else:
            app={".txt":"Notepad",".md":"Notepad",".csv":"Notepad",".docx":"Word",".xlsx":"Excel",".pdf":"Edge"}.get(p.suffix.lower())
            if not app:
                raise Problem("Opening is limited to folders and supported documents.")
            spawn(app,str(p))
            ok=until(lambda:any(p.name.lower() in title.lower() or (app in {"Word","Excel"} and title.lower().startswith(p.stem.lower()))
                                for _,_,title in windows(app)))
        return Result("Observed the requested folder or document window." if ok else
                      "Opening requested. The document or folder could not be confirmed.",bool(ok),evidence="window-match")
    if action=="volume":
        from pycaw.pycaw import AudioUtilities
        endpoint=AudioUtilities.GetSpeakers().EndpointVolume
        endpoint.SetMasterVolumeLevelScalar(int(t)/100,None)
        cur=round(endpoint.GetMasterVolumeLevelScalar()*100)
        return Result(f"Speaker level reads {cur}%"+(" (muted)" if endpoint.GetMute() else ""),abs(cur-int(t))<=1,evidence="audio-readback")
    if action=="brightness":
        import screen_brightness_control as sbc
        sbc.set_brightness(int(t),display=0)
        cur=sbc.get_brightness(display=0)[0]
        return Result(f"Display 0 brightness reads {cur}%.",abs(cur-int(t))<=2,evidence="display-readback")
    app=app_name(t)
    if action=="launch":
        if windows(app):
            return Result(app+" already has a visible window.",evidence="window-found")
        spawn(app)
        ok=until(lambda:windows(app),10)
        return Result(app+" window detected." if ok else app+" launch requested. No matching window appeared.",bool(ok),evidence="window-found")
    if action=="window":
        h=one(app)
        if v=="close":
            g.PostMessage(h,0x0010,0,0)
            ok=until(lambda:not g.IsWindow(h),4)
        else:
            g.ShowWindow(h,{"minimize":6,"maximize":3,"restore":9}[v])
            ok=until(lambda:g.GetWindowPlacement(h)[1]=={"minimize":2,"maximize":3,"restore":1}[v],3)
        return Result(app+" • "+v+(" verified." if ok else " unverified. Check the window for a prompt."),bool(ok),evidence="window-state")
    if action in {"inspect","press"}:
        return controls(action,app,v)
    raise Problem("Unknown desktop action.")


def _worker(pipe,args):
    import sys
    sys.coinit_flags=0
    try:
        import pythoncom
        pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
        try:
            pipe.send((True,native(*args)))
        finally:
            pythoncom.CoUninitialize()
    except Problem as exc:
        pipe.send((False,str(exc)))
    except Exception as exc:
        pipe.send((False,"Windows adapter error ("+type(exc).__name__+"). Check permissions, drivers or app compatibility. Inspect the target before retrying."))
    finally:
        pipe.close()


def run(action,stop,t="",v="",data=None):
    if os.name!="nt":
        raise Problem("This action requires a Windows desktop.")
    if action=="launch":
        return fast_launch(app_name(t),stop)
    return isolated(_worker,(action,t,v,data),stop,28)


def fast_launch(app,stop):
    """The controller already runs off the UI thread. No additional interpreter for launches."""
    import win32gui as gui
    check(stop)
    found=windows(app)
    check(stop)
    if not found:
        spawn(app)
        deadline=time.monotonic()+10
        while not found and time.monotonic()<deadline:
            stop.wait(.095)
            check(stop)
            found=windows(app)
    if not found:
        return Result("No matching window appeared for "+app+".",False)
    h=found[0][0]
    check(stop)
    if gui.IsIconic(h):
        gui.ShowWindow(h,9)
    try:
        gui.SetForegroundWindow(h)
    except Exception:
        pass
    if not gui.IsWindowVisible(h) or gui.IsIconic(h):
        return Result("Could not restore "+app+". Check its taskbar icon.",False)
    if gui.GetForegroundWindow()!=h:
        return Result(app+" is open. Windows kept another window in front.",evidence="window-visible")
    return Result(app+" is in front.",evidence="foreground-window")


def isolated(worker,args,stop,seconds):
    ctx=mp.get_context("spawn")
    reader,writer=ctx.Pipe(duplex=False)
    process=ctx.Process(target=worker,args=(writer,args),daemon=True)
    check(stop)
    process.start()
    writer.close()
    try:
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            check(stop)
            if reader.poll(.12):
                ok,value=reader.recv()
                check(stop)
                if not ok:
                    raise Problem(value)
                return value
        raise Problem("Worker timeout. Check the target before retrying.")
    except EOFError:
        raise Problem("Worker ended without verification. Inspect the target.") from None
    finally:
        reader.close()
        process.join(.25)
        if process.is_alive():
            process.terminate()
            process.join(1)
