# security-banking-rag
Policy Desk helps reviewers find and verify clauses in fictional banking and security policies. Built with Python and FastAPI.

## Run Policy Desk

Use Python 3.12 in a clean environment. All records are synthetic and all thresholds are illustrative. The simulator cannot execute a payment. No API keys are needed.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m uvicorn app:app --reload
```

Open [API docs](http://127.0.0.1:8000/docs) or check [service status](http://127.0.0.1:8000/health). The pinned dependency set targets Linux and Python 3.12. To refresh it intentionally, run `uv pip compile --upgrade requirements.in -o requirements.txt` and test in a fresh environment.

## Try the wire review preview

Open [the local case viewer](http://127.0.0.1:8000/). Switch between WIRE-101 (CAD 9,999) and WIRE-102 (CAD 10,000). Compare both amounts with clause W01. WIRE-103 has changed instructions and WIRE-104 has the same creator and reviewer. The preview shows raw evidence only. It does not evaluate controls or call a language model.

### Reproduce a policy change

- [November 30](http://127.0.0.1:8000/api/policies?as_of=2026-11-30) uses the fictional CAD 15,000 threshold.
- [December 1](http://127.0.0.1:8000/api/policies?as_of=2026-12-01) uses CAD 10,000.
- Open [v1 W01](http://127.0.0.1:8000/api/policies/1/W01) and [v2 W01](http://127.0.0.1:8000/api/policies/2/W01) to inspect the original text.

Each Markdown file under `policies/` defines a complete edition, effective from its header date until the next edition. Keep prior editions unchanged and add a new version for future changes. Startup rejects missing controls, duplicate identifiers and conflicting dates. Requests before the first edition return HTTP 404.
