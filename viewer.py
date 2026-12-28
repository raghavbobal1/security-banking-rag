"""Server-rendered review preview. Works without JavaScript or third-party assets."""

from html import escape
from pathlib import Path

from cases import CASES, WireCase
from controls import Review
from handbook import Edition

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
        <a href="/api/cases/{case.case_id}/review?amount={amount}">View result as JSON</a>"""

    return f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Policy Desk | {case.case_id}</title>
<style>{CSS}</style></head>
<body><main>
<header class="row"><h1>Policy Desk</h1><small>Fictional wire simulator</small></header>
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
