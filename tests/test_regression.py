"""Regression tests for lifecycle and explicit clipboard confirmation."""
import os
import queue
import tempfile
import unittest
from pathlib import Path
from lexora.core import Trigger
from lexora.instance import InstanceLock, AlreadyRunning
from lexora.store import Store, DEFAULTS
from lexora.platforms import Base


class LifecycleTests(unittest.TestCase):
    def test_instance_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            with InstanceLock(directory):
                with self.assertRaises(AlreadyRunning):
                    InstanceLock(directory)
            with InstanceLock(directory):
                pass

    def test_backup_refuses_active_database(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'lexora.sqlite3'
            store = Store(path)
            try:
                with self.assertRaises(ValueError):
                    store.backup(path)
            finally:
                store.close()

    def test_safe_defaults(self):
        self.assertFalse(DEFAULTS['contextual'])
        self.assertFalse(DEFAULTS['native_replace'])
        self.assertEqual(DEFAULTS['confirm'], 'F8')
        backend = Base(queue.Queue())
        backend.configure(DEFAULTS, {})
        self.assertFalse(backend.contextual)
        self.assertFalse(backend.replace(None, ':test', 'line 1\nline 2'))


@unittest.skipUnless(os.name == 'nt' or os.environ.get('DISPLAY'), 'Desktop display required')
class ConfirmationTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        from lexora.ui import App
        self.tmp = tempfile.TemporaryDirectory()
        # Isolate the clipboard/GUI tests from global keyboard and tray integration.
        with patch('lexora.ui.backend', lambda events: Base(events)), patch.object(App, 'start_tray'):
            self.app = App(self.tmp.name)
        self.a = Trigger('id', 'Greeting', ':hi', 'Hola [edit]\nGracias [edit]')
        self.app.commit([self.a], {})
        self.app.root.clipboard_clear()
        self.app.root.clipboard_append('original')

    def tearDown(self):
        self.app.exit()
        self.tmp.cleanup()

    def widgets(self, parent):
        for child in parent.winfo_children():
            yield child
            yield from self.widgets(child)

    def open_confirmation(self):
        self.app.confirm(self.app.items[0])
        self.app.root.update()
        return next(iter(self.app.confirmations))

    def test_cancel_preserves_clipboard_and_usage(self):
        window = self.open_confirmation()
        window.destroy()
        self.assertEqual(self.app.root.clipboard_get(), 'original')
        self.assertEqual(self.app.store.items()[0].uses, 0)

    def test_explicit_confirmation_copies_multiline(self):
        from tkinter import ttk
        window = self.open_confirmation()
        entries = [w for w in self.widgets(window) if isinstance(w, ttk.Entry)]
        for widget, value in zip(entries, ['María', '🙂']):
            widget.insert(0, value)
        self.app.root.update()
        self.assertEqual(self.app.root.clipboard_get(), 'original')
        button = next(w for w in self.widgets(window) if isinstance(w, ttk.Button) and w.cget('text') == 'Confirmar y copiar')
        button.invoke()
        self.assertEqual(self.app.root.clipboard_get(), 'Hola María\nGracias 🙂')
        self.assertEqual(self.app.store.items()[0].uses, 1)

    def test_change_invalidates_confirmation(self):
        window = self.open_confirmation()
        self.app.commit([Trigger('id', 'Changed', ':hi', 'new text')], {})
        self.assertFalse(window.winfo_exists())
        self.assertEqual(self.app.root.clipboard_get(), 'original')

    def test_disable_invalidates_confirmation(self):
        window = self.open_confirmation()
        self.app.toggle()
        self.assertFalse(window.winfo_exists())
        self.assertEqual(self.app.root.clipboard_get(), 'original')

    def test_undo_preserves_usage(self):
        self.app.commit([Trigger('id', 'Updated', ':hi', 'new text')], {})
        self.app.store.used('id')
        self.app.items = self.app.store.items()
        self.app.undo_change()
        self.assertEqual(self.app.items[0].uses, 1)
        self.assertEqual(self.app.items[0].name, 'Greeting')


if __name__ == '__main__':
    unittest.main()
