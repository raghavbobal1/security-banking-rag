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

    async def test_server_and_offline_dashboard_navigation(self):
        page = (await self.client.get("/?case_id=WIRE-103")).text
        self.assertIn('href="/desk#WIRE-103"', page)
        self.assertIn('/evidence?case_id=WIRE-103', page)
        desk = await self.client.get("/desk")
        self.assertEqual(desk.status_code, 200)
        self.assertIn('id="server" href="/"', desk.text)
        self.assertIn('Offline simulator', desk.text)
        self.assertEqual((await self.client.post("/desk")).status_code, 405)

    async def test_dashboard_fails_closed_without_current_rules(self):
        from unittest.mock import patch
        with patch("build_dashboard.EDITIONS", ()):
            self.assertEqual((await self.client.get("/desk")).status_code, 503)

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

    async def test_policy_search_round_trips_ranked_sources(self):
        url = "/api/policies/search"
        for day, version, effective in [("2026-11-30", 1, "2026-01-01"),
                                        ("2026-12-01", 2, "2026-12-01")]:
            params = dict(as_of=day, q="changed instructions and second reviewer")
            result = (await self.client.get(url, params=params)).json()
            self.assertEqual(result["status"], "matched")
            self.assertEqual((result["version"], result["effective"]), (version, effective))
            self.assertEqual(result["as_of"], day)
            self.assertNotIn("outcome", result)
            matches = result["matches"]
            self.assertEqual([m["clause"]["code"] for m in matches], ["W02", "W01"])
            for match in matches:
                source = (await self.client.get(match["source"])).json()
                self.assertEqual(source, match["clause"])
            limited = await self.client.get(url, params={**params, "limit": 1})
            self.assertEqual(limited.json()["matches"], matches[:1])

    async def test_unsupported_search_has_no_decision_or_source(self):
        path = "/api/cases/WIRE-102/review"
        before = (await self.client.get(path)).json()
        url = "/api/policies/search"
        for q in ["What is the USD cutoff?", "reviewer", "W99"]:
            response = await self.client.get(url, params=dict(as_of="2026-12-01", q=q))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["matches"], [])
            self.assertNotIn("source", response.json())
            self.assertNotIn("outcome", response.json())
        self.assertEqual((await self.client.get(path)).json(), before)

    async def test_search_rejects_missing_or_ambiguous_context(self):
        url = "/api/policies/search?"
        day = "as_of=2026-11-30"
        for query in ["q=creator", day, day + "&q=+++", day + "&q=" + "a" * 181,
                      day + "&q=creator&limit=4", day + "&q=W01&q=USD",
                      day + "&q=W01&currency=USD", day + "&q=W01&as_of=2026-12-01"]:
            with self.subTest(query=query):
                self.assertEqual((await self.client.get(url + query)).status_code, 422)
        self.assertEqual((await self.client.get(url + "q=creator&as_of=2025-12-31")).status_code, 404)

    async def test_evidence_rejects_conflicting_inputs(self):
        query = "case_id=WIRE-101&as_of=2026-12-01&q=W01&amount=9999"
        for path in ("/evidence", "/api/explanation"):
            for extra in ("amount=10000", "case_id=WIRE-102", "as_of=2026-11-30", "q=W03"):
                with self.subTest(path=path, extra=extra):
                    response = await self.client.get(f"{path}?{query}&{extra}")
                    self.assertEqual(response.status_code, 422)
                    self.assertNotIn("Second reviewer required", response.text)

    async def test_evidence_walkthrough_from_edited_wire(self):
        import html
        import re

        page = (await self.client.get("/?amount=10000")).text
        link = re.search(r'href="([^"]+)">Search policy', page)
        response = await self.client.get(html.unescape(link[1]))
        self.assertIn("WIRE-101 · CAD 10,000.00", response.text)
        self.assertIn("Second reviewer required", response.text)
        links = re.findall(r'href="(/evidence[^"]+)"', response.text)
        first, second, unsupported = [(await self.client.get(html.unescape(u))).text for u in links]
        for page in (first, second, unsupported):
            self.assertIn("WIRE-102 · CAD 10,000.00", page)
            self.assertIn("No payment is approved or sent.", page)
        self.assertIn("Standard review", first)
        self.assertIn("amount alone does not require", first)
        self.assertIn("/api/policies/1/W01", first)
        self.assertIn("Second reviewer required", second)
        self.assertIn("/api/policies/2/W01", second)
        self.assertIn("No supporting clause", unsupported)
        self.assertNotIn("/api/policies/", unsupported)
        self.assertNotIn("<blockquote>", unsupported)
        self.assertNotIn("Second reviewer required", unsupported)

    async def test_search_page_escapes_text_and_rejects_bad_context(self):
        params = dict(case_id="WIRE-103", as_of="2026-12-01", q='"><script>bad()</script>')
        response = await self.client.get("/evidence", params=params)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("<script>", response.text)
        self.assertIn("No matching evidence", response.text)
        for extra, status in [({"currency": "USD"}, 422), ({"as_of": "2024-01-01"}, 404),
                              ({"amount": "-1"}, 422), ({"q": " "}, 422)]:
            response = await self.client.get("/evidence", params={**params, **extra})
            self.assertEqual(response.status_code, status)
