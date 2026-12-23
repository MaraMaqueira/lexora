import tempfile
import unittest
from pathlib import Path
from lexora.core import Trigger
from lexora.store import Store

class HistoryPrivacyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'library.db')
        self.addCleanup(self.store.close)
        self.store.replace([Trigger('a', 'Example', ':a', 'Example text')], {})

    def count(self):
        return self.store.db.execute('SELECT COUNT(*) FROM history').fetchone()[0]

    def configure(self, value):
        self.store.replace(self.store.items(), {}, {**self.store.settings(), 'record_history': value})

    def test_default_keeps_statistics_without_event_history(self):
        self.assertFalse(self.store.settings()['record_history'])
        self.store.used('a')
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.store.items()[0].uses, 1)

    def test_opt_in_and_disable_preserve_previous_history(self):
        self.configure(True)
        self.store.used('a')
        self.assertEqual(self.count(), 1)
        self.configure(False)
        self.store.used('a')
        self.assertEqual(self.count(), 1)
        self.assertEqual(self.store.items()[0].uses, 2)

    def test_invalid_setting_rejected(self):
        with self.assertRaises(ValueError):
            self.configure('yes')
        self.assertFalse(self.store.settings()['record_history'])
