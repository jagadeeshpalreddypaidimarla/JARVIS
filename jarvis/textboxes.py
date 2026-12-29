"""Operate on re-identified text controls. No global key events."""
import re,time
from pathlib import Path
from .core import Problem,Result,SECRET
from .surface import PRIVATE,UNSAFE
from . import windows
def safe(text):
    if (not isinstance(text,str) or not text.strip() or len(text)>2000 or SECRET.search(text)
        or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069]',text)
        or re.search(r'(?<!\d)(?:\d[ -]?){13,19}(?!\d)',text)):
        raise Problem('Use non-sensitive plain text, 1 to 2,000 characters.')
    return text

def clip(value=None):
    import win32clipboard as cb,win32con
    import win32gui as gui
    owner=gui.CreateWindow('STATIC','',0,0,0,0,0,0,0,0,None)
    try:cb.OpenClipboard(owner)
    except Exception:
        gui.DestroyWindow(owner)
        raise Problem("Clipboard in use. Try again.") from None
    try:
        if value is not None:
            safe(value)
            cb.EmptyClipboard()
            cb.SetClipboardText(value,win32con.CF_UNICODETEXT)
        if not cb.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):raise Problem('Copy plain text first.')
        return safe(cb.GetClipboardData(win32con.CF_UNICODETEXT))
    finally:
        cb.CloseClipboard()
        gui.DestroyWindow(owner)

def collect(query):
    import win32gui as g,win32process
    rows=[(h,exe) for h,exe,title in windows.windows()
          if not g.IsIconic(h) and Path(exe).stem.lower() not in UNSAFE and
          (query.casefold()==Path(exe).stem.casefold() or query.casefold() in title.casefold())]
    if len(rows)!=1:raise Problem('Use one visible window. Give its unique title or close duplicates.')
    h,exe=rows[0]
    title=g.GetWindowText(h)
    if not title or PRIVATE.search(title) or SECRET.search(title):raise Problem('Use a non-sensitive window.')
    ident=(h,exe,win32process.GetWindowThreadProcessId(h)[1],title)
    items=[]
    controls=[]
    for x in windows.tree(h).descendants(depth=18)[:1500]:
        try:
            info=x.element_info
            role=info.control_type
            if role!='Edit' and not (role=='Document' and exe=='notepad.exe'): continue
            if not x.is_visible() or not x.is_enabled() or info.element.CurrentIsPassword:continue
            label=info.name.strip()
            if (not label and exe!='notepad.exe') or len(label)>100 or PRIVATE.search(label) or SECRET.search(label):continue
            if PRIVATE.search(str(info.automation_id)):continue
            rid=tuple(info.element.GetRuntimeId())
            if not rid:continue
            items.append((label or 'Notepad editor',rid,role))
            controls.append(x)
            if len(items)>=40:break
        except Exception:continue
    if not items:raise Problem('No supported named text boxes. Try a regular form or a single blank Notepad tab.')
    return dict(identity=ident,items=items,query=query,time=time.monotonic()),controls

def resolve(saved,index):
    if not saved or time.monotonic()-saved['time']>180:raise Problem('Scan text boxes again. Previous scan expired.')
    fresh,controls=collect(saved['query'])
    if any(fresh[k]!=saved[k] for k in ('identity','items')) or not 0<=index<len(controls):
        raise Problem('The target changed. Scan text boxes again.')
    return controls[index]

def text_of(obj):
    try:return obj.iface_value.CurrentValue
    except Exception:
        try:return obj.iface_text.DocumentRange.GetText(2001)
        except Exception:raise Problem('This app does not expose readable text.') from None

def selection(obj):
    ranges=obj.iface_text.GetSelection()
    if ranges.Length!=1:raise Problem('Select one continuous text range.')
    return ranges.GetElement(0).GetText(2001)

def write(obj,value,append):
    safe(value)
    try:
        field=obj.iface_value
        if field.CurrentIsReadOnly:raise Problem('This box is read-only.')
        before=field.CurrentValue
    except Problem:raise
    except Exception:raise Problem('No editable Value pattern. For a blank Notepad tab use Open Notepad and write TEXT.') from None
    if before and not append:raise Problem('Box already has text. Use an empty box or Append to box 1 TEXT.')
    new=safe(before+value)
    if field.CurrentValue!=before:raise Problem('Text changed. Try again.')
    field.SetValue(new)
    return field.CurrentValue==new

def notepad_insert(obj,window,text,append):
    # Address only the visible Windows edit child. Never dispatch global paste.
    import ctypes as ct,win32gui as gui
    handle=obj.element_info.handle
    if (not handle or not gui.IsChild(window,handle) or not gui.IsWindowVisible(handle)
            or gui.GetClassName(handle).lower() not in {'edit','richeditd2dpt','richedit50w'}):
        return write(obj,text,append)
    send=ct.windll.user32.SendMessageW
    send.argtypes=[ct.c_void_p,ct.c_uint,ct.c_size_t,ct.c_void_p]
    send.restype=ct.c_ssize_t
    def read():
        length=send(handle,14,0,None)
        if not 0<=length<=4000:raise Problem('Use a short Notepad example.')
        buf=ct.create_unicode_buffer(length+2)
        send(handle,13,len(buf),ct.cast(buf,ct.c_void_p))
        return buf.value.replace('\r\n','\n').replace('\r','\n')
    previous=read()
    if previous and not append:raise Problem('Choose a blank tab or use Append to box 1 TEXT.')
    text=safe(text).replace('\r\n','\n').replace('\r','\n')
    expected=safe(previous+text)
    if previous!=read() or not gui.IsWindowVisible(handle):raise Problem('Editor changed.')
    end=send(handle,14,0,None)
    send(handle,0xb1,end,end)
    buf=ct.create_unicode_buffer(text.replace('\n','\r\n'))
    send(handle,0xc2,1,ct.cast(buf,ct.c_void_p))
    return read()==expected

def native(a,t,v,data):
    if a=='read_clip':return clip()
    if a=='editors':return collect(t)[0]
    x=resolve(data,int(t)-1)
    if a=='focus_text':
        x.element_info.element.SetFocus()
        ok=bool(x.element_info.element.CurrentHasKeyboardFocus)
    elif a=='select_text':
        text=safe(text_of(x))
        x.iface_text.DocumentRange.Select()
        ok=selection(x)==text
    elif a in ('copy_text','copy_selected'):
        text=safe(selection(x) if a=='copy_selected' else text_of(x))
        ok=clip(text)==text
    elif a in ('paste_text','type_text','append_text'):
        if a=='paste_text' and clip()!=v:raise Problem('Clipboard changed. Paste cancelled.')
        if data['identity'][1]=='notepad.exe':
            ok=notepad_insert(x,data['identity'][0],v,a=='append_text')
        else:ok=write(x,v,a=='append_text')
    else:raise Problem('Unsupported text action.')
    return Result((a.replace('_',' ').capitalize()+' verified for box '+t+'.') if ok else 'Could not verify the change. Inspect the window before repeating.',ok,evidence='control-readback')
