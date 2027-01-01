"""Export a self-contained wire simulator using the Python engine as the source of rules."""

import argparse
import json
from decimal import Decimal
from itertools import product
from pathlib import Path

from cases import CASES, WireCase
from controls import LIMITS, evaluate, rules_on
from handbook import EDITIONS
from retrieval import ALIASES, CONTEXT, GENERIC, MAX_QUERY, terms

BASE = Path(__file__).parent / "dashboard"


def export_edition(edition):
    _, threshold = rules_on(edition.effective)
    routes = {}
    for high, changed, conflict in product((False, True), repeat=3):
        amount = threshold if high else threshold - Decimal("0.01")
        wire = WireCase(case_id="WIRE-900", purpose="Rule export", amount=amount,
                        review_date=edition.effective, instructions_changed=changed,
                        reviewer="maker-01" if conflict else None)
        review = evaluate(wire)
        flags = {f.code: f.triggered for f in review.findings}
        if flags != {"W01": high, "W02": changed, "W03": conflict}:
            raise ValueError("Unsupported control combination")
        key = "".join(str(int(value)) for value in (high, changed, conflict))
        routes[key] = review.outcome.value
    return {**edition.model_dump(mode="json"), "limit": int(threshold * 100), "routes": routes}


def search_index(edition):
    """Compile the server's small lexical index into a portable score table."""
    vocab = {c.code: terms(f"{c.code} {c.title} {c.text}") for c in edition.clauses}
    documents = []
    for clause in edition.clauses:
        code = clause.code
        others = set().union(*(words for key, words in vocab.items() if key != code))
        distinct = vocab[code] - others
        title = terms(clause.title)
        weights = {w: 1 + (w in distinct) + (w in title) + 20 * (w == code.lower())
                   for w in sorted(vocab[code])}
        documents.append(dict(code=code, distinct=sorted(distinct), weights=weights))
    return dict(effective=edition.effective.isoformat(), documents=documents,
                vocabulary=sorted(CONTEXT.union(*vocab.values())))


def payload():
    if [(e.version, e.effective) for e in EDITIONS] != sorted((v, d) for v, (d, _) in LIMITS.items()):
        raise ValueError("Incomplete or unsupported policy history")
    if any(case.independently_verified for case in CASES):
        raise ValueError("Verified instructions require a separate replay state")
    return {"search": {"aliases": ALIASES, "generic": sorted(GENERIC), "maxQuery": MAX_QUERY,
                       "editions": {str(e.version): search_index(e) for e in EDITIONS}},
            "cases": [case.model_dump(mode="json") for case in CASES],
            "editions": [export_edition(edition) for edition in EDITIONS]}


def render_dashboard(*, server_links: bool = False):
    page = (BASE / "index.html").read_text(encoding="utf8")
    link = '<a id="server" href="/">Original wire and policy search ↗</a>' if server_links else ""
    page = page.replace("{{server_link}}", link)
    data = json.dumps(payload(), ensure_ascii=True, sort_keys=True).replace("<", "\\u003c")
    for name in ("desk.css", "review.js", "lookup.js", "desk.js"):
        page = page.replace("{{" + name + "}}", (BASE / name).read_text(encoding="utf8"))
    return page.replace("{{snapshot}}", data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    destination = parser.parse_args().output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_dashboard(), encoding="utf8")
