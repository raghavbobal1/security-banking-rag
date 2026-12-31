"""Fictional handbook acceptance examples, independent of ranking weights."""

import unittest
from datetime import date
from unittest.mock import patch

from cases import CASES
from controls import Outcome, PolicyUnavailable, evaluate
from evidence import explain
from retrieval import search


class EvidenceTests(unittest.TestCase):
    def test_same_wire_across_the_cutover(self):
        wire = CASES[1]
        before = wire.model_dump()
        question = "Does this C$10,000 wire need a second reviewer?"
        for day, version, outcome, triggered, clause in [
            (date(2026, 11, 30), 1, Outcome.STANDARD_REVIEW, False,
             "A wire of CAD 15,000.00 or more requires a second authorized reviewer."),
            (date(2026, 12, 1), 2, Outcome.SECOND_REVIEW, True,
             "A wire of CAD 10,000.00 or more requires a second authorized reviewer."),
        ]:
            with self.subTest(day=day):
                report = explain(wire, day, question)
                self.assertEqual(report.review.case_id, "WIRE-102")
                self.assertEqual(str(report.review.amount), "10000.00")
                self.assertEqual(report.review.outcome, outcome)
                self.assertEqual(report.review.policy_version, version)
                item, = report.items
                self.assertEqual(item.finding.triggered, triggered)
                self.assertEqual(item.match.source, f"/api/policies/{version}/W01")
                self.assertEqual(item.match.clause.text, clause)
                self.assertNotIn("approved", item.finding.reason.lower())
                if not triggered:
                    self.assertIn("amount alone does not require", item.finding.reason)
        self.assertEqual(wire.model_dump(), before)

    def test_questions_never_rewrite_or_reorder_controls(self):
        for wire in CASES:
            original = evaluate(wire)
            for q in ["second reviewer", "beneficiary", "self-review", "What is the USD cutoff?"]:
                report = explain(wire, wire.review_date, q)
                self.assertEqual(report.review, original)
                if "USD" in q:
                    self.assertEqual(report.result.status, "unsupported")
                    self.assertEqual(report.result.matches, ())
                    self.assertEqual(report.items, ())

    def test_stale_or_misdirected_citations_fail_closed(self):
        day = date(2026, 12, 1)
        current = search("W01", day)
        bad_link = current.matches[0].model_copy(update={"source": "/api/policies/2/W02"})
        forged = current.matches[0].clause.model_copy(update={"text": "Wrong wording"})
        altered = current.matches[0].model_copy(update={"clause": forged})
        for bad in [search("W01", date(2026, 11, 30)),
                    current.model_copy(update={"matches": (altered,)}),
                    current.model_copy(update={"matches": (bad_link,)})]:
            with patch("evidence.search", return_value=bad), self.assertRaises(PolicyUnavailable):
                explain(CASES[1], day, "W01")

    def test_inconsistent_search_results_are_rejected(self):
        day = date(2026, 12, 1)
        found = search("W01", day)
        for edits in ({"status": "unsupported"}, {"matches": ()},
                      {"matches": found.matches * 2}):
            with patch("evidence.search", return_value=found.model_copy(update=edits)):
                with self.assertRaises(PolicyUnavailable):
                    explain(CASES[1], day, "W01")
