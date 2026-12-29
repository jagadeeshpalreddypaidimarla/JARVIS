"""Common policy, durable preferences and a private activity journal."""
import json
import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path


class Problem(Exception):
    """Safe to show in the dashboard. Never present raw provider exceptions."""


class Cancelled(Problem):
    pass


def check(stop):
    if stop.is_set():
        raise Cancelled("Stopped. Earlier actions may still have taken effect.")


BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "JarvisDesk"
DEFAULTS = dict(
    preload=False, telemetry=False, specialist_model="", wake_alias="",
    mode="auto", cloud=False, local=True, speech=True, follow=False, language="en",
    apps=True, files=True, changes=True, web=True, screen=True, controls=True,
    mic_device="", keep_awake=False, review=False, sensitivity=7, voice="", local_model="qwen2.5:3b",
    cloud_model="gpt-5.4-mini", vision_model="moondream", study="VS Code, Notepad, Calculator",
    routine="Open Notepad\nOpen Calculator\nFind my latest PDF",
)
LANGUAGES = ["auto", "en", "hi", "te", "ta", "kn", "ml", "mr", "bn", "ur", "es", "fr", "de", "ja", "zh"]
APPS = {
    "notepad": "Notepad", "calculator": "Calculator", "calc": "Calculator",
    "chrome": "Chrome", "google chrome": "Chrome", "edge": "Edge", "microsoft edge": "Edge",
    "brave": "Brave", "brave browser": "Brave", "firefox": "Firefox", "mozilla firefox": "Firefox",
    "vs code": "VS Code", "visual studio code": "VS Code", "vscode": "VS Code", "code": "VS Code",
    "paint": "Paint", "explorer": "Explorer", "file explorer": "Explorer",
    "word": "Word", "microsoft word": "Word", "excel": "Excel", "microsoft excel": "Excel",
    "powerpoint": "PowerPoint", "microsoft powerpoint": "PowerPoint",
}
BROWSERS = {"Chrome", "Edge", "Brave", "Firefox"}
SECRET = re.compile(
    r"(?i)(?:\b(?:password|passcode|passwd|secret|otp|pin|api[ _-]?key|access[ _-]?token|authorization|bearer|private key|cookie|sessionid)\b\s*(?:is|[:=]|\s)\s*\S+"
    r"|(?:sk-|gh[pousr]_|github_pat_|AKIA|AIza)[a-zA-Z0-9_-]{10,}|-----BEGIN [^-\n]*PRIVATE KEY|eyJ[\w-]{15,}\.[\w-]{6,}\.[\w-]+)"
)
def redact(text):
    return SECRET.sub("[redacted]", str(text))


def app_name(name):
    try:
        return APPS[name.strip().lower()]
    except KeyError:
        raise Problem("Choose a registered application. Type “help” to see the list.") from None


def preferences(values):
    if type(values) != dict or values.keys() - DEFAULTS.keys():
        raise Problem("Unknown setting.")
    cfg = {**DEFAULTS, **values}
    if any(type(cfg[k]) != type(v) for k, v in DEFAULTS.items()):
        raise Problem("Invalid setting type.")
    if cfg["language"] not in LANGUAGES or cfg["mode"] not in ("auto", "offline"):
        raise Problem("Unsupported language or mode.")
    if not 3 <= cfg["sensitivity"] <= 60 or len(cfg["voice"]) > 160:
        raise Problem("Check microphone threshold and voice.")
    if len(cfg["mic_device"])>240:
        raise Problem("Select a microphone from the list.")
    if cfg["wake_alias"] and (not re.fullmatch("[A-Za-z]{4,16}",cfg["wake_alias"]) or cfg["wake_alias"].lower() in ("stop","cancel","pause","emergency","quit")):
        raise Problem("Use a distinctive 4–16 letter English wake name.")
    for k in ["local_model", "cloud_model", "vision_model"]+(["specialist_model"] if cfg["specialist_model"] else []):
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,79}", cfg[k]) or "cloud" in cfg[k].lower():
            raise Problem("Choose a valid model name. Cloud tags on local models are blocked.")
    study = [app_name(s) for s in cfg["study"].split(",")]
    if not 1 <= len(study) <= 6:
        raise Problem("Study mode takes one to six apps.")
    cfg["study"] = ", ".join(dict.fromkeys(study))
    from .planner import routine
    routine(cfg)
    return cfg


class Journal:
    def __init__(self, folder):
        folder.mkdir(exist_ok=True, parents=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(folder / "state.sqlite", check_same_thread=False, timeout=4)
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, data TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, at TEXT, task TEXT, action TEXT, state TEXT, ms INTEGER, detail TEXT)")
            self.db.execute("UPDATE log SET state='interrupted' WHERE state='running'")

    def get(self):
        with self.lock:
            row = self.db.execute("SELECT data FROM settings WHERE id=1").fetchone()
            return preferences(json.loads(row[0]) if row else {})

    def save(self, cfg):
        cfg = preferences(cfg)
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (1,?)", (json.dumps(cfg),))

    def listening(self):
        # Independent of the settings form so stale forms can never undo Stop.
        with self.lock:
            row=self.db.execute("SELECT data FROM settings WHERE id=2").fetchone()
            return bool(row and row[0]=="on")

    def remember_listening(self,value):
        with self.lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (2,?)",("on" if value else "off",))

    def record(self, task, action, state, elapsed=0, detail=""):
        # All arguments are internal codes, never utterances or file names.
        with self.lock, self.db:
            self.db.execute("INSERT INTO log(at,task,action,state,ms,detail) VALUES(?,?,?,?,?,?)",
                            (time.strftime("%Y-%m-%d %H:%M:%S"), task, action, state, int(elapsed*1000), detail))
            if state != "running":
                self.db.execute("UPDATE log SET state='started' WHERE task=? AND action=? AND state='running'", (task, action))
            self.db.execute("DELETE FROM log WHERE id <= (SELECT max(id)-600 FROM log)")

    def recent(self, count=50):
        with self.lock:
            return [dict(zip(("at","task","action","state","ms","detail"), r)) for r in
                    self.db.execute("SELECT at,task,action,state,ms,detail FROM log ORDER BY id DESC LIMIT ?", (count,))]


@dataclass(frozen=True)
class Step:
    action: str
    target: str = ""
    value: str = ""

    def describe(self):
        return self.action.replace("_"," ").capitalize() + "   " + "  →  ".join(x for x in (self.target,self.value) if x)


@dataclass
class Result:
    text: str
    verified: bool = True
    speak: str = ""
    evidence: str = "checked"


# capability, always review, parameter contract
TOOLS = {
    "launch": ("apps", False, "app"),
    "window": ("apps", True, "app | minimize/maximize/restore/close"),
    "browse": ("web", True, "public HTTPS URL | browser or empty"),
    "search": ("web", True, "query | browser or empty"),
    "folder": ("files", False, "folder path"),
    "open_file": ("files", True, "folder or document path"),
    "find": ("files", False, "filename fragment or .pdf | optional folder"),
    "latest": ("files", False, "extension e.g. pdf | optional folder"),
    "read": ("files", True, "document path"),
    "summarize": ("files", True, "document path"),
    "ask_file": ("files", True, "document path | question"),
    "create": ("changes", True, "new .txt/.md/.docx/.xlsx/.csv path | optional body or CSV rows"),
    "copy": ("changes", True, "existing file | new path or existing folder"),
    "move": ("changes", True, "existing file | new path or existing folder"),
    "rename": ("changes", True, "existing file | new base name"),
    "organize": ("changes", True, "Downloads"),
    "undo": ("changes", True, ""),
    "convert": ("changes", True, "document path | txt/md/docx/csv/xlsx"),
    "report": ("changes", True, "topic"),
    "note": ("controls", True, "literal text for a blank Notepad editor"),
    "windows": ("screen", True, ""),
    "inspect": ("screen", True, "app"),
    "press": ("controls", True, "Calculator or Notepad | exact supported button/menu name"),
    "screenshot": ("screen", True, ""),
    "ocr": ("screen", True, "optional image path"),
    "describe_screen": ("screen", True, "optional image path"),
    "volume": ("controls", True, "integer 0 to 100"),
    "brightness": ("controls", True, "integer 10 to 100"),
    "research": ("web", True, "topic"),
    "website": ("web", True, "public HTTPS URL"),
    "software": ("apps",True,"package ID"),
    "wa_app": ("web",True,"phone | text"),
    "wa_draft": ("web",True,"phone | text"),
    "wa_send": ("web",True,"phone | text"),
    "shortcut": ("controls",True,"browser | shortcut"),
    "point": ("controls",True,"app | button"),
    "store_app": ("apps",True,"packaged application"),
    "catalog": ("apps",True,"optional filter"),
    "desktop_app": ("apps",True,"installed name"),
    "scan_window": ("screen",True,"window title"),
    "my_app": ("apps",True,"alias"),
    "fill_field": ("controls",True,"number | text"),
    "use_button": ("controls",True,"number"),
    "goodbye": (None,False,""),
    "calendar_events": ("web",True,""),
    "gmail_list": ("web",True,"query"),
    "gmail_send": ("web",True,"address | text"),
    "drive_list": ("web",True,"name"),
    "drive_folder": ("web",True,"name"),
    "drive_doc": ("web",True,"name | text"),
    "accessible": ("screen",True,""),
    "greet": ("", False, ""), "help": ("", False, ""), "status": ("", False, ""), "clock": ("", False, ""),
}

def validate(steps, cfg):
    if not 1 <= len(steps) <= 8:
        raise Problem("A plan needs one to eight steps.")
    for step in steps:
        if not isinstance(step, Step):
            raise Problem("Invalid plan item.")
        a,t,v = step.action,step.target,step.value
        if any(type(x) != str or len(x)>4000 or re.search(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]", x)
               or SECRET.search(x) for x in (a,t,v)):
            raise Problem("Invalid arguments or possible private credentials. No new actions were started.")
        if a not in TOOLS:
            raise Problem("Unsupported tool. I cannot run arbitrary commands.")
        cap,_,args = TOOLS[a]
        if cap and not cfg[cap]:
            raise Problem("Enable the “"+cap+"” permission first.")
        if a in {"folder","create","copy","move","rename","organize","undo","convert","report","screenshot"} and not (cfg["files"] and cfg["changes"]):
            raise Problem("Both file access and file changes are required.")
        if a in {"ocr","describe_screen"} and t and not cfg["files"]:
            raise Problem("File access is off.")
        if a in {"browse","search","open_file"} and not cfg["apps"]:
            raise Problem("Application access is off.")
        if a in {"fill_field","use_button"} and not (cfg["screen"] and cfg["apps"] and cfg["web"] and cfg["mode"]=="auto"):
            raise Problem("Enable screen, apps, web and Automatic mode for cross-app input.")
        if a=="software" and (not cfg["web"] or cfg["mode"]=="offline"):
            raise Problem("Installation requires Web permission and Automatic mode.")
        if a in {"point","shortcut","wa_draft","wa_app"} and not cfg["apps"]:
            raise Problem("Application access is off.")
        if a in {"press","point"} and not cfg["screen"]:
            raise Problem("Screen inspection is off.")
        if a in {"press","note"} and not cfg["apps"]:
            raise Problem("Application access is off.")
        if cap == "web" and cfg["mode"]=="offline":
            raise Problem("Offline mode blocks web actions.")
        if (args and not t.strip() and not args.startswith("optional")) or (not args and t) or ("|" not in args and v):
            raise Problem("Check arguments for "+a+". Expected "+args)
        if a in {"window","press","ask_file","move","copy","rename","convert"} and not v.strip():
            raise Problem("A second argument is required for "+a)
        if a in {"launch","inspect","press","window"}:
            app_name(t)
        if a in ("search","browse") and v and app_name(v) not in BROWSERS:
            raise Problem("Choose a supported browser.")
        if a=="window" and v not in {"close","minimize","maximize","restore"}:
            raise Problem("Unsupported window operation.")
        if a in {"volume","brightness"} and (not re.fullmatch("[0-9]{1,3}",t) or not (10 if a=="brightness" else 0)<=int(t)<=100):
            raise Problem("Use 0–100 for volume or 10–100 for brightness.")
        if a=="organize" and t.lower()!="downloads":
            raise Problem("Organization is limited to Downloads.")
    return steps
