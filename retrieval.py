"""Offline lexical retrieval over a single, already selected handbook edition."""

import re
import unicodedata
from collections import Counter
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from handbook import Clause, Edition, effective_on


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


# Conservative scope for a three-clause corpus. A partially familiar phrase
# (e.g. "USD second reviewer cutoff") must not silently become a CAD query.
CONTEXT = set("""
about above acting after allowed am amount amounts another apply approval approve
approved are at authorized be below both by canadian case check checks could day
did different dollar dollars earlier effective equal exactly extra find from get
has have if invalidate invalidated maker me minimum must my need needed needs no
not now old one only our over payment payments person please require required
rule rules same send should show someone still supplier than that their this
under verification was we were which who why will would you your
""".split())
MAX_QUERY = 180


class SearchResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    version: int
    effective: date
    as_of: date
    matches: tuple[Match, ...]
    status: Literal["matched", "unsupported", "no_match"]


class NoEdition(LookupError):
    """No handbook edition covers this date."""


def search(query: str, as_of: date, limit: int = 3) -> SearchResult:
    """Return only in-scope excerpts. Never infer a policy from another edition."""
    if not query.strip() or len(query) > MAX_QUERY or not 1 <= limit <= 3:
        raise ValueError("Enter a question of 1 to 180 characters and request 1 to 3 results.")
    edition = effective_on(as_of)
    if edition is None:
        raise NoEdition("No policy in force on this date")
    normalized = unicodedata.normalize("NFKC", query).casefold().replace("c$", "cad ")
    normalized = re.sub(r"\b([0-9]+)k\b", r"\1", normalized)
    vocabulary = set(CONTEXT)
    for clause in edition.clauses:
        vocabulary.update(terms(f"{clause.code} {clause.title} {clause.text}"))

    matches = ()
    status = "unsupported"
    # The index is English-only. Dropping letters outside its alphabet can
    # turn an unsupported currency question into a plausible CAD match.
    unknown_script = any(not c.isascii() and unicodedata.category(c)[0] in "LMNC"
                         for c in normalized)
    if (not unknown_script and not terms(normalized) - vocabulary
            and not any(unicodedata.category(c) == "Sc" for c in normalized)):
        matches = rank(edition, normalized)[:limit]
        status = "matched" if matches else "no_match"
    return SearchResult(version=edition.version, effective=edition.effective, as_of=as_of,
                        matches=matches, status=status)
