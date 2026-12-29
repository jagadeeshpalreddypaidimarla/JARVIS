"""Local Ollama inventory. Only fetch names from loopback, never follow redirects."""
import http.client
import json
import re


def valid_name(name):
    return (isinstance(name,str) and "cloud" not in name.casefold()
            and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,79}",name)))


def canonical(name):
    return name.casefold() if ":" in name else name.casefold()+":latest"


def installed(name,names):
    return any(canonical(n)==canonical(name) for n in names)


def inventory():
    client=http.client.HTTPConnection("127.0.0.1",11434,timeout=2.5)
    try:
        client.request("GET","/api/tags")
        reply=client.getresponse()
        if reply.status!=200:
            return None
        data=json.loads(reply.read(500001))
        if not isinstance(data,dict) or not isinstance(data.get("models"),list):
            return None
        return sorted({m["name"] for m in data["models"]
                       if isinstance(m,dict) and valid_name(m.get("name")) and not m.get("remote_host")})
    except (OSError,ValueError,http.client.HTTPException):
        return None
    finally:
        client.close()


def status(cfg):
    if not cfg["local"]:
        return {"state":"disabled","models":[]}
    names=inventory()
    state="offline" if names is None else "ready" if installed(cfg["local_model"],names) else "missing"
    return {"state":state,"models":names or []}
