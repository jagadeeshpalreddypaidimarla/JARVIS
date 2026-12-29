import json,re,sys
from pathlib import Path
from jarvis import accounts as a

def main():
    a.BASE.mkdir(parents=True,exist_ok=True)
    if "--contacts" in sys.argv:
        print("Local contacts are stored as plain text under your Windows profile. Use only on your own computer.")
        name=input("Short unique English name, e.g. Varma: ").strip().lower()
        if not re.fullmatch("[a-z][a-z0-9 -]{0,45}",name): return print("Invalid name.")
        contacts=a.contacts()
        if name in contacts: return print("Name already saved. Choose a new unique alias.")
        phone=input("Country code and phone digits, or Enter to skip: ").strip().lstrip("+")
        email=input("Email address, or Enter to skip: ").strip()
        if (not phone and not email) or (phone and not re.fullmatch(a.PHONE,phone)) or (email and not re.fullmatch(a.EMAIL,email)):
            return print("Invalid address or phone. No changes.")
        if input("Save "+name+" "+phone+" "+email+"? Y/N ").lower()=="y":
            contacts[name]=dict(phone=phone,email=email)
            a.CONTACTS.write_text(json.dumps(contacts,indent=2),encoding="utf-8")
            print("Saved.")
        return
    service=input("Choose mail, drive or calendar: ").strip().lower()
    if service not in a.SCOPES: return
    if a.vault(service).exists():
        if input("Remove saved authorization locally? Y/N ").lower()!="y": return
        a.vault(service).unlink()
        return print("Removed locally. Revoke access in your Google Account too. Run again to reconnect.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    import requests
    path=Path("client_secret.json")
    if not path.exists(): return print("Missing client_secret.json. Read GOOGLE-SETUP.txt.")
    client=json.loads(path.read_text())["installed"]
    if client["auth_uri"] not in ("https://accounts.google.com/o/oauth2/auth","https://accounts.google.com/o/oauth2/v2/auth") or client["token_uri"]!="https://oauth2.googleapis.com/token":
        return print("Use an official Google Desktop OAuth client.")
    scopes=["https://www.googleapis.com/auth/"+s for s in a.SCOPES[service]]
    flow=InstalledAppFlow.from_client_config({"installed":client},scopes,autogenerate_code_verifier=True)
    creds=flow.run_local_server(host="127.0.0.1",port=0,timeout_seconds=180,prompt="consent",authorization_prompt_message="Use your browser to review the requested permissions.")
    if not creds.refresh_token: return print("Missing refresh grant. Reconnect.")
    with requests.Session() as session:
        session.headers["Authorization"]="Bearer "+creds.token
        who=a.call(session,"GET",a.CAL)["id"] if service=="calendar" else a.call(session,"GET",a.MAIL+"profile")["emailAddress"] if service=="mail" else a.call(session,"GET",a.DRIVE+"about?fields=user(emailAddress)")["user"]["emailAddress"]
    if input("Save access for "+who+"? Y/N ").lower()=="y":
        a.protect(service,dict(account=who,credentials=json.loads(creds.to_json())))
        print("Saved for this Windows user.")
if __name__=="__main__":
    try: main()
    except Exception as e: print("Setup failed:",type(e).__name__,"Check GOOGLE-SETUP.txt. Never share credentials.")
