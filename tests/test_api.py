from unittest import IsolatedAsyncioTestCase

import httpx

from app import app


class ApiTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_simulation_only(self):
        response = await self.client.get("/health")
        self.assertEqual(response.json(), {"status": "ok", "mode": "simulation"})
        self.assertEqual((await self.client.post("/health")).status_code, 405)

    async def test_case_details_round_trip(self):
        rows = (await self.client.get("/api/cases")).json()
        by_id = {row["case_id"]: row for row in rows}
        self.assertEqual(len(rows), len(by_id))
        self.assertEqual(by_id["WIRE-101"]["amount"], "9999.00")
        self.assertEqual(by_id["WIRE-102"]["amount"], "10000.00")
        self.assertTrue(by_id["WIRE-103"]["instructions_changed"])
        self.assertEqual(by_id["WIRE-104"]["creator"], by_id["WIRE-104"]["reviewer"])
        for key, row in by_id.items():
            self.assertEqual(row["currency"], "CAD")
            self.assertEqual((await self.client.get("/api/cases/" + key)).json(), row)

    async def test_no_unknown_or_mutable_cases(self):
        self.assertEqual((await self.client.get("/api/cases/missing")).status_code, 404)
        self.assertEqual((await self.client.put("/api/cases/WIRE-101")).status_code, 405)

    async def test_open_cited_text_for_each_edition(self):
        for day, version in [("2026-11-30", 1), ("2026-12-01", 2)]:
            edition = (await self.client.get("/api/policies", params={"as_of": day})).json()
            self.assertEqual(edition["version"], version)
            for clause in edition["clauses"]:
                url = f"/api/policies/{version}/{clause['code']}"
                self.assertEqual((await self.client.get(url)).json(), clause)

    async def test_missing_evidence_never_uses_latest(self):
        for url, expected in [("?as_of=2025-10-11", 404), ("?as_of=bad", 422),
                              ("/99/W01", 404), ("/1/W99", 404)]:
            self.assertEqual((await self.client.get("/api/policies" + url)).status_code,
                             expected)

    async def test_preview_switches_case_and_links_source(self):
        first = (await self.client.get("/")).text
        self.assertIn("CAD 9,999.00", first)
        self.assertIn('href="/api/policies/2/W01"', first)
        changed = (await self.client.get("/?case_id=WIRE-103")).text
        self.assertIn("Instructions changed: Yes", changed)
        self.assertIn("CAD 4,200.00", changed)
        self.assertNotIn("CAD 9,999.00", changed)
        self.assertEqual((await self.client.get("/?case_id=unknown")).status_code, 404)

    async def test_stateless_amount_edit_and_citations(self):
        path = "/api/cases/WIRE-101/review"
        before = (await self.client.get(path)).json()
        edited = (await self.client.get(path, params={"amount": "10,000"})).json()
        self.assertEqual(before["outcome"], "Standard review")
        self.assertEqual(edited["outcome"], "Second reviewer required")
        self.assertEqual(edited["amount"], "10000.00")
        self.assertEqual(edited["threshold"], "10000.00")
        self.assertEqual(edited["currency"], "CAD")
        for finding in edited["findings"]:
            code = finding["code"]
            url = edited["sources"][code]
            self.assertEqual(url, f"/api/policies/2/{code}")
            self.assertEqual((await self.client.get(url)).json()["code"], code)
        self.assertEqual((await self.client.get(path)).json(), before)

    async def test_invalid_or_ambiguous_edits_do_not_produce_an_outcome(self):
        path = "/api/cases/WIRE-101/review"
        for query in ("amount=0", "amount=1.999", "amount=NaN", "amount=", "approve=true",
                      "amount=1&amount=2", "currency=USD", "reviewer=maker-01"):
            with self.subTest(query=query):
                response = await self.client.get(path + "?" + query)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("outcome", response.json())
        self.assertEqual((await self.client.post(path)).status_code, 405)
        self.assertEqual((await self.client.get("/api/cases/unknown/review")).status_code, 404)

    async def test_missing_policy_returns_no_decision(self):
        from unittest.mock import patch

        with patch("handbook.EDITIONS", ()):
            response = await self.client.get("/api/cases/WIRE-101/review")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("outcome", response.json())

    async def test_edit_and_reset_from_the_viewer(self):
        import html
        import re

        home = (await self.client.get("/")).text
        self.assertIn("Standard review", home)
        self.assertIn('name="amount"', home)
        preset = re.search(r'href="([^"]+)">Try CAD 10,000.00', home)
        changed = (await self.client.get(html.unescape(preset[1]))).text
        self.assertIn("Second reviewer required", changed)
        self.assertIn("Read policy W01", changed)
        self.assertIn("CAD 10,000.00", changed)
        reset = re.search(r'href="([^"]+)">Reset wire', changed)
        self.assertEqual((await self.client.get(reset[1])).text, home)

    async def test_viewer_surfaces_non_amount_controls(self):
        changed = (await self.client.get("/?case_id=WIRE-103&amount=0.01")).text
        self.assertIn("Verify changed instructions", changed)
        conflict = (await self.client.get("/?case_id=WIRE-104&amount=1")).text
        self.assertIn("Block self-review", conflict)

    async def test_invalid_edits_never_show_a_stale_result_or_echo_markup(self):
        for params in [dict(amount="<script>bad()</script>"), [("amount", "1"), ("amount", "2")]]:
            response = await self.client.get("/", params=params)
            self.assertEqual(response.status_code, 422)
            self.assertIn('role="alert"', response.text)
            self.assertNotIn("Standard review", response.text)
            self.assertNotIn("<script>", response.text)
