"""Optional, explicit Windows accessibility lookup.

Runs only after the user invokes the search shortcut. No keyboard hook, no
whole-document reads, no text mutation, no logging of queried text. A failure
returns an empty query. UI Automation support depends on the target provider.
"""
import re
import os
from pathlib import PureWindowsPath

APPS = frozenset({'chrome.exe', 'ms-teams.exe', 'teams.exe', 'outlook.exe',
                  'olk.exe', 'code.exe', 'whatsapp.exe', 'whatsapp.root.exe'})


def allowed_process(path):
    return bool(path) and PureWindowsPath(path).name.casefold() in APPS


def candidate_suffix(text, prefix):
    # Only a bounded suffix of a single token. No unrelated field text is returned.
    if not isinstance(text, str) or not prefix:
        return ''
    token = re.split(r'\s', text[-81:])[-1]
    if len(token) <= 80 and token.startswith(prefix) and all(c.isprintable() for c in token):
        return token
    return ''


def process_path(pid):
    import ctypes as c
    from ctypes import wintypes as w
    k = c.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.OpenProcess.restype = w.HANDLE
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
    k.QueryFullProcessImageNameW.restype = w.BOOL
    k.CloseHandle.argtypes = [w.HANDLE]
    k.CloseHandle.restype = w.BOOL
    h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ''
    try:
        size = w.DWORD(32768)
        buf = c.create_unicode_buffer(size.value)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, c.byref(size)) else ''
    finally:
        k.CloseHandle(h)


def read_candidate(pid, prefix):
    if not allowed_process(process_path(pid)):
        return ''
    import comtypes
    comtypes.CoInitialize()
    try:
        from comtypes.client import GetModule, CreateObject
        mod = GetModule(os.path.join(os.environ.get('SystemRoot',r'C:\Windows'),'System32','UIAutomationCore.dll'))
        automation = CreateObject(mod.CUIAutomation, interface=mod.IUIAutomation)
        element = automation.GetFocusedElement()
        # Reject non-edit, password, disabled, offscreen, and foreign process controls.
        if (not element or element.CurrentProcessId != pid or element.CurrentControlType != 50004
                or element.GetCurrentPropertyValueEx(30019, True) is not False
                or not element.CurrentIsEnabled
                or element.CurrentIsOffscreen or not element.CurrentHasKeyboardFocus):
            return ''
        raw = element.GetCurrentPattern(10024)  # UIA_TextPattern2Id
        if not raw:
            return ''
        pattern = raw.QueryInterface(mod.IUIAutomationTextPattern2)
        active, caret = pattern.GetCaretRange()
        if not active or not caret:
            return ''
        # Require a degenerate range and explicit writable status.
        if caret.CompareEndpoints(0, caret, 1) != 0:
            return ''
        if caret.GetAttributeValue(40015) is not False:  # UIA_IsReadOnlyAttributeId; reject mixed/unknown
            return ''
        caret.MoveEndpointByUnit(0, 0, -81)  # Start, TextUnit_Character
        text = caret.GetText(81)
        # Recheck focused element to avoid a stale result.
        current = automation.GetFocusedElement()
        if not current or not automation.CompareElements(element, current) or current.GetCurrentPropertyValueEx(30019, True) is not False:
            return ''
        return candidate_suffix(text, prefix)
    finally:
        comtypes.CoUninitialize()
