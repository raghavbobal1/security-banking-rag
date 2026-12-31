"""Public read-only simulator. All records and policies are fictional."""

from datetime import date

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from build_dashboard import render_dashboard
from cases import CASES, WireCase
from controls import PolicyUnavailable, Review, evaluate
from evidence import briefing, explain
from handbook import EDITIONS, Clause, Edition, effective_on
from retrieval import MAX_QUERY, NoEdition, SearchResult, search
from narration import Budget, narrate
from viewer import render, render_search

app = FastAPI(
    title="Policy Desk",
    description="Explore fictional wire reviews. No bank connection or payment execution.",
    version="0.1.0",
)


lookup_budget = Budget(120)


@app.middleware("http")
async def limit_lookups(request: Request, call_next):
    if request.url.path.rstrip("/") in {"/api/explanation", "/api/policies/search", "/evidence"}:
        if not lookup_budget.take():
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "Search busy. Retry in one minute."},
                                status_code=429, headers={"Retry-After": "60"})
    return await call_next(request)


@app.get("/desk", response_class=HTMLResponse, include_in_schema=False)
def desk():
    """Use the offline checks, with a return path to the server's policy search."""
    try:
        return render_dashboard(server_links=True)
    except (PolicyUnavailable, ValueError) as exc:
        raise HTTPException(503, "Cannot verify simulator policies.") from exc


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


def simulate(case: WireCase, amount: str | None) -> Review:
    if amount is not None:
        try:
            case = case.with_amount(amount)
        except ValidationError as exc:
            raise HTTPException(
                422, "Enter CAD 0.01 to 9,999,999,999.99 with at most two decimal places."
            ) from exc
    try:
        return evaluate(case)
    except PolicyUnavailable as exc:
        raise HTTPException(503, "Review unavailable. Check the policy edition.") from exc


@app.get("/api/cases/{case_id}/review")
def review_case(case_id: str, request: Request, amount: str | None = None) -> Review:
    """Simulate a single CAD amount override. Never persist or approve a wire."""
    query = request.query_params
    if set(query) - {"amount"} or len(query.getlist("amount")) > 1:
        raise HTTPException(422, "Only a single amount override is supported.")
    return simulate(case_detail(case_id), amount)


@app.get("/api/policies")
def policy_on(as_of: date) -> Edition:
    """Use the review date rather than the host clock to select evidence."""
    edition = effective_on(as_of)
    if edition is None:
        raise HTTPException(404, "No policy in force on this date")
    return edition


@app.get("/api/policies/search")
def policy_search(request: Request, as_of: date,
                  q: str = Query(min_length=1, max_length=MAX_QUERY),
                  limit: int = Query(default=3, ge=1, le=3)) -> SearchResult:
    """Look up fictional CAD rules. No payment calculation or model call."""
    params = request.query_params
    if set(params) - {"as_of", "q", "limit"} or any(len(params.getlist(k)) > 1 for k in params):
        raise HTTPException(422, "Use one question, date and optional result limit.")
    try:
        return search(q, as_of, limit)
    except NoEdition as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/policies/{version}/{code}")
def source_clause(version: int, code: str) -> Clause:
    """Resolve a citation without silently falling forward to the latest version."""
    for edition in EDITIONS:
        if edition.version == version:
            for clause in edition.clauses:
                if clause.code == code:
                    return clause
    raise HTTPException(404, "Unknown policy citation")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def preview(request: Request, case_id: str = "WIRE-101", amount: str | None = None):
    """Evaluate a disposable copy of a demo case on each page load."""
    case = case_detail(case_id)
    try:
        query = request.query_params
        if len(query.getlist("case_id")) > 1 or len(query.getlist("amount")) > 1:
            raise HTTPException(422, "Select one case and enter a single amount.")
        result = simulate(case, amount)
    except HTTPException as exc:
        return HTMLResponse(render(case, error=exc.detail), status_code=exc.status_code)
    return render(case, result, policy_on(case.review_date))


def get_evidence(request, case_id, as_of, q, amount):
    params = request.query_params
    if set(params) - {"case_id", "as_of", "q", "amount"} or any(
        len(params.getlist(k)) > 1 for k in params
    ):
        raise HTTPException(422, "Select one case, date, question and optional amount.")
    case = case_detail(case_id)
    policy_on(as_of)
    try:
        if amount is not None:
            case = case.with_amount(amount)
        report = explain(case, as_of, q)
    except (PolicyUnavailable, NoEdition) as exc:
        raise HTTPException(503, "Cannot verify the supporting evidence.") from exc
    except ValueError as exc:
        raise HTTPException(422, "Check the amount and enter a policy question.") from exc
    return case, report


@app.get("/evidence", response_class=HTMLResponse, include_in_schema=False)
def evidence_page(request: Request, case_id: str, as_of: date,
                  q: str = Query(min_length=1, max_length=MAX_QUERY), amount: str | None = None):
    case, report = get_evidence(request, case_id, as_of, q, amount)
    return render_search(case, q, report)


@app.get("/api/explanation")
async def explanation(request: Request, case_id: str, as_of: date,
                q: str = Query(min_length=1, max_length=MAX_QUERY), amount: str | None = None):
    """Explain only matched controls. The review endpoint owns the decision."""
    _, report = get_evidence(request, case_id, as_of, q, amount)
    return await narrate(report, briefing(report))
