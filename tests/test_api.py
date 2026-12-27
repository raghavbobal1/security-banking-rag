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
