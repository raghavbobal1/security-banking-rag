from unittest import TestCase
from unittest.mock import patch

from evaluate_search import DATES, EXAMPLES, measure
from retrieval import search


class SearchRegressionTests(TestCase):
    def test_rank_order_abstention_and_edition_integrity(self):
        metrics, failures = measure()
        self.assertEqual(failures, [])
        self.assertGreater(metrics.supported, 0)
        self.assertGreater(metrics.unsupported, 0)
        self.assertEqual(metrics.supported + metrics.unsupported, len(DATES) * len(EXAMPLES))
        self.assertEqual(metrics.first_correct, metrics.supported)
        self.assertEqual(metrics.exact_order, metrics.supported)
        self.assertEqual(metrics.abstained, metrics.unsupported)
        self.assertEqual(metrics.verified, metrics.citations)

    def test_always_returning_latest_w01_fails_every_metric(self):
        stale = search("W01", DATES[-1][0])
        with patch("evaluate_search.search", return_value=stale):
            metrics, failures = measure()
        self.assertTrue(failures)
        self.assertLess(metrics.first_correct, metrics.supported)
        self.assertLess(metrics.exact_order, metrics.supported)
        self.assertEqual(metrics.abstained, 0)
        self.assertLess(metrics.verified, metrics.citations)
