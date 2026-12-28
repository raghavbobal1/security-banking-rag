# Policy Desk

Explore how a one-dollar change affects a fictional wire review. This Python and FastAPI simulator shows which checks fired, why they fired and the exact clause behind each finding.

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

## Try a review in 30 seconds

1. Open [WIRE-101](http://127.0.0.1:8000/?case_id=WIRE-101) at CAD 9,999. Select **Try CAD 10,000.00** to trigger a second reviewer.
2. Open **Read policy W01** to verify the amount rule. Reset the wire or enter 9,999.99 to check the cent boundary.
3. Select WIRE-103 to see why a CAD 4,200 wire still needs verification. WIRE-104 shows how self-review blocks a case even when a second reviewer is required.

The preview runs locally, uses deterministic checks and does not call a language model. Each amount edit creates a shareable query on the running server. Use sample values only.

### Reproduce a policy change

- [November 30](http://127.0.0.1:8000/api/policies?as_of=2026-11-30) uses the fictional CAD 15,000 threshold.
- [December 1](http://127.0.0.1:8000/api/policies?as_of=2026-12-01) uses CAD 10,000.
- Open [v1 W01](http://127.0.0.1:8000/api/policies/1/W01) and [v2 W01](http://127.0.0.1:8000/api/policies/2/W01) to inspect the original text.

Each Markdown file under `policies/` defines a complete edition, effective from its header date until the next edition. Keep prior editions unchanged and add a new version for future changes. Startup rejects missing controls, duplicate identifiers and conflicting dates. Requests before the first edition return HTTP 404.

### Simulate a wire through the API

Compare [WIRE-101 as entered](http://127.0.0.1:8000/api/cases/WIRE-101/review) with [the same wire at CAD 10,000](http://127.0.0.1:8000/api/cases/WIRE-101/review?amount=10000). The only optional query parameter is `amount`. Supply a positive CAD amount with up to ten whole digits and two decimal places. Responses serialize amounts as decimal strings. The original example stays unchanged.

| Fictional control | When it applies | Next step |
| --- | --- | --- |
| W03 | Creator and reviewer match | Block self-review and reassign |
| W02 | Beneficiary instructions changed | Invalidate prior review, verify through a registered channel and restart review |
| W01 | Amount meets or exceeds the dated threshold | Require a second authorized reviewer |

The first applicable row determines the immediate next step. All findings stay visible with their source URLs. An assigned reviewer is not evidence of completed authorization. Standard review is the default and never grants approval.

The reviewed limits in `controls.py` must agree with W01 and the effective date of each supported handbook edition. A missing or inconsistent rule set stops evaluation. No model determines the outcome.
