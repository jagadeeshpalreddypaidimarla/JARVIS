from getpass import getpass
import re
from jarvis import bridge,accounts
from jarvis.core import Problem,SECRET
def main():
    accounts.BASE.mkdir(parents=True,exist_ok=True)
    configs=bridge.profiles()
    print('Saved workflows:',', '.join(sorted(configs)) or 'none')
    name=input('Short workflow name (example format): ').strip().lower()
    if not re.fullmatch('[a-z][a-z0-9_-]{0,31}',name):raise Problem('Use one word, starting with a letter.')
    if name in configs:
        if input('Remove this connection? Y/N ').lower()!='y':return
        del configs[name]
    else:
        url=input('Production webhook URL: ').strip()
        bridge.endpoint(url)
        desc=input('Describe exactly what it does and which account it affects: ').strip()
        if not desc or len(desc)>240 or SECRET.search(desc):raise Problem('Use a short, non-secret description.')
        key=getpass('Paste your X-Jarvis-Key value (hidden), then Enter: ')
        if not re.fullmatch('[!-~]{24,200}',key):raise Problem('Use 24 to 200 printable characters without spaces.')
        print('Only register workflows you have reviewed. Never connect payments or unrestricted command execution.')
        if input('Save '+name+' for '+bridge.endpoint(url).netloc+'? Y/N ').lower()!='y':return
        configs[name]=dict(url=url,key=key,description=desc)
    accounts.protect('n8n',configs)
    if bridge.profiles()!=configs:raise Problem('Save check failed.')
    print('Saved. Try List n8n workflows.')
if __name__=='__main__':
    try:main()
    except Problem as e: print(e)
    except Exception as e: print('Setup stopped.',type(e).__name__)
