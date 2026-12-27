import unittest

from pydantic import ValidationError

from cases import WireCase


class WireTests(unittest.TestCase):
    def test_reject_invalid_payment_data(self):
        for edits in ({"amount": "0"}, {"amount": "-1"}, {"amount": "9.999"},
                      {"amount": "NaN"}, {"currency": "USD"}, {"approve": True}):
            data = {"case_id": "WIRE-001", "purpose": "Sample", "amount": "5.00"}
            with self.subTest(edits=edits), self.assertRaises(ValidationError):
                WireCase(**(data | edits))
