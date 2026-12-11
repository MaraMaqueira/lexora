"""Windows RegisterHotKey backend. No keystroke recording or injection.

The worker owns its thread message queue and registrations. No Tk calls.
"""
import queue
import threading

MODS = {'alt': 1, 'ctrl': 2, 'shift': 4, 'super': 8}


def shortcut_spec(combo):
    parts = combo.split('+')
    mask = 0x4000  # MOD_NOREPEAT
    for part in parts[:-1]:
        mask |= MODS[part]
    key = parts[-1]
    vk = 111 + int(key[1:]) if len(key) > 1 and key.startswith('f') else ord(key.upper())
    return mask, vk


class RegisteredHotkeys:
    def __init__(self, events):
        self.events = events
        self.requests = queue.Queue()
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name='lexora-win-hotkeys')
        self.thread.start()

    def configure(self, actions):
        self.requests.put(dict(actions))

    def _run(self):
        import ctypes as c
        from ctypes import wintypes as w
        registered = {}
        u = None
        try:
            u = c.WinDLL('user32', use_last_error=True)
            u.RegisterHotKey.argtypes = [w.HWND, c.c_int, w.UINT, w.UINT]
            u.RegisterHotKey.restype = w.BOOL
            u.UnregisterHotKey.argtypes = [w.HWND, c.c_int]
            u.UnregisterHotKey.restype = w.BOOL
            u.PeekMessageW.argtypes = [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]
            u.PeekMessageW.restype = w.BOOL
            msg = w.MSG()
            u.PeekMessageW(c.byref(msg), None, 0, 0, 0)  # initialize queue
            next_id = 1
            while not self.stopping.is_set():
                latest = None
                try:
                    while True:
                        latest = self.requests.get_nowait()
                except queue.Empty:
                    pass
                if latest is not None:
                    for ident in registered:
                        u.UnregisterHotKey(None, ident)
                    registered.clear()
                    # Discard old WM_HOTKEY events before reconfiguration.
                    while u.PeekMessageW(c.byref(msg), None, 0x312, 0x312, 1):
                        pass
                    for combo, action in latest.items():
                        mask, vk = shortcut_spec(combo)
                        ident = next_id
                        next_id = next_id % 0xBFFF + 1
                        if u.RegisterHotKey(None, ident, mask, vk):
                            registered[ident] = action
                        else:
                            self.events.put(('error', 'Windows shortcut unavailable: ' + combo))
                while u.PeekMessageW(c.byref(msg), None, 0x312, 0x312, 1):
                    action = registered.get(int(msg.wParam))
                    if action is not None and not self.stopping.is_set():
                        self.events.put(('shortcut', action))
                self.stopping.wait(.025)
        except Exception:
            self.events.put(('error', 'Windows global shortcut registration unavailable'))
        finally:
            if u is not None:
                for ident in registered:
                    u.UnregisterHotKey(None, ident)

    def stop(self):
        self.stopping.set()
        self.thread.join(.5)
