import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from lexora.store import encode, decode

class ExportSafetyTests(unittest.TestCase):
    @unittest.skipIf(os.name == 'nt', 'Symlink privileges vary on Windows')
    def test_predictable_temp_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            private = root / 'private.txt'
            private.write_text('untouched')
            dest = root / 'export.json'
            dest.with_name('export.json.tmp').symlink_to(private)
            encode(dest, {'text': 'hola'})
            self.assertEqual(private.read_text(), 'untouched')
            self.assertEqual(decode(dest), {'text': 'hola'})

    def test_failed_replace_preserves_destination_and_cleans_temp(self):
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / 'export.json'
            dest.write_text('original')
            with patch('lexora.store.os.replace', side_effect=OSError('failure')):
                with self.assertRaises(OSError):
                    encode(dest, {'text': 'hola'})
            self.assertEqual(dest.read_text(), 'original')
            self.assertEqual(list(Path(d).iterdir()), [dest])
