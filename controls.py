"""Deterministic checks against the simulator's fictional wire handbook."""

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, computed_field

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
    expected = max((version for version, (since, _) in LIMITS.items() if since <= day),
                   default=None)
    if (edition.version != expected or start != edition.effective
            or evidence.get("W01") != wording or not {"W02", "W03"} <= evidence.keys()):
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


def check_instructions(case: WireCase) -> Finding:
    if not case.instructions_changed:
        reason = "No change to beneficiary instructions was reported."
    elif case.independently_verified:
        reason = (
            "The new instructions were independently verified. "
            "Discard any earlier review and restart with the verified instructions."
        )
    else:
        reason = (
            "Beneficiary instructions changed. Discard any earlier review and "
            "independently verify the change through a registered channel before restarting."
        )
    return Finding(code="W02", triggered=case.instructions_changed, reason=reason)


def check_reviewer(case: WireCase) -> Finding:
    conflict = case.creator == case.reviewer
    if conflict:
        reason = "The creator is also the reviewer. Block self-review and reassign the case."
    elif case.reviewer is None:
        reason = "No reviewer is assigned. There is no identity conflict to check yet."
    else:
        reason = "The reviewer and creator have different IDs."
    return Finding(code="W03", triggered=conflict, reason=reason)


class Outcome(StrEnum):
    BLOCK_SELF_REVIEW = "Block self-review"
    VERIFY_INSTRUCTIONS = "Verify changed instructions"
    RESTART_REVIEW = "Restart review"
    SECOND_REVIEW = "Second reviewer required"
    STANDARD_REVIEW = "Standard review"


class Review(BaseModel):
    """The immediate next step plus every applicable control, never an approval."""

    model_config = ConfigDict(frozen=True)

    case_id: str
    amount: Decimal
    currency: Literal["CAD"] = "CAD"
    review_date: date
    policy_version: int
    policy_effective: date
    threshold: Decimal
    outcome: Outcome
    findings: tuple[Finding, ...]

    @computed_field
    @property
    def sources(self) -> dict[str, str]:
        return {f.code: f"/api/policies/{self.policy_version}/{f.code}" for f in self.findings}


def evaluate(case: WireCase) -> Review:
    edition, limit = rules_on(case.review_date)
    amount = check_amount(case, limit)
    instructions = check_instructions(case)
    reviewer = check_reviewer(case)

    # Pick one next step for the queue without discarding concurrent findings.
    if reviewer.triggered:
        outcome = Outcome.BLOCK_SELF_REVIEW
    elif instructions.triggered:
        outcome = (Outcome.RESTART_REVIEW if case.independently_verified
                   else Outcome.VERIFY_INSTRUCTIONS)
    elif amount.triggered:
        outcome = Outcome.SECOND_REVIEW
    else:
        outcome = Outcome.STANDARD_REVIEW

    return Review(
        case_id=case.case_id,
        amount=case.amount,
        review_date=case.review_date,
        policy_version=edition.version,
        policy_effective=edition.effective,
        threshold=limit,
        outcome=outcome,
        findings=(amount, instructions, reviewer),
    )
