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
    seen = set()
    if (result.status == "matched") != bool(result.matches):
        raise PolicyUnavailable("Missing or unexpected search evidence")
    for match in result.matches:
        code = match.clause.code
        if (code in seen or code not in applicable or match.source != review.sources[code]
                or match.clause != originals.get(code)):
            raise PolicyUnavailable("Search and review citations disagree")
        seen.add(code)
        items.append(SupportedFinding(match, applicable[code]))
    return Evidence(review, result, tuple(items))


def briefing(report: Evidence) -> dict:
    """Compose a dated explanation from checked findings and verbatim excerpts."""
    review = report.review
    citations = []
    lines = []
    for item in report.items:
        clause = item.match.clause
        label = f"v{review.policy_version}/{clause.code}"
        lines.append(f"{item.finding.reason} [{label}]")
        citations.append(dict(label=label, source=item.match.source, text=clause.text,
                              effective=review.policy_effective, triggered=item.finding.triggered))
    return dict(mode="deterministic offline", status=report.result.status,
                case_id=review.case_id, as_of=review.review_date, amount=str(review.amount),
                currency=review.currency, citations=citations,
                answer=" ".join(lines) + " This is not an approval." if lines else
                "No supporting clause found in the fictional CAD handbook.")
