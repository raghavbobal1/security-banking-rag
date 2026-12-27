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
