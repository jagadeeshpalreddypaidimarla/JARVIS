"""Reviewed local address book and optional Google desktop access."""
import base64
from email.message import EmailMessage
import json
import re
from .core import BASE,Step,Result,Problem,check

CAL="https://www.googleapis.com/calendar/v3/calendars/primary"
GOOGLE={"calendar_events","gmail_list","gmail_send","drive_list","drive_folder","drive_doc"}
SCOPES={"calendar":["calendar.readonly"],"mail":["gmail.readonly","gmail.send"],"drive":["drive.metadata.readonly","drive.file"]}
MAIL="https://gmail.googleapis.com/gmail/v1/users/me/"
DRIVE="https://www.googleapis.com/drive/v3/"
CONTACTS=BASE/"contacts.json"
EMAIL=r"[A-Za-z0-9_+.-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
PHONE=r"[1-9][0-9]{7,14}"

def contacts():
    if not CONTACTS.exists():
        return {}
    try:
        data=json.loads(CONTACTS.read_text(encoding="utf-8"))
        if not isinstance(data,dict): raise ValueError
        return data
    except Exception:
        raise Problem("Check contacts.json in the JarvisDesk data folder.") from None

def address(name,field):
    name=name.strip().strip('"').casefold()
    if name.endswith(" number") and field=="phone":
        name=name[:-7]
    if field=="email" and re.fullmatch(EMAIL,name):
        return name
    row=contacts().get(name)
    val=row.get(field) if isinstance(row,dict) else None
    if not isinstance(val,str) or not re.fullmatch(EMAIL if field=="email" else PHONE,val):
        raise Problem("No exact saved "+field+" for that contact. Run Contacts.cmd and save the name first.")
    return val

def parse(s):
    low=s.lower().rstrip(".!?")
    if low in {"read google calendar","check google calendar","show my google calendar"}: return Step("calendar_events")
    if low in {"check my email","read my emails","check gmail","show my inbox","check my mail","show unread emails"}:
        return Step("gmail_list","in:inbox is:unread")
    if low in {"list drive files","list google drive files","show my drive files"}:
        return Step("drive_list","*")
    m=re.fullmatch(r"(?i)search (gmail|(?:google )?drive) for (.+)",s)
    if m:
        return Step("gmail_list" if m[1].lower()=="gmail" else "drive_list",m[2])
    m=re.fullmatch(r"(?i)create (?:a )?(?:google )?drive folder (?:named )?(.+)",s)
    if m: return Step("drive_folder",m[1])
    m=re.fullmatch(r"(?is)create (?:a )?google doc(?:ument)? (?:named )?(.+?) with (.+)",s)
    if m: return Step("drive_doc",m[1],m[2])
    m=re.fullmatch(r"(?is)(?:send (?:an )?)?(?:email|e-mail|mail) (?:to )?(.+?)(?: saying |:\s*)(.+)",s)
    if m:
        return Step("gmail_send",address(m[1],"email"),m[2])
    m=re.fullmatch(r'(?is)(?:open )?whats\s*app and (?:send |message )["“]?(.+?)["”]? to (.+)',s)
    if m:
        return Step("wa_draft",address(m[2].rstrip(".!?"),"phone"),m[1])
    m=re.fullmatch(r"(?is)(?:(draft|send) )?whats\s*app(?: message)? (?:to )?([a-z][a-z0-9 -]{0,45}?)(?: saying |:\s*)(.+)",s)
    if m:
        return Step("wa_send" if (m[1] or "").lower()=="send" else "wa_draft",address(m[2],"phone"),m[3])
    if re.match(r"(?i)^(?:send (?:an )?)?(?:email|mail|e-mail) ",s):
        raise Problem("Use Email NAME saying MESSAGE. Save the exact name in Contacts.cmd first.")
    if re.match(r"(?i)^(?:open )?whats\s*app ",s) and s.lower() not in ("open whatsapp web","open whats app web"):
        raise Problem("Try WhatsApp NAME saying MESSAGE after saving the contact in Contacts.cmd.")
    return None

def vault(service):
    return BASE/(service+".oauth")

def protect(service,record):
    import win32crypt
    data=win32crypt.CryptProtectData(json.dumps(record).encode(),"JARVIS",None,None,None,1)
    temp=vault(service).with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(vault(service))

def load(service):
    try:
        import win32crypt
        return json.loads(win32crypt.CryptUnprotectData(vault(service).read_bytes(),None,None,None,1)[1])
    except Exception:
        raise Problem("Run Connect-Google.cmd and connect "+service+" first.") from None

def service_for(step):
    if step.action=="calendar_events": return "calendar"
    return "mail" if step.action.startswith("gmail") else "drive"

def review(step):
    service=service_for(step)
    who=load(service)["account"]
    return "Google account: "+who+"\n"+{
        "calendar_events":"Show the next seven days of primary calendar entries locally and flag timed overlaps.",
        "gmail_send":"Send this email now with subject 'Message'. Approval submits it immediately.",
        "gmail_list":"Show up to five matching messages with sender, subject and snippet locally.",
        "drive_list":"Search accessible Drive file names and show up to ten matches locally.",
        "drive_doc":"Create a new Google Doc with the shown text in My Drive.",
        "drive_folder":"Create a new folder in My Drive. Duplicate names are possible."
    }[step.action],who

def call(session,method,url,**kwargs):
    r=session.request(method,url,timeout=18,allow_redirects=False,**kwargs)
    if r.status_code not in (200,201):
        raise Problem("Google HTTP "+str(r.status_code)+". Check permissions and account. Check for changes before retrying.")
    return r.json()

def run(step,stop,who):
    import requests
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    service=service_for(step)
    record=load(service)
    if record["account"]!=who: raise Problem("Connected account changed. Review again.")
    creds=Credentials.from_authorized_user_info(record["credentials"])
    check(stop)
    if not creds.valid:
        creds.refresh(Request())
    with requests.Session() as session:
        session.headers["Authorization"]="Bearer "+creds.token
        session.trust_env=False
        return operate(session,step,stop,who)

def operate(session,step,stop,who):
    def get(url,**params):
        check(stop)
        return call(session,"GET",url,params=params)
    a,t,v=step.action,step.target,step.value
    if a=="calendar_events":
        from datetime import datetime,timedelta,timezone
        if get(CAL)["id"]!=who: raise Problem("Calendar changed. Reconnect Google.")
        start=datetime.now(timezone.utc)
        data=get(CAL+"/events",timeMin=start.isoformat(),timeMax=(start+timedelta(days=7)).isoformat(),singleEvents="true",orderBy="startTime",maxResults=50)
        lines=[]; latest=None
        for event in data.get("items",[]):
            if event.get("status")=="cancelled": continue
            name=str(event.get("summary","Private event"))[:100]
            if "dateTime" not in event["start"]:
                lines.append(event["start"]["date"]+" · all-day · "+name)
                continue
            s,b=[datetime.fromisoformat(event[k]["dateTime"]).astimezone() for k in ("start","end")]
            busy=event.get("transparency")!="transparent"
            flag=" · overlap" if busy and latest and s<latest else ""
            if busy: latest=max(latest or b,b)
            lines.append(s.strftime("%a %d %b %H:%M")+"–"+b.strftime("%H:%M")+" · "+name+flag)
        if data.get("nextPageToken"): lines.append("Partial list. Check Google Calendar for additional events.")
        return Result("\n".join(lines) or "No events returned for the next week.",evidence="calendar-list")
    actual=get(MAIL+"profile")["emailAddress"] if a.startswith("gmail") else get(DRIVE+"about",fields="user(emailAddress)")["user"]["emailAddress"]
    if actual!=who: raise Problem("Account changed. Reconnect Google.")
    check(stop)
    if a=="gmail_send":
        if not re.fullmatch(EMAIL,t) or not v.strip(): raise Problem("Check recipient or text.")
        msg=EmailMessage()
        msg["To"]=t
        msg["Subject"]="Message"
        msg.set_content(v)
        raw=base64.urlsafe_b64encode(msg.as_bytes()).decode()
        check(stop)
        data=call(session,"POST",MAIL+"messages/send",json={"raw":raw})
        if data.get("id"): return Result("Gmail accepted the email. Delivery is unconfirmed.",evidence="gmail-id")
    elif a=="gmail_list":
        rows=[]
        for item in get(MAIL+"messages",q=t,maxResults=5).get("messages",[])[:5]:
            data=get(MAIL+"messages/"+item["id"],format="metadata",metadataHeaders=["From","Subject"],fields="snippet,payload(headers)")
            headers={x["name"].lower():x["value"] for x in data["payload"]["headers"]}
            rows.append(headers.get("from","")[:120]+"\n"+headers.get("subject","")[:180]+"\n"+data.get("snippet","")[:260])
        return Result("\n\n".join(rows) or "No matching mail.",evidence="gmail-search")
    elif a=="drive_list":
        name=t.replace("\\","\\\\").replace("'","\\'")
        q="trashed = false"+("" if t=="*" else " and name contains '"+name+"'")
        data=get(DRIVE+"files",q=q,pageSize=10,fields="files(name,webViewLink),incompleteSearch",orderBy="modifiedTime desc",includeItemsFromAllDrives=True,supportsAllDrives=True,corpora="allDrives")
        rows=[x["name"][:200]+"\n"+x.get("webViewLink","") for x in data.get("files",[])]
        if data.get("incompleteSearch"): rows.append("Google reported partial search results.")
        return Result("\n\n".join(rows) or "No matches returned.",evidence="drive-list")
    elif a in ("drive_doc","drive_folder"):
        mime="application/vnd.google-apps."+("document" if a=="drive_doc" else "folder")
        info={"name":t,"mimeType":mime}
        if a=="drive_doc":
            from uuid import uuid4
            b=uuid4().hex
            payload=("--"+b+"\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"+json.dumps(info)+"\r\n--"+b+
                     "\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n"+v+"\r\n--"+b+"--\r\n").encode()
            data=call(session,"POST","https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",data=payload,headers={"Content-Type":"multipart/related; boundary="+b})
        else:
            data=call(session,"POST",DRIVE+"files",json=info)
        result=get(DRIVE+"files/"+data["id"],fields="name,mimeType,webViewLink")
        if result["name"]==t and result["mimeType"]==mime:
            return Result("Drive confirmed the new name and type. Check contents in Drive.\n"+result.get("webViewLink",""),evidence="drive-metadata")
    return Result("Google result unclear. Check your account before retrying.",False)
