"""Public read-only simulator. All records and policies are fictional."""

from datetime import date

from fastapi import FastAPI, HTTPException

from cases import CASES, WireCase
from handbook import EDITIONS, Clause, Edition, effective_on

app = FastAPI(
    title="Policy Desk",
    description="Explore fictional wire reviews. No bank connection or payment execution.",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "simulation"}


@app.get("/api/cases")
def cases() -> tuple[WireCase, ...]:
    return CASES


@app.get("/api/cases/{case_id}")
def case_detail(case_id: str) -> WireCase:
    for case in CASES:
        if case.case_id == case_id:
            return case
    raise HTTPException(404, "Unknown demo wire")


@app.get("/api/policies")
def policy_on(as_of: date) -> Edition:
    """Use the review date rather than the host clock to select evidence."""
    edition = effective_on(as_of)
    if edition is None:
        raise HTTPException(404, "No policy in force on this date")
    return edition


@app.get("/api/policies/{version}/{code}")
def source_clause(version: int, code: str) -> Clause:
    """Resolve a citation without silently falling forward to the latest version."""
    for edition in EDITIONS:
        if edition.version == version:
            for clause in edition.clauses:
                if clause.code == code:
                    return clause
    raise HTTPException(404, "Unknown policy citation")
