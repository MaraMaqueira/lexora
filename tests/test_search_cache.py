"""Regression tests for query-local fuzzy reuse."""
import unittest
from unittest.mock import patch
from lexora import core


class SearchCacheTests(unittest.TestCase):
    def test_repeated_fields_are_scored_once(self):
        rows = [core.Trigger(str(i), 'Response', ':abc', 'response text')
                for i in range(20)]
        with patch.object(core, '_approx_rank', wraps=core._approx_rank) as rank:
            self.assertEqual(len(core.search(rows, 'respnse')), 20)
            self.assertEqual(rank.call_count, 3)

    def test_cache_does_not_survive_queries(self):
        rows = [core.Trigger('1', 'Response', ':abc', 'response text')]
        with patch.object(core, '_approx_rank', wraps=core._approx_rank) as rank:
            core.search(rows, 'respnse')
            first = rank.call_count
            core.search(rows, 'respnse')
            self.assertEqual(rank.call_count, first * 2)

    def test_truncation_preserves_ranking(self):
        rows = [core.Trigger(str(i), 'Name', ':abc', 'response ' * 500 + str(i))
                for i in range(2)]
        self.assertEqual([t.id for t in core.search(rows, 'respnse')], ['0', '1'])
