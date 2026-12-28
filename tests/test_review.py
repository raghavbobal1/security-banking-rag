"""Cross-control regression tests for the fictional routing rules."""

import unittest
from datetime import date
from itertools import product
from unittest.mock import patch

from cases import CASES, WireCase
from controls import Outcome, PolicyUnavailable, evaluate
from handbook import EDITIONS


class ReviewTests(unittest.TestCase):
    def test_four_queue_examples(self):
        self.assertEqual([evaluate(c).outcome for c in CASES], [
            Outcome.STANDARD_REVIEW, Outcome.SECOND_REVIEW,
            Outcome.VERIFY_INSTRUCTIONS, Outcome.BLOCK_SELF_REVIEW,
        ])

    def test_all_control_combinations_retain_each_reason(self):
        for high, changed, conflict in product((False, True), repeat=3):
            with self.subTest(high=high, changed=changed, conflict=conflict):
                case = WireCase(
                    case_id="WIRE-999", purpose="Combination",
                    amount="10000.00" if high else "9999.99",
                    instructions_changed=changed,
                    reviewer="maker-01" if conflict else "reviewer-02",
                )
                result = evaluate(case)
                self.assertEqual({f.code: f.triggered for f in result.findings},
                                 {"W01": high, "W02": changed, "W03": conflict})
                expected = next(action for applies, action in [
                    (conflict, Outcome.BLOCK_SELF_REVIEW),
                    (changed, Outcome.VERIFY_INSTRUCTIONS),
                    (high, Outcome.SECOND_REVIEW),
                    (True, Outcome.STANDARD_REVIEW),
                ] if applies)
                self.assertEqual(result.outcome, expected)
                self.assertEqual(result, evaluate(case))

    def test_reverification_keeps_the_second_reviewer_requirement(self):
        case = WireCase(**{**CASES[1].model_dump(), "instructions_changed": True,
                           "independently_verified": True})
        result = evaluate(case)
        self.assertEqual(result.outcome, Outcome.RESTART_REVIEW)
        self.assertEqual([f.code for f in result.findings if f.triggered], ["W01", "W02"])

    def test_missing_current_edition_must_not_reactivate_the_old_limit(self):
        with patch("handbook.EDITIONS", EDITIONS[:1]), self.assertRaises(PolicyUnavailable):
            evaluate(CASES[1])

    def test_same_wire_either_side_of_cutover(self):
        current = CASES[1]
        old = WireCase(**{**current.model_dump(), "review_date": date(2026, 11, 30)})
        self.assertEqual(evaluate(old).outcome, Outcome.STANDARD_REVIEW)
        self.assertEqual(evaluate(current).outcome, Outcome.SECOND_REVIEW)
        self.assertEqual(evaluate(old).policy_version, 1)
        self.assertEqual(evaluate(current).policy_version, 2)
