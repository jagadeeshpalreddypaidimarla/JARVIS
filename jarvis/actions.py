"""Explicit single-step integrations. No model can invent a recipient, package or keystroke."""
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlencode

from . import bridge,lab,accounts,surface,messages,catalog,workflows,advanced,storefront
from .accounts import GOOGLE
from .core import Problem,Result,Step,check,app_name,BROWSERS

PACKAGES={"vlc":"VideoLAN.VLC","7-zip":"7zip.7zip","7zip":"7zip.7zip","notepad++":"Notepad++.Notepad++",
          "vs code":"Microsoft.VisualStudioCode","visual studio code":"Microsoft.VisualStudioCode",
          "brave":"Brave.Brave","firefox":"Mozilla.Firefox","chrome":"Google.Chrome","python 3.12":"Python.Python.3.12"}
KEYS={"new tab":"^t","next tab":"^{TAB}","previous tab":"^+{TAB}","find":"^f",
      "zoom in":"^{ADD}","zoom out":"^{SUBTRACT}","reset zoom":"^0"}
EXPLICIT=bridge.KINDS|lab.KINDS|storefront.KINDS|set(advanced.RULES)|set(workflows.DIRECT) | catalog.KINDS | surface.KINDS | GOOGLE | {"software","wa_draft","wa_app","wa_send","shortcut","point","store_app","accessible"}

def direct(s):
    workflow=bridge.parse(s) or lab.parse(s) or storefront.parse(s,PACKAGES) or advanced.parse(s) or workflows.parse(s)
    if workflow: return workflow
    personal=re.fullmatch(r"(?is)(?:(?:send|draft) )?whats\s*app (?:desktop )?app (?:to )?(.+?)(?: saying |:\s*)(.+)",s)
    if personal:
        return messages.make("wa_app",personal[1],personal[2])
    request=surface.parse(s) or catalog.explicit(s) or messages.parse(s) or accounts.parse(s)
    if request:
        return request
    m=re.fullmatch(r"(?is)(?:please )?(draft|send)(?: a)? whatsapp(?: message)? to ([+0-9 ()-]+?)(?:\s*:\s*|\s+saying\s+)(.+)",s)
    if m:
        digits=re.sub(r"[ ()-]","",m[2]).removeprefix("+")
        if not re.fullmatch("[1-9][0-9]{7,14}",digits) or not 1<=len(m[3].strip())<=900:
            raise Problem("Use a full international number, then a colon and 1–900 characters.")
        return Step("wa_"+m[1].lower(),digits,m[3].strip())
    if re.match(r"(?i)(?:please )?(send|draft).*whats\s*app",s):
        raise Problem("Use Draft WhatsApp to +COUNTRYCODEPHONENUMBER: message. Sending needs a business account.")
    m=re.fullmatch(r"(?i)(?:please )?install (.+)",s)
    if m:
        package=PACKAGES.get(m[1].lower().rstrip("."))
        if not package:
            raise Problem("Available packages include VLC, 7-Zip, Notepad++, VS Code, Brave, Firefox, Chrome and Python 3.12.")
        return Step("software",package)
    if s.lower() in ("read visible text","read visible windows","scan visible windows","read screen text"):
        return Step("accessible")
    m=re.fullmatch(r"(?i)open (?:store|installed) app (.{1,80})",s)
    if m:
        return Step("store_app",m[1])
    m=re.fullmatch(r"(?i)(new tab|next tab|previous tab|find|zoom in|zoom out|reset zoom) in (.+)",s)
    if m:
        app=app_name(m[2])
        if app not in BROWSERS:
            raise Problem("Use a supported browser name for this shortcut.")
        return Step("shortcut",app,m[1].lower())
    m=re.fullmatch(r"(?i)point (?:at|to) (.{1,80}) in (.+)",s)
    if m:
        return Step("point",app_name(m[2]),m[1])
    return None


def preview(step):
    a,t,v=step.action,step.target,step.value
    if a=="software":
        return "Install this exact package from the WinGet community source? Review publisher and any Windows prompts. An installer already started may continue after Stop."
    if a=="wa_app":
        return "Request the registered WhatsApp desktop handler for +"+t+". The phone number and text go to this app. Check the chat and press Send yourself. No browser fallback."
    if a=="wa_draft":
        return "Open a WhatsApp draft for +"+t+"? The number and text are sent to wa.me in the URL and may appear in browser history. Press Send yourself in WhatsApp."
    if a=="wa_send":
        if not configured():
            raise Problem("WhatsApp Business Cloud API is not configured. Use Draft WhatsApp for a personal account.")
        return "SEND NOW via WhatsApp Business sender ID "+os.environ.get("JARVIS_WA_PHONE_ID","")+" to +"+t+". Check every digit and the exact message. This cannot be recalled."
    if a=="accessible":
        return "Inspect visible text and control names across normal desktop windows locally. Hide private information first."
    if a=="shortcut":
        return "Focus one matching browser and issue the selected browser shortcut. Keep your hands off the controls."
    if a=="point":
        return "Move the pointer to one matching visible button. No click."
    return "Launch a packaged Windows app with this exact display name."

def configured():
    return bool(re.fullmatch(r"[0-9]{5,30}",os.getenv("JARVIS_WA_PHONE_ID","")) and os.getenv("JARVIS_WA_TOKEN"))

def business_send(number,message,stop):
    if not configured() or not re.fullmatch("[1-9][0-9]{7,14}",number):
        raise Problem("Missing WhatsApp Business settings or invalid destination.")
    conn=http.client.HTTPSConnection("graph.facebook.com",443,timeout=15)
    check(stop)
    try:
        body={"messaging_product":"whatsapp","to":number,"type":"text","text":{"preview_url":False,"body":message}}
        conn.request("POST","/v27.0/"+os.environ["JARVIS_WA_PHONE_ID"]+"/messages",json.dumps(body),
                     {"Authorization":"Bearer "+os.environ["JARVIS_WA_TOKEN"],"Content-Type":"application/json"})
        response=conn.getresponse()
        if response.status!=200:
            return Result(f"WhatsApp HTTP {response.status}. Check the business account and conversation permissions before retrying.",False)
        data=json.loads(response.read(64000))
        if data["messages"][0]["id"] and data["contacts"][0]["input"].lstrip("+")==number:
            return Result("WhatsApp Business accepted the message. Delivery is not confirmed.",evidence="whatsapp-message-id")
    except (OSError,http.client.HTTPException,KeyError,IndexError,ValueError,TypeError,AttributeError):
        pass
    finally:
        conn.close()
    return Result("Message status unknown. Check WhatsApp before retrying. No automatic retry.",False)


def install(package,stop):
    if package not in PACKAGES.values():
        raise Problem("Unknown package.")
    exe=Path(os.environ["LOCALAPPDATA"])/"Microsoft/WindowsApps/winget.exe"
    if not exe.exists():
        raise Problem("Windows App Installer with WinGet is required.")
    def call(verb):
        check(stop)
        args=[str(exe),verb,"--id",package,"--exact","--source","winget","--disable-interactivity"]
        proc=subprocess.Popen(args,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,
                              env={k:v for k,v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY","JARVIS_WA_TOKEN")})
        deadline=time.monotonic()+(600 if verb=="install" else 35)
        while proc.poll() is None:
            if stop.wait(.15) or time.monotonic()>deadline:
                proc.terminate()
                raise Problem("Stopped waiting for WinGet. Check the installation before retrying.")
        return proc.returncode
    if call("list")==0:
        return Result("WinGet already lists "+package+".",evidence="winget-list")
    rc=call("install")
    if call("list")==0:
        return Result("WinGet lists "+package+" as installed.",evidence="winget-list")
    return Result(f"Install unverified (WinGet {rc}). Check App Installer, agreements and Windows permissions.",False)


def desktop_action(a,t,v):
    from . import windows as win
    import win32gui as gui
    if a=="store_app":
        import win32com.client
        folder=win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder")
        matches=[x for x in folder.Items() if x.Name.casefold()==t.casefold() and
                 re.fullmatch(r"[A-Za-z0-9._-]+_[a-z0-9]{13}![A-Za-z0-9._-]+",x.Path)]
        if len(matches)!=1:
            raise Problem("No unique packaged application matched. Use the exact Start menu display name.")
        win.spawn("Explorer","shell:AppsFolder\\"+matches[0].Path)
        ok=win.until(lambda:any(t.casefold() in title.casefold() for _,_,title in win.windows()),6)
        return Result("Matching window title observed." if ok else "Launch requested. No matching title detected.",bool(ok),evidence="window-title")
    if a=="accessible":
        import win32process
        out=[]
        for h,name,title in win.windows()[:18]:
            if gui.IsIconic(h) or name in {"pythonw.exe","python.exe"} or "JARVIS   /" in title:
                continue
            try:
                nodes=win.tree(h).descendants(depth=9)
                labels=[]
                for x in nodes[:500]:
                    if x.element_info.control_type not in {"Text","Button","MenuItem","TabItem","ListItem","Hyperlink"} or not x.is_visible():
                        continue
                    if x.element_info.element.CurrentIsPassword:
                        continue
                    text=x.window_text().strip()
                    if text and text not in labels:
                        labels.append(text[:180])
                    if len(labels)>=35:
                        break
                if labels:
                    out.append(name+"\n"+" · ".join(labels))
            except Exception:
                continue
        if not out:
            raise Problem("No readable accessibility labels. Try Read my screen with OCR.")
        return Result("Accessible names, partial view\n"+"\n\n".join(out)[:6500],evidence="uia-labels")
    h=win.one(t)
    if gui.IsIconic(h):
        gui.ShowWindow(h,9)
    try:
        gui.SetForegroundWindow(h)
    except Exception:
        pass
    if not win.until(lambda:gui.GetForegroundWindow()==h,1):
        raise Problem("Could not verify focus. No input sent.")
    if a=="shortcut" and t in BROWSERS and v in KEYS:
        from pywinauto.keyboard import send_keys
        before=gui.GetWindowText(h)
        if gui.GetForegroundWindow()!=h:
            raise Problem("Focus changed. No input sent.")
        send_keys(KEYS[v],pause=.025)
        ok=v in {"new tab","previous tab","next tab"} and win.until(lambda:gui.GetWindowText(h)!=before,2)
        return Result("Browser title changed." if ok else "Shortcut sent. Check the browser for the result.",bool(ok),evidence="browser-title")
    if a=="point":
        nodes=[x for x in win.tree(h).descendants(control_type="Button",depth=10)
               if x.is_visible() and x.window_text().strip().casefold()==v.casefold()]
        if len(nodes)!=1 or gui.GetForegroundWindow()!=h:
            raise Problem("No single visible button matched. Try Inspect first.")
        import win32api
        pt=nodes[0].rectangle().mid_point()
        win32api.SetCursorPos((pt.x,pt.y))
        ok=win32api.GetCursorPos()==(pt.x,pt.y)
        return Result("Pointer position checked. No click.",ok,evidence="cursor-position")
    raise Problem("Unsupported action.")


def execute(step,stop):
    a,t,v=step.action,step.target,step.value
    check(stop)
    if a=="wa_send":
        return business_send(t,v,stop)
    if a=="wa_app":
        from urllib.parse import quote
        try:
            os.startfile("whatsapp://send?phone="+t+"&text="+quote(v,safe=""))
        except OSError:
            raise Problem("No usable WhatsApp link handler. Open and sign in to WhatsApp for Windows or use Draft WhatsApp to NAME: TEXT.") from None
        return Result("Desktop draft requested. Check the chat and press Send yourself. No message was sent by JARVIS.",False)
    if a=="wa_draft":
        os.startfile("https://wa.me/"+t+"?"+urlencode({"text":v}))
        return Result("WhatsApp link requested. Check the recipient and press Send in WhatsApp. No send was attempted.",False)
    if a=="software":
        return install(t,stop)
    from .windows import run
    return run(a,stop,t,v)
