import os
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

import httpx

from app import app
from narration import Budget


class BoundsTests(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                        base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        self.generate = self.enterContext(patch("narration.generate"))
        self.enterContext(patch("narration.model_budget", Budget(4)))
        self.enterContext(patch.dict(os.environ, {"POLICY_DESK_LOCAL_MODEL": "0"}))
        self.url = "/api/explanation?case_id=WIRE-102&as_of=2026-12-01&q="

    async def test_budget_recovers_and_checks_stay_available(self):
        time = [0]
        with patch("app.lookup_budget", Budget(1, lambda: time[0])):
            self.assertEqual((await self.client.get(self.url+"W01")).status_code, 200)
            for url in ["/api/policies/search", "/evidence", self.url+"W02"]:
                response = await self.client.get(url)
                self.assertEqual(response.status_code, 429)
                self.assertEqual(response.headers["Retry-After"], "60")
            self.assertEqual((await self.client.get("/api/cases/WIRE-102/review")).status_code, 200)
            time[0] = 60
            self.assertEqual((await self.client.get(self.url+"W03")).status_code, 200)

    async def test_opt_in_and_citation_validation(self):
        baseline = (await self.client.get(self.url+"W01")).json()
        os.environ["POLICY_DESK_LOCAL_MODEL"] = "1"
        await self.client.get(self.url+"USD+cutoff")
        self.generate.assert_not_awaited()
        sentence = baseline["answer"].removesuffix(" This is not an approval.")
        for fake in ["Approved [v2/W01]", sentence.replace("v2", "v1"), sentence+"\n"+sentence]:
            self.generate.return_value = fake
            self.assertEqual((await self.client.get(self.url+"W01")).json(), baseline)
        self.generate.return_value = baseline["citations"][0]["text"]+" "+sentence
        result = (await self.client.get(self.url+"W01")).json()
        self.assertIn("local model", result["mode"])
        self.assertEqual(result["citations"], baseline["citations"])
        self.assertNotIn("WIRE-102", self.generate.call_args.args[0])
        self.assertEqual((await self.client.get(self.url+"W01")).json(), baseline)
        self.assertEqual(self.generate.await_count, 4)

    async def test_timeout_preserves_offline_answer(self):
        os.environ["POLICY_DESK_LOCAL_MODEL"] = "1"
        self.generate.side_effect = TimeoutError()
        result = (await self.client.get(self.url+"W02")).json()
        self.assertEqual(result["mode"], "deterministic offline")
        self.assertEqual(result["citations"][0]["label"], "v2/W02")
