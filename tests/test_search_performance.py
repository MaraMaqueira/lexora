import unittest
from unittest.mock import patch
from lexora.core import Trigger, normalize, search


class SearchPerformanceTests(unittest.TestCase):
    def test_ascii_and_unicode_normalization(self):
        self.assertEqual(normalize('ABC :123'), 'abc :123')
        self.assertEqual(normalize('ÁCCIÓN Straße'), 'accion strasse')

    def test_exact_command_skips_long_body(self):
        row = Trigger('1', 'Name', ':exact', 'x' * 200000)
        with patch('lexora.core.normalize', wraps=normalize) as norm:
            self.assertEqual(search([row], ':exact'), [row])
            self.assertNotIn(row.text, [call.args[0] for call in norm.call_args_list])

    def test_body_and_fuzzy_matches_remain_available(self):
        row = Trigger('1', 'Name', ':cmd', 'Información de fibra')
        self.assertEqual(search([row], 'fibra'), [row])
        self.assertEqual(search([row], 'infromacion'), [row])
        self.assertEqual(search([row], 'fibra', contextual=True), [])

    def test_exact_ties_preserve_usage_order(self):
        a = Trigger('a', 'Alpha', ':a', 'target', uses=1)
        b = Trigger('b', 'Beta', ':b', 'target', uses=3)
        self.assertEqual(search([a,b], 'target'), [b,a])
        self.assertEqual(search([a,b], 'target', usage=False), [a,b])
