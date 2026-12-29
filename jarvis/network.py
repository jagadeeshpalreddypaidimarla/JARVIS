"""Small bounded clients. No proxy inheritance, no redirects and no remote instructions."""
import base64
import html
import http.client
import ipaddress
import json
import os
import queue
import re
import socket
import ssl
import threading
import time
import urllib.parse as url
from html.parser import HTMLParser

from .core import Problem, check, redact
from .documents import summary


def connected():
    if os.name=="nt":
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            try:
                manager=win32com.client.Dispatch("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}")
                return bool(manager.IsConnectedToInternet)
            finally:
                pythoncom.CoUninitialize()
        except Exception:
            import ctypes
            flags=ctypes.c_ulong()
            return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(flags),0))
    return False


def public_url(raw):
    if len(raw)>1800 or not raw.isascii() or re.search(r'[\s\\<>"\x00-\x1f\x7f]',raw):
        raise Problem("Use an ASCII public HTTPS address without spaces.")
    try:
        u=url.urlsplit(raw)
        if (u.scheme!="https" or u.username is not None or u.password is not None or u.port not in (None,443)
                or not u.hostname or not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]{0,62}\.)+[a-z]{2,63}",u.hostname)
                or u.hostname.endswith((".local",".internal",".localhost",".home",".lan",".invalid",".test"))
                or u.fragment or re.search(r"(?i)(token|password|auth|key|signature|session|secret|code)=",url.unquote(u.query))):
            raise ValueError
        return u
    except ValueError:
        raise Problem("Use a public HTTPS page without credentials, signed links, fragments or custom ports.") from None


def address(host):
    addrs=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    for item in addrs:
        ip=ipaddress.ip_address(item[4][0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or getattr(ip,"ipv4_mapped",None):
            raise Problem("Private and special network addresses are blocked.")
    if not addrs:
        raise Problem("No address found.")
    return next((x[4][0] for x in addrs if x[0]==socket.AF_INET),addrs[0][4][0])


def request(raw,stop,*,body=None,key=None,local=False,html_page=False,pdf=False):
    if local:
        if raw!="/api/chat" or key:
            raise Problem("Invalid local endpoint.")
        conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=95)
        path=raw
    else:
        u=public_url(raw)
        if key and u.hostname!="api.openai.com":
            raise Problem("Provider mismatch.")
        ip=address(u.hostname)
        conn=http.client.HTTPSConnection(u.hostname,443,timeout=45 if key else 12,context=ssl.create_default_context())
        # Pin the vetted address while keeping certificate and SNI checks on the hostname.
        conn._create_connection=lambda addr,timeout,source_address=None: socket.create_connection((ip,443),timeout,source_address)
        path=url.urlunsplit(("","",u.path or "/",u.query,""))
    headers={"User-Agent":"JarvisDesktop/1.0 (personal study assistant)", "Accept-Encoding":"identity"}
    if body is not None:
        headers["Content-Type"]="application/json"
    if key:
        headers["Authorization"]="Bearer "+key
    try:
        check(stop)
        conn.request("POST" if body is not None else "GET",path,
                     json.dumps(body).encode() if body is not None else None,headers)
        response=conn.getresponse()
        if 300<=response.status<400:
            raise Problem("Redirect blocked. Use the final HTTPS address.")
        if local and response.status==404:
            from .models import inventory, installed
            name=body["model"]
            models=inventory()
            if models is not None and not installed(name,models):
                raise Problem("Ollama is running, but "+name+" is missing. Select an installed model in Settings or run Setup-Local-AI.cmd. Built-in commands still work.")
            raise Problem("Ollama could not load "+name+" (404). Check its model name in Settings and restart Ollama.")
        if key and response.status==404:
            raise Problem("OpenAI could not find the selected model. Check the model name and API project access in Settings.")
        if response.status!=200:
            raise Problem(f"Service returned HTTP {response.status}. Check the model, access and network.")
        mime=response.headers.get_content_type()
        if html_page and mime not in ("text/html","text/plain"):
            raise Problem("That URL is not a text or HTML page.")
        data=response.read(1800001)
        if len(data)>1800000:
            raise Problem("Response exceeds the size limit.")
        check(stop)
        if pdf:
            if mime!="application/pdf" or not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
                raise Problem("Expected a PDF response with a valid header and ending.")
            return data
        if html_page:
            return data.decode(response.headers.get_content_charset() or "utf-8","replace")
        return json.loads(data)
    finally:
        conn.close()


def bounded(fn,stop,seconds):
    """Only for read-only/model work. A late result is discarded, never executed."""
    q=queue.Queue(1)
    def work():
        try:
            q.put((True,fn()))
        except Exception as exc:
            q.put((False,exc))
    threading.Thread(target=work,daemon=True).start()
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        check(stop)
        try:
            ok,res=q.get(timeout=.12)
        except queue.Empty:
            continue
        check(stop)
        if ok:
            return res
        if isinstance(res,Problem):
            raise res
        if isinstance(res,(OSError,http.client.HTTPException)):
            raise Problem("Connection failed. Check the network or start Ollama and install the selected model.") from None
        raise Problem("Invalid service response. No further steps were run.") from None
    raise Problem("Service timeout. Late results will be ignored.")


def get_public(raw,stop,page=False):
    for attempt in range(2):
        try:
            return request(raw,stop,html_page=page)
        except (TimeoutError,ConnectionError,http.client.RemoteDisconnected):
            if attempt:
                raise
            stop.wait(.45)
            check(stop)


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip=0
        self.lines=[]
        self.hidden={"script","style","noscript","svg","nav","form","footer","header","template"}
    def handle_starttag(self,tag,attrs):
        if tag in self.hidden:
            self.skip+=1
    def handle_endtag(self,tag):
        if tag in self.hidden:
            self.skip=max(0,self.skip-1)
    def handle_data(self,data):
        if not self.skip and data.strip():
            self.lines.append(" ".join(data.split()))


def website(raw,stop):
    parser=Article()
    parser.feed(get_public(raw,stop,True))
    data=" ".join(parser.lines)
    return "Extractive summary of the first 32,000 characters\n"+summary(data[:32000])+"\n\nSource • "+raw


def research(topic,stop):
    query=url.urlencode(dict(action="query",format="json",generator="search",gsrsearch=topic,gsrlimit="3",
                             prop="extracts",exintro="1",explaintext="1",exlimit="3",exchars="2200",formatversion="2"))
    data=get_public("https://en.wikipedia.org/w/api.php?"+query,stop)
    pages=data.get("query",{}).get("pages",[])
    chunks=[]
    for p in sorted(pages,key=lambda p:p.get("index",99)):
        if p.get("extract","").strip():
            chunks.append(p["title"]+"\n"+summary(p["extract"],2)+"\nhttps://en.wikipedia.org/?curid="+str(int(p["pageid"])))
    if not chunks:
        raise Problem("No Wikipedia introductions returned. Try a narrower topic.")
    return "English Wikipedia • selected sentences from up to three introductions (CC BY-SA)\n\n"+"\n\n".join(chunks)


def warmup(cfg,stop):
    if not cfg.get("local") or not cfg.get("preload"): return False
    body={"model":cfg["local_model"],"messages":[],"stream":False,
          "keep_alive":"30m","options":{"num_ctx":8192}}
    result=request("/api/chat",stop,body=body,local=True)
    check(stop)
    return result.get("done") is True and result.get("done_reason")!="unload"


def model(cfg,system,user,stop,*,cloud=False,structured=False,image=None):
    if cloud and (image or not cfg["cloud"] or cfg["mode"]=="offline"):
        raise Problem("Cloud access blocked.")
    if not cloud and not cfg["local"]:
        raise Problem("Local AI is off. Enable it in Settings.")
    messages=[{"role":"system","content":system},{"role":"user","content":user}]
    if cloud:
        key=os.environ.get("OPENAI_API_KEY","").strip()
        if not key:
            raise Problem("OpenAI key not configured.")
        body={"model":cfg["cloud_model"],"messages":messages,"max_completion_tokens":2400,"store":False}
        if structured:
            body["response_format"]={"type":"json_object"}
        data=request("https://api.openai.com/v1/chat/completions",stop,body=body,key=key)
        answer=data["choices"][0]["message"]["content"]
    else:
        body={"model":cfg["vision_model" if image else "local_model"],"messages":messages,"stream":False,
              "options":{"temperature":0.15,"num_ctx":8192,"num_predict":1250}}
        if cfg.get("preload") and not image:
            body["keep_alive"]="30m" if cfg["local_model"]==cfg.get("primary_model",cfg["local_model"]) else "5m"
        if structured:
            body["format"]="json"
        if image:
            messages[-1]["images"]=[base64.b64encode(image).decode("ascii")]
        try:
            data=request("/api/chat",stop,body=body,local=True)
        except ConnectionRefusedError:
            raise Problem("Open Ollama on this PC for free-form AI. For built-in commands, try Open Calculator or Help.") from None
        answer=data["message"]["content"]
    check(stop)
    if type(answer)!=str or not answer.strip():
        raise Problem("No usable answer received.")
    return redact(answer.strip())[:10000]
