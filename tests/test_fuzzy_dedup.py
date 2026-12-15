import unittest
from difflib import SequenceMatcher
from unittest.mock import patch
from lexora.core import _approx_rank, rank

class FuzzyDedupTests(unittest.TestCase):
    def test_repeated_words_only_compared_once(self):
        with patch('lexora.core.SequenceMatcher', wraps=SequenceMatcher) as matcher:
            self.assertEqual(_approx_rank('respnse', 'response ' * 120), (1, 14/15))
            self.assertEqual(matcher.call_count, 1)

    def test_word_budget_preserved(self):
        self.assertEqual(_approx_rank('respnse', 'zzz ' * 120 + 'response'), (0, 0.))

    def test_truncated_candidates_deduplicated(self):
        with patch('lexora.core.SequenceMatcher', wraps=SequenceMatcher) as matcher:
            _approx_rank('abc', 'abcdeX abcdeY')
            self.assertEqual(matcher.call_count, 1)

    def test_direct_match_unchanged(self):
        self.assertEqual(rank('acción', 'ACCIÓN'), (4, 1.))
