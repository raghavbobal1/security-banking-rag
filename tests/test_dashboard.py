"""Check the offline JavaScript decision path against the FastAPI rules."""

import json
import shutil
import subprocess
from datetime import date
from decimal import Decimal
from itertools import product
from unittest import TestCase, skipUnless

from unittest.mock import patch

from build_dashboard import BASE, EDITIONS, payload, render_dashboard
from cases import WireCase
from controls import evaluate


class DashboardTests(TestCase):
    def test_export_is_reproducible_and_self_contained(self):
        page = render_dashboard()
        self.assertEqual(page, render_dashboard())
        for token in ["{{", "src=", "fetch(", "https://", "http://"]:
            self.assertNotIn(token, page)
        self.assertIn("Offline simulator", page)
        self.assertIn("No approvals or transfers", page)

    def test_incomplete_history_prevents_stale_export(self):
        with patch("build_dashboard.EDITIONS", EDITIONS[:1]), self.assertRaises(ValueError):
            payload()

    def test_exported_routes(self):
        for edition in payload()["editions"]:
            self.assertEqual(len(edition["routes"]), 8)
            self.assertEqual(edition["routes"]["111"], "Block self-review")
            self.assertEqual(edition["routes"]["010"], "Verify changed instructions")

    @skipUnless(shutil.which("node"), "Install Node 20+ to run JavaScript parity checks")
    def test_browser_checks_match_python_in_cents(self):
        examples = []
        expected = []
        for day, amount, changed, conflict in product(
            ["2026-11-30", "2026-12-01"],
            ["0.01", "9,999", "9999.99", "10,000.00", "10000.01", "14999.99",
             "15000", "15000.01", "9,999,999,999.99"],
            [False, True], [False, True],
        ):
            examples.append(dict(date=day, amount=amount, changed=changed, conflict=conflict))
            case = WireCase(case_id="WIRE-901", purpose="Parity", amount=amount,
                            review_date=date.fromisoformat(day), instructions_changed=changed,
                            reviewer="maker-01" if conflict else None)
            review = evaluate(case)
            expected.append([int(review.amount * Decimal(100)), review.policy_version,
                             review.outcome.value, [f.triggered for f in review.findings]])
        js = (BASE / "review.js").read_text(encoding="utf8") + """
const {editions,examples} = JSON.parse(require("fs").readFileSync(0, "utf8"))
for (const value of ["-1","1.999","0","00.00","1e4","10,00","10000000000",""]) {
  if (cents(value) !== null) throw Error("Invalid amount accepted")
}
const assert = require("node:assert/strict")
const sample = {...examples[0], amount:1000000}
for (const date of ["2025-12-31","2026-02-29","2026-13-01"]) {
  assert.throws(() => check(editions,{...sample,date}))
}
assert.throws(() => check(editions.map(e=>({...e,clauses:[]})),sample))
assert.throws(() => check(editions.map(e=>({...e,routes:{}})),sample))
const results = examples.map(e => {
  const r = check(editions,{...e,amount:cents(e.amount)})
  return [r.amount,r.version,r.outcome,r.findings.map(f=>f.triggered)]
})
console.log(JSON.stringify(results))
"""
        result = subprocess.run(["node", "-e", js], check=True, capture_output=True,
                                input=json.dumps({**payload(), "examples": examples}),
                                text=True, timeout=10)
        self.assertEqual(json.loads(result.stdout), expected)

    @skipUnless(shutil.which("node"), "Install Node 20+ to run lookup parity checks")
    def test_browser_ranking_matches_dated_server_results(self):
        from evaluate_search import DATES, EXAMPLES
        from retrieval import search

        examples = []
        for day, version in DATES:
            for question, codes in EXAMPLES:
                hits = search(question, day).matches
                self.assertEqual(tuple(h.clause.code for h in hits), codes)
                examples.append(dict(day=day.isoformat(), version=version, question=question,
                                     expected=[dict(code=h.clause.code, score=h.score) for h in hits]))
        js = "\n".join((BASE / name).read_text() for name in ("review.js", "lookup.js")) + """
const assert = require("node:assert/strict")
const {editions, search, examples} = JSON.parse(require("fs").readFileSync(0, "utf8"))
for (const {day,version,question,expected} of examples) {
  const wire = check(editions, {date:day,amount:1000000,changed:false,conflict:false})
  const before = JSON.stringify(wire)
  const result = lookup(search,wire,question)
  assert.equal(wire.version,version)
  assert.deepEqual(result.hits,expected,question)
  assert.equal(JSON.stringify(wire),before)
}
const wire = check(editions, {date:'2026-12-01',amount:1000000,changed:false,conflict:false})
for (const [question,status] of [
  ['approve this wire','read_only'], ['WIRE-104 cutoff','case_reference'],
  ['<script>threshold</script>','unsupported'], ['x'.repeat(181),'invalid'],
  ['Reviewer','no_match'], ['USD cutoff','unsupported']
]) assert.deepEqual(lookup(search,wire,question),{status,hits:[]})
wire.findings.pop()
assert.deepEqual(lookup(search,wire,'W01'),{status:'missing',hits:[]})
"""
        subprocess.run(["node", "-e", js], text=True, check=True,
                       input=json.dumps({**payload(), "examples": examples}))
