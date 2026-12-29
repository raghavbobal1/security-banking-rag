"""Join search hits to existing checks without feeding queries into decisions."""

from dataclasses import dataclass
from datetime import date

from cases import WireCase
from controls import Finding, PolicyUnavailable, Review, evaluate
from handbook import effective_on
from retrieval import Match, SearchResult, search


@dataclass(frozen=True)
class SupportedFinding:
    match: Match
    finding: Finding


@dataclass(frozen=True)
class Evidence:
    review: Review
    result: SearchResult
    items: tuple[SupportedFinding, ...]


def explain(case: WireCase, day: date, question: str) -> Evidence:
    """Evaluate a dated copy first. Only verified hits can explain a finding."""
    dated = WireCase.model_validate({**case.model_dump(), "review_date": day})
    review = evaluate(dated)
    result = search(question, day)
    if (result.as_of, result.version, result.effective) != (
        review.review_date, review.policy_version, review.policy_effective
    ):
        raise PolicyUnavailable("Search and review dates disagree")

    edition = effective_on(day)
    if edition is None or edition.version != result.version:
        raise PolicyUnavailable("Missing source edition")
    originals = {c.code: c for c in edition.clauses}
    applicable = {f.code: f for f in review.findings}
    items = []
    for match in result.matches:
        code = match.clause.code
        if code in applicable:
            if match.source != review.sources[code] or match.clause != originals.get(code):
                raise PolicyUnavailable("Search and review citations disagree")
            items.append(SupportedFinding(match, applicable[code]))
    return Evidence(review, result, tuple(items))
