"""Exercise the running deployment without external dependencies or model calls."""

import json
import sys
from urllib.request import urlopen


def smoke(port):
    def get(path):
        with urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as response:
            return response.read().decode()

    assert json.loads(get("/health"))["mode"] == "simulation"
    assert 'id="server"' in get("/desk")
    assert "WIRE-101" in get("/")
    query = "/api/explanation?case_id=WIRE-101&amount=10000&as_of="
    for day, version in [("2026-11-30", 1), ("2026-12-01", 2)]:
        report = json.loads(get(query + day + "&q=cutoff"))
        assert report["mode"] == "deterministic offline"
        item, = report["citations"]
        assert item["source"] == f"/api/policies/{version}/W01"
        assert item["triggered"] is (version == 2)
        assert json.loads(get(item["source"]))["text"] == item["text"]
    assert not json.loads(get(query + "2026-12-01&q=USD+cutoff"))["citations"]
    print("Server dashboard, dated W01 sources and USD abstention passed")


if __name__ == "__main__":
    smoke(int(sys.argv[1]))
