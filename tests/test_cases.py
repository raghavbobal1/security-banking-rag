import unittest

from pydantic import ValidationError

from cases import CASES, WireCase


class WireTests(unittest.TestCase):
    def test_reject_invalid_payment_data(self):
        for edits in ({"amount": "0"}, {"amount": "-1"}, {"amount": "9.999"},
                      {"amount": "NaN"}, {"currency": "USD"}, {"approve": True}):
            data = {"case_id": "WIRE-001", "purpose": "Sample", "amount": "5.00"}
            with self.subTest(edits=edits), self.assertRaises(ValidationError):
                WireCase(**(data | edits))

    def test_edits_preserve_the_sample_and_cent_precision(self):
        original = CASES[0]
        for value, expected in (("0.01", "0.01"), ("9,999.9", "9999.90"),
                                ("10000", "10000.00"), ("10,000.00", "10000.00"),
                                ("9,999,999,999.99", "9999999999.99")):
            with self.subTest(value=value):
                edited = original.with_amount(value)
                self.assertEqual(edited.model_dump(mode="json")["amount"], expected)
                self.assertEqual(edited.case_id, original.case_id)
                self.assertEqual(str(original.amount), "9999.00")

    def test_no_rounding_or_ambiguous_amount_syntax(self):
        for value in ("9,99", "10,000,00", "1e4", "0.00", "9999.999", "10000.001",
                      "10,000,000,000", "10000\n", "Infinity", True, 9999.99):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                CASES[0].with_amount(value)

    def test_reviewer_ids_must_be_canonical(self):
        for reviewer in ("", "Maker-01", "maker-01 ", "maker-01\n"):
            with self.subTest(reviewer=reviewer), self.assertRaises(ValidationError):
                WireCase(**{**CASES[0].model_dump(), "reviewer": reviewer})

    def test_control_flags_must_be_booleans(self):
        for flag in ("instructions_changed", "independently_verified"):
            for value in ("1", "false", 1, None):
                with self.subTest(flag=flag, value=value), self.assertRaises(ValidationError):
                    WireCase(**{**CASES[0].model_dump(), flag: value})

    def test_verification_requires_an_instruction_change(self):
        with self.assertRaises(ValidationError):
            WireCase(**{**CASES[0].model_dump(), "independently_verified": True})
