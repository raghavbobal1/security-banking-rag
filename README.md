# Policy Desk

[**Open Policy Desk**](https://raghavbobal.com/policy-desk/) · [Browser checks](https://github.com/raghavbobal1/security-banking-rag/actions/workflows/public.yml) · [Tests](https://github.com/raghavbobal1/security-banking-rag/actions/workflows/checks.yml)

Why would a C$10,000 wire need a second reviewer on December 1 if it didn’t need one the day before?

Policy Desk lets you replay the same wire under two versions of a fictional handbook. You can change the amount, check the rule that applied on each date and download the evidence. The simulator can’t approve or send money.

## Try it in 30 seconds

1. Start with **WIRE-101** at C$9,999. Tap **CAD 10,000**. That extra dollar triggers a second review.
2. Tap **Nov 30 · v1**. The amount stays at C$10,000, but the threshold was C$15,000. The wire goes back to standard review. It still needs a person to review it.
3. Tap **Dec 1 · v2**, then **View v2/W01**. You’ll see the clause that lowered the threshold to C$10,000.

Try **WIRE-103** next. It’s only C$4,200, but the beneficiary instructions changed. That calls for independent verification at any amount.

## Why the rules and search are separate

The [review code](controls.py) checks the amount, beneficiary instructions and whether the reviewer created the wire. If several checks fire, the queue shows what to do first and the evidence keeps every finding.

[Search](retrieval.py) helps explain a result. Try **USD cutoff**. The handbook only covers CAD, so you get no citation and the review stays the same.

The public demo runs in your browser with four fictional cases, a keyword index and no model or live API. Python uses `Decimal` for money. The browser works in cents and uses the [exported rules](build_dashboard.py). A [test](tests/test_dashboard.py) compares both versions on 72 scenarios.

## Run it locally

Use Python 3.12 and Node 20+ for the full test suite.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python -m uvicorn app:app --reload
```

Open the [dashboard](http://127.0.0.1:8000/desk) or [FastAPI wire editor](http://127.0.0.1:8000/). To replay a download from **Export evidence**, run `python verify_export.py < WIRE-101-evidence.json`.

See the [development guide](DEVELOPMENT.md) for the API examples, search results, optional local model and deployment checks.
