"""Parse one recipient locally. No AI contact matching and no automatic retries."""
import re
from . import accounts
from .core import Problem,Step

def number(value):
    if re.fullmatch(r"[+0-9 ()-]+",value):
        digits=re.sub(r"[ ()-]","",value).removeprefix("+")
        if not re.fullmatch(accounts.PHONE,digits):
            raise Problem("Use a full international phone number including the country code.")
        return digits
    return accounts.address(value,"phone")

def make(channel,dest,body):
    dest=dest.strip()
    body=body.strip()
    if len(body)>1 and (body[0],body[-1]) in [('"','"'),('“','”'),("'","'")]:
        body=body[1:-1].strip()
    if not body or len(body)>(3000 if channel=="gmail_send" else 900):
        raise Problem("Use one non-empty message under the length limit.")
    return Step(channel,accounts.address(dest,"email") if channel=="gmail_send" else number(dest),body)

def parse(s):
    def match(pattern):
        return re.fullmatch(pattern,s,re.I|re.S)
    suffix=r"(?:through|on|via|using|in) (?:that |the )?(whats\s*app|g-?mail|e-?mail|mail)(?: app)?[.!?]*"
    def channel(x):
        return "wa_send" if x.lower().startswith("whats") else "gmail_send"
    m=match(r"([+0-9 ()-]+?)\s+send\s+(.+?)(?: message)? "+suffix)
    if m:
        return make(channel(m[3]),m[1],m[2])
    m=match(r"send (.+?)(?: message)? (?:to|in) (.+?)(?: contact)? "+suffix)
    if m and not re.match(r"(?i)^(?:whats\s*app|(?:an )?e-?mail|mail)\b",m[1]):
        if re.search(r"(?i)\s(?:to|in)\s",m[2]):
            raise Problem("Ambiguous recipient. Use WhatsApp NAME saying TEXT or Email NAME saying TEXT.")
        return make(channel(m[3]),m[2],m[1])
    m=match(r"(?:send (?:an? )?)?(?:email|e-mail|mail|gmail) (?:to )?(.+?)(?:[, ]+saying[ ,]+|:\s*)(.+)")
    if m: return make("gmail_send",m[1],m[2])
    m=match(r"(?:(draft|send)(?: a)? )?whats\s*app(?: message)? (?:to )?(.+?)(?:[, ]+saying[ ,]+|:\s*)(.+)")
    if m: return make("wa_send" if (m[1] or "").lower()=="send" else "wa_draft",m[2],m[3])
    m=match(r"send (?:a )?message to (.+?) (?:on|through|via) whats\s*app(?: saying |:\s*)(.+)")
    if m: return make("wa_send",m[1],m[2])
    m=match(r"send (?:an? )?(email|mail|whats\s*app)(?: message)? (.+?) to (.+)")
    if m and m[2].lower()!="to": return make(channel(m[1]),m[3].rstrip(".!?"),m[2])
    if re.match(r"(?i)^(?:send\b|[+0-9 ()-]+ +send\b)",s) and re.search(r"(?i)\b(?:whats\s*app|g-?mail|e-?mail|mail|message)\b|@",s):
        raise Problem("Use Send WhatsApp to NAME saying TEXT or Email NAME saying TEXT. Save names in Contacts.cmd first.")
    return None

WORDS="apple blue bright cloud coral eagle forest gold green lemon moon ocean orange paper purple river silver sky star stone sun tiger tree white yellow".split()
def challenge():
    import secrets
    return "confirm "+" ".join(secrets.SystemRandom().sample(WORDS,3))

def exact(text,phrase):
    return bool(phrase) and re.sub(r"[\s,.!?]+"," ",text.lower()).strip()==phrase
