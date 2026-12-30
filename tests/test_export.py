from copy import deepcopy
from unittest import TestCase

from cases import CASES
from verify_export import record, verify, unique_fields


class ExportTests(TestCase):
    def setUp(self):
        self.report = {
            "format": "policy-desk/1", "mode": "fictional offline simulation",
            "currency": "CAD", "amountUnit": "cents", "caseId": "WIRE-101",
            "active": 1, "history": [record(CASES[0]), record(CASES[0].with_amount("10000"))],
        }

    def test_reproduce_original_and_edit(self):
        self.assertEqual(verify(self.report), 2)
        self.assertNotIn("maker-01", str(self.report))

    def test_reject_wrong_clause_or_decision(self):
        for change in [{"threshold": 1500000}, {"outcome": "Approved"}, {"amount": 999999},
                       {"changed": 0}, {"version": 1}, {"findings": []}]:
            report = deepcopy(self.report)
            report["history"][1].update(change)
            with self.assertRaises(ValueError):
                verify(report)
        self.report["history"][0]["findings"][0]["text"] = "Unverified source"
        with self.assertRaises(ValueError):
            verify(self.report)

    def test_reject_ambiguous_input(self):
        with self.assertRaises(ValueError):
            unique_fields([("active", 0), ("active", 1)])

    def test_reject_wrong_sample_or_history_shape(self):
        for change in [{"caseId":"WIRE-102"}, {"currency":"USD"}, {"active":True},
                       {"active":2}, {"history":[]}, {"history":self.report["history"]*16}]:
            with self.assertRaises(ValueError):
                verify({**self.report, **change})
