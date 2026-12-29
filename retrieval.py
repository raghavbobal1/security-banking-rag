"""Offline lexical retrieval over a single, already selected handbook edition."""

import re
import unicodedata
from collections import Counter

from pydantic import BaseModel, ConfigDict

from handbook import Clause, Edition


class Match(BaseModel):
    model_config = ConfigDict(frozen=True)

    clause: Clause
    score: int
    matched_terms: tuple[str, ...]
    source: str


# Normalize a small reviewed vocabulary. Numbers in a question are scenario
# inputs, never evidence of which edition or threshold applies.
ALIASES = {
    "threshold": "second", "cutoff": "second", "limit": "second",
    "dual": "second", "two": "second", "2nd": "second", "additional": "second",
    "reviewers": "reviewer", "approver": "reviewer", "maker": "creator",
    "self": "creator", "own": "creator", "created": "creator",
    "changed": "change", "changes": "change", "updated": "change",
    "instruction": "instructions", "recipient": "beneficiary",
    "verification": "verify", "confirm": "verify", "restart": "restarting",
    "prior": "earlier", "previous": "earlier", "duty": "duties",
}
GENERIC = set("""
a an and any as act before cad can cannot do does for how i in is it its more new of
on or policy regardless requires review the through to what when wire wires with
""".split())


def terms(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).casefold())
    return {ALIASES.get(w, w) for w in words if not w.isdecimal() and w not in GENERIC}


def rank(edition: Edition, query: str) -> tuple[Match, ...]:
    """Reward distinctive terms and title hits. Scores are points, not probabilities."""
    wanted = terms(query)
    docs = []
    frequency = Counter()
    for clause in edition.clauses:
        title = terms(clause.title)
        vocabulary = title | terms(clause.text) | {clause.code.lower()}
        frequency.update(vocabulary)
        docs.append((clause, title, vocabulary))

    matches = []
    for clause, title, vocabulary in docs:
        hits = wanted & vocabulary
        if not any(frequency[word] == 1 for word in hits):
            continue  # e.g. "reviewer" alone cannot distinguish W01 from W03
        score = sum(1 + (frequency[w] == 1) + (w in title) for w in hits)
        if clause.code.lower() in hits:
            score += 20
        matches.append(Match(
            clause=clause, score=score, matched_terms=tuple(sorted(hits)),
            source=f"/api/policies/{edition.version}/{clause.code}",
        ))
    return tuple(sorted(matches, key=lambda match: (-match.score, match.clause.code)))
