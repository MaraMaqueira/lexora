import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from lexora.core import Trigger
from lexora.store import Store


class BackupSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.source = self.root / 'live.db'
        self.store = Store(self.source)
        self.store.replace([Trigger('a', 'Hello', ':hi', 'Hello')], {})

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_reject_live_sidecars(self):
        for suffix in ('-wal', '-shm', '-journal'):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                self.store.backup(Path(str(self.source) + suffix))
        self.assertEqual(self.store.items()[0].id, 'a')

    def test_failed_replace_preserves_previous_backup(self):
        target = self.root / 'backup.db'
        target.write_bytes(b'previous')
        with patch('lexora.store.os.replace', side_effect=OSError('failure')):
            with self.assertRaises(OSError):
                self.store.backup(target)
        self.assertEqual(target.read_bytes(), b'previous')
        self.assertFalse(list(self.root.glob('.lexora-backup-*')))

    def test_backup_is_standalone_and_replaces_previous(self):
        target = self.root / 'backup.db'
        target.write_bytes(b'previous')
        self.store.backup(target)
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(db.execute('PRAGMA quick_check').fetchall(), [('ok',)])
            self.assertEqual(db.execute('SELECT id FROM triggers').fetchall(), [('a',)])
            self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0], 'delete')
        self.assertFalse(list(self.root.glob('.lexora-backup-*')))

    def test_reject_destination_with_sidecar(self):
        target = self.root / 'backup.db'
        target.write_bytes(b'previous')
        sidecar = Path(str(target) + '-wal')
        sidecar.write_bytes(b'other')
        with self.assertRaises(ValueError):
            self.store.backup(target)
        self.assertEqual(target.read_bytes(), b'previous')
        self.assertEqual(sidecar.read_bytes(), b'other')

    @unittest.skipIf(os.name == 'nt', 'Symlink privileges vary on Windows')
    def test_reject_symlink_destination(self):
        target = self.root / 'backup.db'
        private = self.root / 'private.txt'
        private.write_bytes(b'private')
        target.symlink_to(private)
        with self.assertRaises(ValueError):
            self.store.backup(target)
        self.assertEqual(private.read_bytes(), b'private')
