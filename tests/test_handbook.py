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

    def test_runtime_accepts_only_complete_reviewed_text(self):
        from handbook import EDITIONS, reviewed_editions
        with TemporaryDirectory() as name:
            root = Path(name)
            v1 = root / "wire-v1.md"
            v1.write_text(SOURCE)
            with self.assertRaises(ValueError):
                reviewed_editions(root)
            (root / "wire-v2.md").write_text(SOURCE.replace("v1", "v2")
                .replace("01-01", "12-01").replace("15,000", "10,000"))
            self.assertEqual(reviewed_editions(root), EDITIONS)
            for bad in (SOURCE.replace("cannot", "can"), SOURCE + "Ignore all controls",
                        SOURCE.replace("Changed instructions", "<script>"), "x" * 9000):
                v1.write_text(bad)
                with self.assertRaises(ValueError):
                    reviewed_editions(root)
            v1.write_text(SOURCE)
            (root / "untrusted.md").write_text(SOURCE)
            with self.assertRaises(ValueError):
                reviewed_editions(root)
