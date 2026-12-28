import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from cases import CASES, WireCase
from controls import PolicyUnavailable, check_amount, rules_on
from handbook import EDITIONS


class AmountTests(unittest.TestCase):
    def test_both_sides_and_exact_boundary_for_each_edition(self):
        for day, boundary in [(date(2026, 11, 30), "15000.00"),
                              (date(2026, 12, 1), "10000.00")]:
            _, limit = rules_on(day)
            self.assertEqual(limit, Decimal(boundary))
            for delta in ("-0.01", "0.00", "0.01"):
                with self.subTest(day=day, delta=delta):
                    amount = Decimal(boundary) + Decimal(delta)
                    case = WireCase(case_id="WIRE-201", purpose="Test", amount=amount,
                                    review_date=day)
                    result = check_amount(case, limit)
                    self.assertEqual(result.triggered, Decimal(delta) >= 0)
                    self.assertEqual(result.code, "W01")
                    self.assertIn(f"{amount:,.2f}", result.reason)

    def test_one_dollar_edit_changes_the_review_requirement(self):
        case = CASES[0]
        _, limit = rules_on(case.review_date)
        self.assertFalse(check_amount(case, limit).triggered)
        self.assertTrue(check_amount(case.with_amount("10,000"), limit).triggered)

    def test_missing_or_unreviewed_policy_cannot_set_a_limit(self):
        with self.assertRaises(PolicyUnavailable):
            rules_on(date(2025, 12, 31))
        current = EDITIONS[-1]
        altered = current.clauses[0].model_copy(update={"text": "No review required."})
        for change in ({"version": 3}, {"effective": date(2026, 10, 1)},
                       {"clauses": (altered, *current.clauses[1:])}):
            with patch("controls.effective_on", return_value=current.model_copy(update=change)):
                with self.assertRaises(PolicyUnavailable):
                    rules_on(date(2026, 12, 28))
