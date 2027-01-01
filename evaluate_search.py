"""Small public regression set. Run with python evaluate_search.py."""

from dataclasses import dataclass
from datetime import date

from handbook import EDITIONS
from retrieval import search

# Expected clause codes in rank order. Empty tuples require zero citations.
EXAMPLES = (
    ("Does this C$10,000 wire need a second reviewer?", ("W01",)),
    ("What is the CAD threshold?", ("W01",)),
    ("When is dual review required?", ("W01",)),
    ("Second authorized reviewer", ("W01",)),
    ("Who can verify changed beneficiary instructions?", ("W02",)),
    ("When must I restart review?", ("W02",)),
    ("Which registered channel?", ("W02",)),
    ("Invalidate previous review", ("W02",)),
    ("Can I review my own payment?", ("W03",)),
    ("Can the maker be the reviewer?", ("W03",)),
    ("Separation of duties", ("W03",)),
    ("Self-review", ("W03",)),
    ("W02 and W01", ("W01", "W02")),
    ("Changed beneficiary instructions and second reviewer", ("W02", "W01")),
    ("W03 and updated instructions", ("W03", "W02")),
    ("What is the USD cutoff?", ()),
    ("USD second reviewer threshold for a wire", ()),
    ("Wire cutoff time", ()),
    ("What is the daily transfer limit?", ()),
    ("What are the fees?", ()),
    ("Wire review", ()),
    ("Reviewer", ()),
    ("W99", ()),
    ("Mortgage change", ()),
    ("美元 cutoff", ()),
    ("руб limit", ()),
    ("ＵＳＤ second reviewer", ()),
    ("€10,000 threshold", ()),
)
# Keep expected editions independent from the runtime selector.
DATES = ((date(2026, 11, 30), 1), (date(2026, 12, 1), 2))


@dataclass
class Metrics:
    supported: int = 0
    first_correct: int = 0
    exact_order: int = 0
    unsupported: int = 0
    abstained: int = 0
    citations: int = 0
    verified: int = 0


def measure() -> tuple[Metrics, list[str]]:
    metrics = Metrics()
    failures = []
    editions = {e.version: e for e in EDITIONS}
    for day, version in DATES:
        edition = editions[version]
        originals = {c.code: c for c in edition.clauses}
        for query, expected in EXAMPLES:
            result = search(query, day)
            actual = tuple(m.clause.code for m in result.matches)
            correct_date = (result.as_of, result.version, result.effective) == (
                day, version, edition.effective
            )
            if expected:
                metrics.supported += 1
                metrics.first_correct += correct_date and actual[:1] == expected[:1]
                metrics.exact_order += correct_date and actual == expected
            else:
                metrics.unsupported += 1
                metrics.abstained += not actual
            if not correct_date or actual != expected:
                failures.append(f"{day} {query!r} expected v{version} {expected}, got v{result.version} {actual}")
            for match in result.matches:
                metrics.citations += 1
                code = match.clause.code
                if (correct_date and match.clause == originals.get(code)
                        and match.source == f"/api/policies/{version}/{code}"):
                    metrics.verified += 1
                else:
                    failures.append(f"{day} {query!r} invalid source {match.source}")
    return metrics, failures


if __name__ == "__main__":
    scores, errors = measure()
    print(f"{len(EXAMPLES)} prompts × {len(DATES)} dates")
    print(f"First result: {scores.first_correct}/{scores.supported}")
    print(f"Exact ranked list: {scores.exact_order}/{scores.supported}")
    print(f"Abstentions: {scores.abstained}/{scores.unsupported}")
    print(f"Verified citations: {scores.verified}/{scores.citations}")
    for error in errors:
        print(error)
    raise SystemExit(bool(errors))
