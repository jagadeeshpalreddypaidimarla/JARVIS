"""Optional Chromium harness. Connect the actual Python bridge to an isolated temporary profile."""
import sys
import tempfile
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import Bridge, Engine
from playwright.sync_api import sync_playwright
import shutil

def main():
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        d=Path(tmp)
        engine=Engine(d,{"Workspace":d})
        bridge=Bridge(engine)
        browser=pw.chromium.launch(executable_path=shutil.which("chromium") or None,headless=True,args=["--no-sandbox"] if sys.platform=="linux" else [])
        p=browser.new_page(viewport={"width":1240,"height":810})
        errors=[]
        p.on('pageerror',lambda error:errors.append(str(error)))
        p.expose_function("invokeBridge",lambda fn,*args:getattr(bridge,fn)(*args))
        p.set_content((Path(__file__).resolve().parents[1]/"dashboard.html").read_text(encoding="utf-8"))
        p.evaluate("""() => {window.pywebview={api:new Proxy({}, {get: (_,fn)=>(...args)=>window.invokeBridge(fn,...args)})};
            window.dispatchEvent(new Event('pywebviewready'))}""")
        p.wait_for_function("document.getElementById('current').textContent==='Ready'",timeout=4000)
        p.wait_for_timeout(600)
        if len(sys.argv)>1:
            p.screenshot(path=sys.argv[1])
        for w,h in [(880,620),(1240,810),(1440,900)]:
            p.set_viewport_size(dict(width=w,height=h))
            p.wait_for_timeout(200)
            assert p.evaluate("document.body.scrollWidth <= innerWidth && document.body.scrollHeight <= innerHeight")
            assert p.locator('#send').is_visible()
        p.get_by_text("Operations",exact=True).click()
        p.locator("#flowName").fill("Study")
        p.locator("#flowBody").fill("What time is it\nMy tasks")
        p.locator("#makeFlow").click()
        p.locator("#approve").click(timeout=4000)
        p.get_by_text("Saved study v1",exact=False).first.wait_for(timeout=4000)
        p.get_by_text("Operations",exact=True).click()
        p.locator("#testFlow").click()
        p.get_by_text("Validated permissions",exact=False).first.wait_for(timeout=4000)
        p.get_by_text("Operations",exact=True).click()
        for width in (880,1240):
            p.set_viewport_size(dict(width=width,height=750))
            p.wait_for_timeout(250)
            assert p.evaluate("document.body.scrollWidth<=innerWidth && document.querySelector('#operations .scroll').scrollWidth<=document.querySelector('#operations .scroll').clientWidth+2")
        if len(sys.argv)>2: p.screenshot(path=sys.argv[2])
        p.get_by_text("Settings",exact=True).click()
        p.locator("#review").check()
        p.locator("#save").click()
        p.locator("#request").fill("Create a folder named Projects")
        p.locator("#send").click()
        p.locator("#reviewBox").wait_for(timeout=4000)
        assert not (d/"Projects").exists()
        p.locator("#cancel").click()
        p.get_by_text("Cancelled.",exact=False).first.wait_for(timeout=4000)
        assert not (d/"Projects").exists()
        p.locator("#request").fill("Create a folder named Projects")
        p.keyboard.press("Enter")
        p.locator("#approve").click(timeout=4000)
        p.get_by_text("Folder available",exact=False).wait_for(timeout=4000)
        assert (d/"Projects").is_dir()
        p.get_by_text("Activity",exact=True).click()
        p.get_by_text("directory-exists",exact=True).wait_for(timeout=4000)
        p.get_by_text("Assistant",exact=True).click()
        p.locator("#clear").click()
        p.locator("#welcome").wait_for(timeout=4000)
        p.locator("#request").fill("Create a file named Sample.txt with <img src=x onerror=alert(1)>")
        p.locator("#send").click()
        p.locator("#reviewBox").wait_for(timeout=4000)
        assert p.locator("img").count()==0
        p.keyboard.press("Escape")
        p.locator("#reviewBox").wait_for(state="hidden",timeout=4000)
        assert not (d/"Sample.txt").exists() and not errors,errors
        browser.close()
        engine.journal.db.close()
        print("PASS: Chromium + Python bridge, layouts, settings, approval, rejection, history, clear, literal markup, emergency stop")
if __name__=="__main__":
    main()
