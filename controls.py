"""Deterministic checks against the simulator's fictional wire handbook."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict

from cases import WireCase
from handbook import Edition, effective_on

# A new policy edition needs an explicit code review. Retrieved documents and
# generated text have no authority to change these limits.
LIMITS = {
    1: (date(2026, 1, 1), Decimal("15000.00")),
    2: (date(2026, 12, 1), Decimal("10000.00")),
}


class PolicyUnavailable(ValueError):
    """No matching rule set and evidence for the requested day."""


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: Literal["W01", "W02", "W03"]
    triggered: bool
    reason: str


def rules_on(day: date) -> tuple[Edition, Decimal]:
    edition = effective_on(day)
    if edition is None or edition.version not in LIMITS:
        raise PolicyUnavailable("No supported policy on this review date")
    start, limit = LIMITS[edition.version]
    wording = f"A wire of CAD {limit:,.2f} or more requires a second authorized reviewer."
    evidence = {c.code: c.text for c in edition.clauses}
    if start != edition.effective or evidence.get("W01") != wording:
        raise PolicyUnavailable("Review rule and handbook disagree")
    return edition, limit


def check_amount(case: WireCase, limit: Decimal) -> Finding:
    required = case.amount >= limit
    relation = "meets or exceeds" if required else "is below"
    action = "A second authorized reviewer is required." if required else (
        "The amount alone does not require a second reviewer."
    )
    return Finding(
        code="W01",
        triggered=required,
        reason=f"CAD {case.amount:,.2f} {relation} the CAD {limit:,.2f} threshold. {action}",
    )
