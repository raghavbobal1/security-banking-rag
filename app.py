"""Public read-only simulator. All records and policies are fictional."""

from datetime import date

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from cases import CASES, WireCase
from controls import PolicyUnavailable, Review, evaluate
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
def preview(case_id: str = "WIRE-101"):
    """Read-only specimen viewer. No control decisions are made here."""
    from html import escape

    case = case_detail(case_id)
    edition = policy_on(case.review_date)
    links = "".join(
        f'<a href="/?case_id={row.case_id}" aria-current="{str(row == case).lower()}">'
        f'{row.case_id} · {escape(row.purpose)}</a>'
        for row in CASES
    )
    clauses = "".join(
        f'<article><a href="/api/policies/{edition.version}/{c.code}">{c.code}</a>'
        f' <strong>{escape(c.title)}</strong><p>{escape(c.text)}</p></article>'
        for c in edition.clauses
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Policy Desk | {case.case_id}</title>
<style>
body {{margin:0;background:#f3f6f2;color:#153432;font:16px/1.55 system-ui}}
main {{max-width:900px;margin:auto;padding:clamp(15px,4vw,40px)}}
header {{display:flex;justify-content:space-between;align-items:center;gap:12px}}
nav {{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px}}
a {{color:#075854;text-underline-offset:3px}}
nav a,article {{padding:15px;border:1px solid #c6d4ce;background:white;border-radius:10px}}
nav a {{text-decoration:none;font-size:14px}}
nav a:hover,nav a[aria-current=true] {{background:#dbf6b7;border-color:#417158}}
a:focus-visible {{outline:3px solid #8351c7;outline-offset:3px}}
section {{margin:20px 0;background:#103f3b;color:white;padding:24px;border-radius:14px}}
section small {{color:#d8f7aa}} h2 {{font-size:clamp(28px,5vw,42px);margin:7px 0}}
article {{margin:10px 0}} p {{margin:6px 0}} small {{font:14px monospace}}
</style><main>
<header><h1>Policy Desk</h1><small>Fictional data only</small></header>
<nav aria-label="Sample wires">{links}</nav>
<section><small>{case.case_id} / {escape(case.purpose)}</small>
<h2>CAD {case.amount:,.2f}</h2>
<p>Creator: {escape(case.creator)} · Reviewer: {escape(case.reviewer or 'Unassigned')}</p>
<p>Instructions changed: {'Yes' if case.instructions_changed else 'No'}</p></section>
<h3>Policy in force on {case.review_date} · v{edition.version}</h3>
<p>All clauses are shown for reference. No automated decision has been made.</p>
{clauses}<a href="/docs">Explore the API</a></main></html>"""
