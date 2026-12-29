"""Outbound requests only. No inbound commands or model-triggered hooks."""
import http.client,json,re,uuid
from urllib.parse import urlsplit
from .core import TOOLS,Step,Problem,Result,check,SECRET
from . import accounts,windows
KINDS={'hooks','hook','editors','select_text','copy_text','copy_selected','paste_text','type_text','append_text','focus_text'}
for name in KINDS:
    TOOLS[name]=('' if name=='hooks' else 'web' if name=='hook' else 'screen' if name=='editors' else 'controls',True,'optional target | value')
HEADER='X-Jarvis-Key'
def parse(s):
    s=re.sub(r'(?i)\bn[ -]?eight[ -]?n\b','n8n',s,count=1) if re.match(r'(?i)^(?:run|start|list|show) n[ -]?eight[ -]?n\b',s) else s
    if re.fullmatch(r'(?i)(list|show) n8n(?: workflows)?',s): return Step('hooks')
    m=re.fullmatch(r'(?is)(?:run|start) n8n (?:workflow )?([a-z][a-z0-9_-]{0,31})(?: (?:with|saying) (.+))?',s)
    if m:return Step('hook',m[1].lower(),m[2] or '')
    if re.match(r'(?i)(run|start) n8n\b',s): raise Problem('Use Run n8n NAME with TEXT. Choose a one-word name.')
    m=re.fullmatch(r'(?i)(?:scan|list|show) (?:text )?(?:boxes|editors|fields) (?:in|on) (.{2,90})',s)
    if m:return Step('editors',m[1])
    pattern=r'(?i)(select all(?: text)? in|select|copy selection from|copy selected text from|copy(?: all)?(?: text)?(?: from)?|paste(?: text)? (?:into|in|to)|click|focus|type (?:in|into)|append to) (?:text )?box ([1-9][0-9]?|one|two|three|four|five|six|seven|eight|nine|ten)(?:[ :]+(.+))?'
    m=re.fullmatch(pattern,s)
    if m:
        op=m[1].lower()
        kind='copy_selected' if op.startswith('copy select') else dict(select='select_text',copy='copy_text',paste='paste_text',click='focus_text',focus='focus_text',type='type_text',append='append_text')[op.split()[0]]
        n=dict(zip('one two three four five six seven eight nine ten'.split(),map(str,range(1,11)))).get(m[2].lower(),m[2])
        if bool(m[3])!=(kind in ('type_text','append_text')):raise Problem('Try Type in box 1 Hello or Copy box 1.')
        return Step(kind,n,m[3] or '')
    if re.match(r'(?i)^(?:type|append|copy|paste|click|select|focus) (?:\w+ ){0,4}box\b',s):raise Problem('Use Scan text boxes in Notepad, then a numbered box.')
def endpoint(raw):
    try:
        u=urlsplit(raw)
        local=u.hostname in ('localhost','127.0.0.1')
        if (not raw.isascii() or re.search(r'[\s\\?#@]',raw) or not u.hostname or
            (u.scheme!='https' and not (local and u.scheme=='http')) or
            not re.fullmatch('[A-Za-z0-9.-]+',u.hostname) or
            not re.fullmatch(r'/webhook/[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*',u.path) or
            len(raw)>500 or u.port==0):raise ValueError
        return u
    except ValueError:raise Problem('Use a production HTTPS /webhook/ URL, or local http://localhost:5678/webhook/NAME.') from None

def profiles():
    if not accounts.vault('n8n').exists():return {}
    try:return accounts.load('n8n')
    except Problem:raise Problem('Could not unlock n8n profiles. Use the original Windows account.') from None

def invoke(profile,text,stop):
    u=endpoint(profile['url'])
    ident=uuid.uuid4().hex
    payload=json.dumps(dict(requestId=ident,text=text),ensure_ascii=False).encode()
    client=(http.client.HTTPSConnection if u.scheme=='https' else http.client.HTTPConnection)(u.hostname,u.port,timeout=12)
    try:
        check(stop)
        client.request('POST',u.path,payload,{'Content-Type':'application/json',HEADER:profile['key'],'Idempotency-Key':ident})
        res=client.getresponse()
        if not 200<=res.status<300:
            return Result(f'n8n HTTP {res.status}. Check publish status, header credential and Executions before retrying. ID {ident}',False)
        raw=res.read(8193)
        check(stop)
        if len(raw)<=8192:
            try: obj=json.loads(raw)
            except (ValueError,RecursionError):obj=None
            if isinstance(obj,dict) and obj.get('requestId')==ident and obj.get('ok') is True:
                msg=obj.get('result')
                if not isinstance(msg,str) or SECRET.search(msg) or profile['key'] in msg:msg='Response omitted.'
                return Result('n8n acknowledged this request. Verify external effects in the destination.\n'+msg[:1600]+'\nID '+ident,evidence='webhook-ack')
        return Result('HTTP accepted. No matching workflow acknowledgment. Check n8n Executions. ID '+ident,False)
    except (OSError,http.client.HTTPException):
        return Result('No confirmed response. Check n8n Executions before retrying. ID '+ident,False)
    finally:client.close()

def _dispatch(pipe,args):
    import threading
    try:
        pipe.send((True,invoke(*args,threading.Event())))
    except Exception:
        pipe.send((False,'Unknown n8n outcome. Check Executions before retrying.'))
    finally:pipe.close()

def execute(e,step):
    a,t,v=step.action,step.target,step.value
    if a in ('hooks','hook'):
        available=profiles()
        if a=='hooks':return Result('Configured workflows • '+', '.join(sorted(available)) if available else 'Run Connect-n8n.cmd to register a workflow.')
        if t not in available:raise Problem('Unknown workflow. Run Connect-n8n.cmd first.')
        if not e.cfg['web'] or e.cfg['mode']!='auto':raise Problem('Enable Automatic and web access.')
        p=available[t]
        url=endpoint(p['url'])
        e.review('Run this n8n workflow once?',f"{t} on {url.netloc}\n{p['description']}\nInput follows\n{v or '(empty)'}\n—— End ——\nThis can change external accounts. Check the published workflow. Stop cannot retract a dispatched request.",a)
        check(e.stop)
        if profiles().get(t)!=p:raise Problem('Profile changed. Review again.')
        import os
        if os.name=='nt':return windows.isolated(_dispatch,(p,v),e.stop,20)
        return invoke(p,v,e.stop)
    if not (e.cfg['screen'] and e.cfg['apps']):raise Problem('Enable app access and screen inspection.')
    if a=='editors':
        e.boxes=None
        e.review('Inspect accessible text boxes?',t+'\nOnly use non-sensitive windows. Labels appear in chat.',a)
        scan=windows.run(a,e.stop,t)
        e.boxes=scan
        return Result(scan['identity'][3]+'\n'+'\n'.join(f'Box {i} • {item[0]}' for i,item in enumerate(scan['items'],1))+'\nUse a box number within 3 minutes.')
    if not e.cfg['controls']:raise Problem('Enable typing and device controls.')
    snap=getattr(e,'boxes',None)
    if not snap or int(t)>len(snap['items']):raise Problem('First say Scan text boxes in Notepad or name another visible window.')
    if snap['identity'][1].lower()!='notepad.exe' and (not e.cfg['web'] or e.cfg['mode']!='auto'):
        raise Problem('Cross-app access needs Automatic and web permission.')
    details=snap['identity'][3]+'\nBox '+t+' • '+snap['items'][int(t)-1][0]
    e.review('Check the target',step.describe()+'\n'+details+'\nUse public text only. Clipboard history or the app may sync text. Copy replaces the clipboard. A paste reads plain text and asks again before insertion.',a)
    if a=='paste_text':
        v=windows.run('read_clip',e.stop)
        e.review('Paste this plain text?',details+'\n—— Text ——\n'+v+'\n—— End ——',a)
    check(e.stop)
    return windows.run(a,e.stop,t,v,snap)
