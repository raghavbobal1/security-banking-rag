import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from handbook import effective_on, load_editions, parse

SOURCE = (Path(__file__).resolve().parents[1] / "policies/wire-v1.md").read_text()


class HandbookTests(unittest.TestCase):
    def test_cutover(self):
        self.assertIsNone(effective_on(date(2025, 12, 31)))
        old = effective_on(date(2026, 11, 30))
        new = effective_on(date(2026, 12, 1))
        self.assertEqual((old.version, new.version), (1, 2))
        self.assertIn("15,000.00", old.clauses[0].text)
        self.assertIn("10,000.00", new.clauses[0].text)
        self.assertEqual(old.clauses[1:], new.clauses[1:])

    def test_reject_damaged_sources(self):
        for source in (SOURCE.replace("W03", "W02"), SOURCE.replace("01-01", "13-01"),
                       SOURCE.split("## W03")[0], SOURCE + "\n## W04 | Empty\n"):
            with self.subTest(source=source), self.assertRaises(ValueError):
                parse(source)

    def test_reject_conflicting_editions(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            with self.assertRaises(ValueError):
                load_editions(root)
            (root / "a.md").write_text(SOURCE)
            for other in (SOURCE.replace("v1", "v2"), SOURCE.replace("01-01", "02-01")):
                (root / "b.md").write_text(other)
                with self.assertRaises(ValueError):
                    load_editions(root)
