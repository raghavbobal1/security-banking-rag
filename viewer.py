"""Server-rendered review preview. Works without JavaScript or third-party assets."""

from html import escape
from pathlib import Path
from urllib.parse import urlencode

from cases import CASES, WireCase
from controls import Review
from evidence import Evidence
from handbook import EDITIONS, Edition
from retrieval import MAX_QUERY

CSS = Path(__file__).with_name("viewer.css").read_text(encoding="utf-8")


def evidence(result: Review, edition: Edition) -> str:
    clauses = {c.code: c for c in edition.clauses}
    cards = []
    for finding in sorted(result.findings, key=lambda f: not f.triggered):
        clause = clauses[finding.code]
        state = "Triggered" if finding.triggered else "Not triggered"
        flag_class = "flag trigger" if finding.triggered else "flag"
        cards.append(f"""
        <article>
          <div class="row">
            <h3>{escape(clause.title)}</h3><span class="{flag_class}">{state}</span>
          </div>
          <p>{escape(finding.reason)}</p>
          <details>
            <summary>Read policy {finding.code}</summary>
            <blockquote>{escape(clause.text)}</blockquote>
            <a href="{result.sources[finding.code]}">Source · v{edition.version} · {finding.code}</a>
          </details>
        </article>""")
    return "".join(cards)


def render(case: WireCase, result: Review | None = None, edition: Edition | None = None,
           *, error: str | None = None) -> str:
    links = "".join(
        f'<a href="/?case_id={row.case_id}" aria-current="{str(row == case).lower()}">'
        f'<small>{row.case_id}</small>{escape(row.purpose)}</a>'
        for row in CASES
    )
    reset = f"/?case_id={case.case_id}"
    amount = case.amount if result is None else result.amount
    if error:
        status = f'<p role="alert">{escape(error)} Reset to the sample or try again.</p>'
        checks = ""
        preset = ""
    else:
        assert result is not None and edition is not None
        status = f'<small>Next step</small><h2>{escape(result.outcome.value)}</h2>'
        preset = (f'<a href="{reset}&amp;amount={result.threshold}#review">'
                  f'Try CAD {result.threshold:,.2f}</a>')
        checks = f"""
        <div class="row"><h2>Review findings</h2>
          <small>Policy v{edition.version} · Effective {edition.effective}</small>
        </div>
        {evidence(result, edition)}
        <p><a href="/evidence?case_id={case.case_id}&amp;amount={amount}&amp;as_of={case.review_date}&amp;q=Second+reviewer">Search policy for this wire</a></p>
        <a href="/api/cases/{case.case_id}/review?amount={amount}">View result as JSON</a>"""

    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Policy Desk | {case.case_id}</title>
<style>{CSS}</style></head>
<body><main>
<header class="row"><h1>Policy Desk</h1><small>Fictional wire simulator</small></header>
<p><a href="/desk#{case.case_id}">Compare scenarios for the original wire</a></p>
<nav aria-label="Sample wires">{links}</nav>
<section id="review" tabindex="-1" aria-label="Simulated review">
  <div>
    <small>{case.case_id} · {escape(case.purpose)}</small>
    <h2>CAD {amount:,.2f}</h2>
    <form method="get" action="/#review">
      <input type="hidden" name="case_id" value="{case.case_id}">
      <label for="amount">Test amount (CAD)</label>
      <div class="edit">
        <input id="amount" name="amount" type="text" inputmode="decimal"
               required maxlength="16" value="{amount:.2f}">
        <button>Run checks</button>
      </div>
    </form>
    <div class="links">{preset}<a href="{reset}#review">Reset wire</a></div>
  </div>
  <div class="result">
    {status}
    <p>Creator: {escape(case.creator)} · Reviewer: {escape(case.reviewer or 'Unassigned')}</p>
    <p>Instructions changed: {'Yes' if case.instructions_changed else 'No'}</p>
    <p>Review date: {case.review_date}</p>
  </div>
</section>
{checks}
<footer class="row">Synthetic examples only. No payment can be approved or sent.
<a href="/docs">API docs</a></footer>
</main></body></html>"""


def render_search(case: WireCase, question: str, report: Evidence) -> str:
    """Show the selected wire separately from the excerpts returned for a query."""
    review = report.review
    day = review.review_date
    back = f"/?case_id={case.case_id}&amp;amount={case.amount}#review"
    examples = []
    for label, when, q in [
        ("Nov 30 · CAD 10,000", "2026-11-30", "Second reviewer"),
        ("Dec 1 · CAD 10,000", "2026-12-01", "Second reviewer"),
        ("Unsupported USD cutoff", "2026-12-01", "What is the USD cutoff?"),
    ]:
        url = urlencode(dict(case_id="WIRE-102", as_of=when, q=q))
        examples.append(f'<a href="/evidence?{escape(url)}#results">{label}</a>')

    cards = []
    for item in report.items:
        clause = item.match.clause
        state = "Triggered" if item.finding.triggered else "Not triggered"
        cards.append(f"""
        <article>
          <small>v{review.policy_version} / {clause.code} · Effective {review.policy_effective}</small>
          <h3>{escape(clause.title)} · {state}</h3>
          <p>{escape(item.finding.reason)}</p>
          <blockquote>{escape(clause.text)}</blockquote>
          <a href="{escape(item.match.source)}">Open {clause.code} source</a>
        </article>""")
    heading = escape(review.outcome.value)
    if not cards:
        heading = "No matching evidence"
        cards.append("""<article><h3>No supporting clause</h3>
          <p>This handbook only covers fictional CAD wire reviews. Try “second reviewer”,
          “changed instructions” or “self-review”. No citation is available for this search.</p>
          </article>""")

    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Policy search | Policy Desk</title><style>{CSS}</style></head>
<body><main class="lookup">
<header class="row"><h1>Policy search</h1><a href="{back}">Back to wire</a></header>
<p>Offline keyword search · Fictional CAD policies only. Use sample details.</p>
<section aria-label="Search the handbook">
  <form action="/evidence#results" method="get">
    <input type="hidden" name="case_id" value="{case.case_id}">
    <input type="hidden" name="amount" value="{case.amount}">
    <label for="q">Question or clause code</label>
    <input id="q" name="q" type="search" value="{escape(question)}" required maxlength="{MAX_QUERY}">
    <label for="day">Review date</label>
    <input id="day" name="as_of" type="date" min="{EDITIONS[0].effective}" value="{day}" required>
    <button>Find evidence</button>
  </form>
  <div class="result">
    <small>{case.case_id} · CAD {case.amount:,.2f}</small>
    <h2>{heading}</h2>
    <p>Only the date and wire details affect the review. Searching leaves it unchanged.</p>
    <p>No payment is approved or sent.</p>
  </div>
</section>
<h2 id="results" tabindex="-1">Policy evidence · {day}</h2>
{''.join(cards)}
<footer><h2>Try the same wire on two dates</h2>
<p>These examples open WIRE-102, a fictional CAD 10,000 lease deposit.</p>
<div class="examples">{''.join(examples)}</div></footer>
</main></body></html>"""
