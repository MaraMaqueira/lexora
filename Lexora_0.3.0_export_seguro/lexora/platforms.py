"""OS integration. No synthetic Enter, paste, keyboard injection or shell commands.
Windows reads only candidates in known non-password Edit controls. X11 only
registers explicit hotkeys. Wayland intentionally falls back to the UI.
"""
import os, sys, threading, queue, ctypes, subprocess
from pathlib import Path
from .core import PrefixBuffer
from .win_hotkeys import RegisteredHotkeys


def data_dir(portable=False):
    if portable:
        return Path(sys.executable if getattr(sys,'frozen',False) else Path(__file__).parent.parent/'main.py').resolve().parent/'data'
    if sys.platform=='win32': return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Lexora'
    return Path(os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local/share')))/'lexora'


def autostart(enabled, portable=False):
    args=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve().parent.parent/'main.py')]
    if portable: args.append('--portable')
    args.append('--background')
    if sys.platform=='win32':
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Run',0,winreg.KEY_SET_VALUE) as key:
            if enabled: winreg.SetValueEx(key,'Lexora',0,winreg.REG_SZ,subprocess.list2cmdline(args))
            else:
                try: winreg.DeleteValue(key,'Lexora')
                except FileNotFoundError: pass
    else:
        path=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'autostart/lexora.desktop'
        if enabled:
            path.parent.mkdir(parents=True,exist_ok=True)
            def quote(a): return '"'+a.replace('\\','\\\\').replace('"','\\"').replace('$','\\$').replace('`','\\`').replace('%','%%')+'"'
            path.write_text('[Desktop Entry]\nType=Application\nName=Lexora\nExec='+' '.join(map(quote,args))+'\nTerminal=false\n',encoding='utf-8')
        else: path.unlink(missing_ok=True)


class Base:
    status='Manual / clipboard'
    def __init__(self, events): self.events=events; self.enabled=True; self.armed=False; self.contextual=False
    def configure(self, config, shortcuts): self.enabled=config['enabled']; self.contextual=config.get('contextual',False)
    def reset(self): self.armed=False
    def focus(self): return None
    def rect(self, target): return None
    def popup_style(self, window): pass
    def replace(self, target, candidate, text): return False
    def stop(self): pass
    def request_context(self, token, prefix): return False


class Windows(Base):
    status='Windows · native Edit / clipboard'
    def __init__(self, events):
        super().__init__(events)
        from ctypes import wintypes as w
        self.w=w; self.u=ctypes.WinDLL('user32',use_last_error=True); self.k=ctypes.WinDLL('kernel32',use_last_error=True)
        U=self.u
        L=ctypes.c_ssize_t; P=ctypes.c_size_t
        class GUI(ctypes.Structure):
            _fields_=[('cbSize',w.DWORD),('flags',w.DWORD)]+[(n,w.HWND) for n in ('hwndActive','hwndFocus','hwndCapture','hwndMenuOwner','hwndMoveSize','hwndCaret')]+[('rcCaret',w.RECT)]
        class KBD(ctypes.Structure):
            _fields_=[('vkCode',w.DWORD),('scanCode',w.DWORD),('flags',w.DWORD),('time',w.DWORD),('dwExtraInfo',P)]
        self.GUI=GUI; self.KBD=KBD
        self.HOOK=ctypes.WINFUNCTYPE(L,ctypes.c_int,w.WPARAM,w.LPARAM)
        signatures={
            'SetWindowsHookExW':([ctypes.c_int,self.HOOK,w.HINSTANCE,w.DWORD],w.HHOOK),
            'CallNextHookEx':([w.HHOOK,ctypes.c_int,w.WPARAM,w.LPARAM],L),
            'UnhookWindowsHookEx':([w.HHOOK],w.BOOL),
            'GetForegroundWindow':([],w.HWND), 'GetWindowThreadProcessId':([w.HWND,ctypes.POINTER(w.DWORD)],w.DWORD),
            'GetGUIThreadInfo':([w.DWORD,ctypes.POINTER(GUI)],w.BOOL),
            'GetClassNameW':([w.HWND,w.LPWSTR,ctypes.c_int],ctypes.c_int),
            'GetWindowLongW':([w.HWND,ctypes.c_int],w.LONG), 'SetWindowLongW':([w.HWND,ctypes.c_int,w.LONG],w.LONG),
            'GetAncestor':([w.HWND,w.UINT],w.HWND), 'GetWindowRect':([w.HWND,ctypes.POINTER(w.RECT)],w.BOOL),
            'GetAsyncKeyState':([ctypes.c_int],ctypes.c_short),'GetKeyState':([ctypes.c_int],ctypes.c_short),
            'GetKeyboardLayout':([w.DWORD],w.HKL),
            'ToUnicodeEx':([w.UINT,w.UINT,ctypes.POINTER(ctypes.c_ubyte),w.LPWSTR,ctypes.c_int,w.UINT,w.HKL],ctypes.c_int),
            'IsWindow':([w.HWND],w.BOOL)
        }
        for n,(a,r) in signatures.items(): f=getattr(U,n); f.argtypes=a; f.restype=r
        self.k.GetModuleHandleW.argtypes=[w.LPCWSTR]; self.k.GetModuleHandleW.restype=w.HMODULE
        self.buffer=PrefixBuffer(); self.target=None; self.confirm=119; self.swallowed=set(); self.hook=None
        self.callback=self.HOOK(self._hook)
        self.registered=RegisteredHotkeys(events)
        self.context_busy=threading.Lock()
    def configure(self, config, shortcuts):
        super().configure(config,shortcuts); self.reset(); self.buffer=PrefixBuffer(config['prefix']); self.confirm=119  # Never consume Enter/Tab in another app
        self.modern_context=config.get('modern_context',False)
        self.registered.configure(shortcuts if self.enabled else {})
        # Global shortcuts no longer require a keyboard hook. The legacy hook
        # is installed only while experimental Edit autocomplete is enabled.
        if self.enabled and self.contextual and not self.hook:
            self.hook=self.u.SetWindowsHookExW(13,self.callback,self.k.GetModuleHandleW(None),0)
            if not self.hook: self.events.put(('error','Windows Edit autocomplete unavailable'))
        elif not (self.enabled and self.contextual) and self.hook and not self.swallowed:
            self.u.UnhookWindowsHookEx(self.hook); self.hook=None
    def request_context(self,token,prefix):
        if not self.enabled or not self.modern_context: return False
        target=self.focus()
        if not target or target[2]==os.getpid() or not self.context_busy.acquire(blocking=False): return False
        def work():
            try:
                from .uia_context import read_candidate
                candidate=read_candidate(target[2],prefix)
                if self.focus()!=target: candidate=''
                self.events.put(('context-result',(token,target,candidate)))
            except Exception:
                self.events.put(('context-result',(token,target,'')))
            finally: self.context_busy.release()
        threading.Thread(target=work,daemon=True,name='lexora-uia').start()
        return True
    def reset(self):
        super().reset(); self.buffer.reset(); self.target=None
    def focus(self):
        w=self.w; fg=self.u.GetForegroundWindow(); pid=w.DWORD(); thread=self.u.GetWindowThreadProcessId(fg,ctypes.byref(pid)); gui=self.GUI(); gui.cbSize=ctypes.sizeof(gui)
        if not fg or not thread or not self.u.GetGUIThreadInfo(thread,ctypes.byref(gui)) or not gui.hwndFocus: return None
        return (int(fg),int(gui.hwndFocus),int(pid.value),int(thread))
    def _eligible(self,target):
        if not target or target[2]==os.getpid(): return False
        buf=ctypes.create_unicode_buffer(128); self.u.GetClassNameW(target[1],buf,128)
        style=self.u.GetWindowLongW(target[1],-16)
        # Only standard Edit; do not collect input from browsers, terminals or unknown/password controls.
        return buf.value.lower()=='edit' and not(style & (0x20|0x800|0x08000000))
    def _mods(self):
        return [name for name,vks in [('ctrl',[0x11]),('alt',[0x12]),('shift',[0x10]),('super',[0x5b,0x5c])] if any(self.u.GetAsyncKeyState(v)&0x8000 for v in vks)]
    def _hook(self,code,msg,ptr):
        try:
            if code>=0:
                k=ctypes.cast(ptr,ctypes.POINTER(self.KBD)).contents; vk=k.vkCode
                if k.flags&0x10: return self.u.CallNextHookEx(self.hook,code,msg,ptr)
                if msg in (0x101,0x105):
                    if vk in self.swallowed: self.swallowed.discard(vk); return 1
                elif msg in (0x100,0x104) and self.enabled:
                    if vk in self.swallowed: return 1
                    mods=self._mods()
                    if not self.contextual:
                        return self.u.CallNextHookEx(self.hook,code,msg,ptr)
                    target=self.focus()
                    if target!=self.target:
                        self.reset(); self.events.put(('hide',None))
                    if self._eligible(target):
                        if self.armed and not mods and vk in (38,40,27,self.confirm):
                            self.events.put(('nav',({38:'up',40:'down',27:'cancel',self.confirm:'confirm'}[vk], target, self.buffer.candidate))); self.swallowed.add(vk); return 1
                        if vk in (16,20,160,161): return self.u.CallNextHookEx(self.hook,code,msg,ptr)
                        if any(m in mods for m in ('ctrl','alt','super')) or vk in (9,13,27,33,34,35,36,37,38,39,40,45,46):
                            self.reset(); self.events.put(('hide',None))
                        else:
                            if vk==8: char='\b'
                            else:
                                state=(ctypes.c_ubyte*256)(); state[16]=128 if 'shift' in mods else 0; state[20]=self.u.GetKeyState(20)&1
                                text=ctypes.create_unicode_buffer(8); n=self.u.ToUnicodeEx(vk,k.scanCode,state,text,8,4,self.u.GetKeyboardLayout(target[3])); char=text.value if n==1 else ''
                            self.target=target; previous=self.buffer.candidate; cand=self.buffer.feed(char)
                            if cand != previous:
                                self.events.put(('candidate',(target,cand)))
                    elif self.armed: self.reset(); self.events.put(('hide',None))
        except Exception:
            self.reset(); self.events.put(('error','Keyboard integration reset'))
        return self.u.CallNextHookEx(self.hook,code,msg,ptr)
    def rect(self,target):
        if not target: return None
        r=self.w.RECT()
        if self.u.GetWindowRect(target[1],ctypes.byref(r)): return (r.left,r.top,r.right,r.bottom)
    def popup_style(self,window):
        window.update_idletasks(); hwnd=self.u.GetAncestor(window.winfo_id(),2) or window.winfo_id(); style=self.u.GetWindowLongW(hwnd,-20); self.u.SetWindowLongW(hwnd,-20,style|0x08000000|0x80)
    # The release candidate intentionally has no cross-process text mutation.
    # Inherited Base.replace always returns False.
    def stop(self):
        self.registered.stop()
        if self.hook: self.u.UnhookWindowsHookEx(self.hook); self.hook=None


class X11(Base):
    status='Linux X11 · global shortcuts / clipboard'
    def __init__(self,events):
        super().__init__(events); from Xlib import X, XK, display
        self.X=X; self.XK=XK; self.display=display; self.requests=queue.Queue(); self.running=True
        self.thread=threading.Thread(target=self._loop,daemon=True); self.thread.start()
    def configure(self,config,shortcuts):
        super().configure(config,shortcuts); self.active_actions = dict(shortcuts) if self.enabled else {}
        self.requests.put(self.active_actions)
    def _loop(self):
        import select
        try:
            d=self.display.Display(); root=d.screen().root; X=self.X; mapping={}
            while self.running:
                try:
                    keys=self.requests.get_nowait(); root.ungrab_key(X.AnyKey,X.AnyModifier); mapping={}
                    for combo,action in keys.items():
                        parts=combo.split('+'); mask=0
                        for m in parts[:-1]: mask|={'ctrl':X.ControlMask,'alt':X.Mod1Mask,'shift':X.ShiftMask,'super':X.Mod4Mask}[m]
                        sym=self.XK.string_to_keysym(parts[-1].upper() if parts[-1].startswith('f') and len(parts[-1])>1 else parts[-1]); code=d.keysym_to_keycode(sym)
                        if not code: continue
                        mapping[code,mask]=action
                        for locks in (0,X.LockMask,X.Mod2Mask,X.LockMask|X.Mod2Mask):
                            root.grab_key(code,mask|locks,False,X.GrabModeAsync,X.GrabModeAsync,onerror=lambda *_:self.events.put(('error','X11 shortcut unavailable or already registered')))
                    d.sync()
                except queue.Empty: pass
                while d.pending_events():
                    e=d.next_event()
                    if e.type==X.KeyPress and self.enabled:
                        action=mapping.get((e.detail,e.state & (X.ControlMask|X.Mod1Mask|X.ShiftMask|X.Mod4Mask)))
                        if action and action in getattr(self,'active_actions',{}).values(): self.events.put(('shortcut',action))
                select.select([d.fileno()],[],[],.05)
            root.ungrab_key(X.AnyKey,X.AnyModifier); d.sync(); d.close()
        except Exception: self.events.put(('error','X11 global shortcuts unavailable'))
    def stop(self): self.running=False; self.thread.join(.5)


def backend(events):
    try:
        if sys.platform=='win32': return Windows(events)
        if os.environ.get('DISPLAY') and os.environ.get('XDG_SESSION_TYPE','').lower()!='wayland' and not os.environ.get('WAYLAND_DISPLAY'): return X11(events)
    except Exception: events.put(('error','OS integration unavailable; using manual mode'))
    return Base(events)
