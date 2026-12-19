"""Cross-platform tests for the new platform-independent boundaries."""
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from lexora.activation import MARKER, consume_search, request_search
from lexora.uia_context import allowed_process, candidate_suffix
from lexora.win_hotkeys import shortcut_spec
from lexora.store import DEFAULTS


class PlatformLogicTests(unittest.TestCase):
    def test_native_hotkey_mapping(self):
        self.assertEqual(shortcut_spec('ctrl+alt+f9'), (0x4003, 120))
        self.assertEqual(shortcut_spec('ctrl+shift+a'), (0x4006, 65))
        self.assertEqual(shortcut_spec('super+1'), (0x4008, 49))

    def test_context_only_allowlisted_processes(self):
        for name in ['Chrome.exe', 'ms-teams.exe', 'OUTLOOK.EXE', 'olk.exe', 'Code.exe', 'WhatsApp.exe']:
            self.assertTrue(allowed_process('C:\\Apps\\'+name))
        for name in ['', 'cmd.exe', 'powershell.exe', 'credentialui.exe', 'chrome.exe.bak']:
            self.assertFalse(allowed_process(name))

    def test_prefix_suffix_drops_unrelated_text(self):
        self.assertEqual(candidate_suffix('Private words :salú', ':'), ':salú')
        self.assertEqual(candidate_suffix('Private words no-prefix', ':'), '')
        self.assertEqual(candidate_suffix('Private words ::test', '::'), '::test')
        self.assertEqual(candidate_suffix('foo :hello\n', ':'), '')
        self.assertEqual(candidate_suffix('foo :'+('x'*80), ':'), '')

    def test_activation_is_one_shot(self):
        with tempfile.TemporaryDirectory() as d:
            request_search(d)
            request_search(d)
            self.assertTrue(consume_search(d))
            self.assertFalse(consume_search(d))

    def test_activation_clock_resolution_tolerance(self):
        with tempfile.TemporaryDirectory() as d:
            request_search(d)
            stamp = (Path(d) / MARKER).stat().st_mtime
            self.assertTrue(consume_search(d, now=stamp - 0.1))
            self.assertFalse(consume_search(d, now=stamp))
            request_search(d)
            stamp = (Path(d) / MARKER).stat().st_mtime
            self.assertFalse(consume_search(d, now=stamp - 2))
            self.assertFalse(consume_search(d, now=stamp))

    def test_stale_activation_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            request_search(d)
            self.assertFalse(consume_search(d, now=time.time()+20))
            self.assertFalse(consume_search(d))

    @unittest.skipIf(os.name=='nt', 'symlink privileges on Windows vary')
    def test_activation_does_not_read_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'private'; target.write_text('secret')
            (Path(d)/MARKER).symlink_to(target)
            self.assertFalse(consume_search(d))
            self.assertEqual(target.read_text(),'secret')


    def test_uia_protected_control_never_reads_text(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock
        from lexora.uia_context import read_candidate
        element=Mock()
        element.CurrentProcessId=123
        element.CurrentControlType=50004
        element.GetCurrentPropertyValueEx.return_value=True
        automation=Mock(); automation.GetFocusedElement.return_value=element
        module=SimpleNamespace(CUIAutomation=object(),IUIAutomation=object())
        client=SimpleNamespace(GetModule=lambda _:module,CreateObject=lambda *a,**kw:automation)
        comtypes=SimpleNamespace(CoInitialize=lambda:None,CoUninitialize=lambda:None)
        with patch.dict(sys.modules,{'comtypes':comtypes,'comtypes.client':client}), patch('lexora.uia_context.process_path',return_value='chrome.exe'):
            self.assertEqual(read_candidate(123,':'),'')
        element.GetCurrentPattern.assert_not_called()

    def test_uia_bounded_read_and_focus_recheck(self):
        import sys
        from types import SimpleNamespace
        from unittest.mock import Mock
        from lexora.uia_context import read_candidate
        element=Mock(); element.CurrentProcessId=123; element.CurrentControlType=50004
        element.GetCurrentPropertyValueEx.return_value=False
        element.CurrentIsEnabled=True; element.CurrentIsOffscreen=False; element.CurrentHasKeyboardFocus=True
        caret=Mock(); caret.CompareEndpoints.return_value=0; caret.GetAttributeValue.return_value=False
        caret.GetText.return_value='unrelated :hello'
        pattern=Mock(); pattern.GetCaretRange.return_value=(True,caret)
        element.GetCurrentPattern.return_value.QueryInterface.return_value=pattern
        automation=Mock(); automation.GetFocusedElement.return_value=element; automation.CompareElements.return_value=True
        module=SimpleNamespace(CUIAutomation=object(),IUIAutomation=object(),IUIAutomationTextPattern2=object())
        client=SimpleNamespace(GetModule=lambda _:module,CreateObject=lambda *a,**kw:automation)
        comtypes=SimpleNamespace(CoInitialize=lambda:None,CoUninitialize=lambda:None)
        with patch.dict(sys.modules,{'comtypes':comtypes,'comtypes.client':client}), patch('lexora.uia_context.process_path',return_value='chrome.exe'):
            self.assertEqual(read_candidate(123,':'),':hello')
            automation.CompareElements.return_value=False
            self.assertEqual(read_candidate(123,':'),'')
        caret.MoveEndpointByUnit.assert_called_with(0,0,-81)
        caret.GetText.assert_called_with(81)

    def test_context_opt_in(self):
        self.assertFalse(DEFAULTS['modern_context'])
        self.assertFalse(DEFAULTS['contextual'])


@unittest.skipUnless(os.name=='nt' or os.environ.get('DISPLAY'), 'Display required')
class ContextUITests(unittest.TestCase):
    def setUp(self):
        from lexora.platforms import Base
        from lexora.ui import App
        self.tmp=tempfile.TemporaryDirectory()
        with patch('lexora.ui.backend', lambda events:Base(events)), patch.object(App,'start_tray'):
            self.app=App(self.tmp.name)

    def tearDown(self):
        self.app.exit(); self.tmp.cleanup()

    def test_local_activation_opens_search(self):
        request_search(self.tmp.name)
        self.app.next_signal=0
        with patch.object(self.app,'search_dialog') as opened:
            self.app.poll()
            opened.assert_called_once_with()
        self.assertFalse(consume_search(self.tmp.name))

    def test_disabled_ignores_activation(self):
        self.app.toggle(); request_search(self.tmp.name); self.app.next_signal=0
        with patch.object(self.app,'search_dialog') as opened:
            self.app.poll()
            opened.assert_not_called()

    def test_manual_fallback(self):
        with patch.object(self.app,'search_dialog') as opened:
            self.app.contextual_search()
            opened.assert_called_once_with()

    def test_stale_context_is_ignored(self):
        token=self.app.context_token
        self.app.cancel_context()
        self.app.events.put(('context-result',(token,None,':private')))
        with patch.object(self.app,'search_dialog') as opened:
            self.app.poll()
            opened.assert_not_called()

    def test_context_valid_result_prefills(self):
        self.app.context_job=self.app.root.after(500,lambda:None)
        token=self.app.context_token
        self.app.events.put(('context-result',(token,None,':saludo')))
        with patch.object(self.app,'search_dialog') as opened:
            self.app.poll()
            opened.assert_called_once_with(initial=':saludo')


if __name__=='__main__':
    unittest.main()
