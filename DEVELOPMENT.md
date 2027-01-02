# Working on Policy Desk

Start with the [local setup](README.md#run-it-locally). The dependency pins target Linux and Python 3.12. To upgrade them, run `uv pip compile --upgrade requirements.in -o requirements.txt` and test in a fresh environment.

## How the two versions fit together

```mermaid
flowchart TD
  A["Reviewed Markdown editions"] --> B["Validate dates, text and limits"]
  B --> C["Python Decimal controls"]
  B --> D["Dated clause search"]
  C --> E["Export routes and clauses"]
  E --> F["Browser comparison in cents"]
  F --> G["JSON history"]
  F --> J["Local clause lookup for checked wire"]
  G --> H["Replay in Python"]
  C --> H
  C --> I["FastAPI evidence view"]
  D --> I
```

The browser gets all four sample cases. Selecting a case just changes the view. A private version would need server-side access checks for each record and protected audit storage.

Try searching for "Approve this wire" or "WIRE-104 threshold" while reviewing WIRE-101. The first request hits the read-only boundary. The second points you back to the queue. Editing a draft clears search results and disables search and export until you run the checks again.

History keeps the last ten lookup results in memory for the current case. It records the edition, date and clause codes or refusal reason. Raw questions stay out of history and exported JSON. Resetting or switching cases clears the session.

## FastAPI

Open the [wire editor](http://127.0.0.1:8000/?case_id=WIRE-101), [API docs](http://127.0.0.1:8000/docs) or [health check](http://127.0.0.1:8000/health). The editor stores the amount in the URL so you can share a local example. Use fictional inputs only.

### Policy dates

- [November 30](http://127.0.0.1:8000/api/policies?as_of=2026-11-30) uses the fictional CAD 15,000 threshold.
- [December 1](http://127.0.0.1:8000/api/policies?as_of=2026-12-01) uses CAD 10,000.
- Open [v1 W01](http://127.0.0.1:8000/api/policies/1/W01) and [v2 W01](http://127.0.0.1:8000/api/policies/2/W01) to inspect the original text.

Each Markdown file under `policies/` defines a complete edition, effective from its header date until the next edition. Keep prior editions unchanged and add a new version for future changes. Startup rejects missing controls, duplicate identifiers and conflicting dates. Requests before the first edition return HTTP 404.

### Wire reviews

Compare [WIRE-101 as entered](http://127.0.0.1:8000/api/cases/WIRE-101/review) with [the same wire at CAD 10,000](http://127.0.0.1:8000/api/cases/WIRE-101/review?amount=10000). The only optional query parameter is `amount`. Supply a positive CAD amount with up to ten whole digits and two decimal places. Responses serialize amounts as decimal strings. The original example stays unchanged.

| Fictional control | When it applies | Next step |
| --- | --- | --- |
| W03 | Creator and reviewer match | Block self-review and reassign |
| W02 | Beneficiary instructions changed | Invalidate prior review, verify through a registered channel and restart review |
| W01 | Amount meets or exceeds the dated threshold | Require a second authorized reviewer |

The first applicable row determines the immediate next step. All findings stay visible with their source URLs. An assigned reviewer is not evidence of completed authorization. Standard review is the default and never grants approval.

The reviewed limits in `controls.py` must agree with W01 and the effective date of each supported handbook edition. A missing or inconsistent rule set stops evaluation. No model determines the outcome.

### Evidence

With the server running, open **Search policy for this wire** under the findings. Or start with one of the examples below. Each opens the same fictional lease deposit, WIRE-102, for CAD 10,000.00.

| Local example | Expected result | Exact handbook excerpt |
| --- | --- | --- |
| [Nov 30, 2026](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-11-30&q=Second+reviewer) | v1 W01. No second reviewer by amount. Standard review grants no approval. | A wire of CAD 15,000.00 or more requires a second authorized reviewer. |
| [Dec 1, 2026](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-12-01&q=Second+reviewer) | v2 W01. A second reviewer is required. | A wire of CAD 10,000.00 or more requires a second authorized reviewer. |
| [What is the USD cutoff?](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-12-01&q=What+is+the+USD+cutoff) | Unsupported. The original CAD case stays unchanged. | No citation. |

The date selects the rule set. The simulator evaluates the wire before looking up the question. The evidence page checks the edition, link and verbatim text before pairing an excerpt with a finding. Change amounts in the wire editor. Numbers typed into a question never edit the wire.

## Search tests

Run `python evaluate_search.py` in the same environment as the server. The [regression set](evaluate_search.py) contains 28 hand-written prompts, each evaluated on both sides of the policy change. On every push, tests check the expected results and compare the browser’s ranked clause codes and scores with Python on all 56 examples.

| Check | Local result on Jan 1, 2027 |
| --- | ---: |
| Expected first clause and edition | 30/30 |
| Entire ranked list in expected order | 30/30 |
| No citation for unsupported or ambiguous questions | 26/26 |
| Returned citations matching the expected edition, source path and text | 36/36 |

These counts describe a small public regression set. They do not estimate accuracy on unseen questions. Some questions target two clauses, so the citation count exceeds the number of supported cases.

[Search API example](http://127.0.0.1:8000/api/policies/search?q=changed+instructions+and+second+reviewer&as_of=2026-12-01&limit=2). Supply `q` (1 to 180 characters), `as_of` and optionally `limit` (1 to 3). The offline keyword search uses reviewed synonyms, gives extra weight to distinctive terms, titles and explicit codes and breaks ties by clause code. Scores indicate ranking points. Unfamiliar vocabulary can return an empty list, even for a relevant question. Try a shorter phrase or a clause code. No model, API key or network service is needed for retrieval.

## Optional local model

[Open an explanation](http://127.0.0.1:8000/api/explanation?case_id=WIRE-102&as_of=2026-11-30&q=second+reviewer) to see how FastAPI pairs findings with checked citations. When changing a policy, review the Markdown and rules together before updating the digests in [handbook.py](handbook.py).

By default the server uses fixed wording. To try the optional model, run Ollama locally with `qwen2.5:0.5b` and start the server with `POLICY_DESK_LOCAL_MODEL=1`. Only `/api/explanation` uses it. The model can order checked sentences and include exact source text. It only sees candidate sentences and has no tools. If it changes the wording, drops a required label or times out, the server uses the default answer. Tests use a stub.

Each process allows 120 lookups per rolling minute across search, evidence and explanations. The model has a separate budget of four calls per minute, four seconds and 256 output tokens per call. Restarting the process resets both limits. Multiple workers would need a shared limiter.

## Test the container

The container uses one unprivileged worker and reads `PORT`. Uvicorn access logs are off to keep queries out of logs. Configure any reverse proxy to omit query strings as well.

```sh
docker build -t policy-desk .
docker run --rm -d --name desk-test --read-only -p 127.0.0.1:8100:8100 -e PORT=8100 policy-desk
curl -fsS --retry 5 --retry-all-errors --retry-delay 1 --max-time 3 http://127.0.0.1:8100/health
python tests/smoke_server.py 8100
docker stop desk-test
```

## Build and check the standalone file

```sh
python build_dashboard.py /tmp/site/security-banking-rag/index.html
python -m http.server 8123 --bind 127.0.0.1 --directory /tmp/site
```

Open the [local demo](http://127.0.0.1:8123/security-banking-rag/). The file also opens offline. From a second terminal with the same Python environment, Chrome and `playwright-core@1.56.1` installed, run the following checks. Set `CHROME_BIN` if Chrome is outside `/usr/bin/google-chrome`.

```sh
node tests/browser.cjs
out=$(mktemp -d)
cp /tmp/site/security-banking-rag/index.html "$out/Policy_Desk_Offline.html"
node tests/browser.cjs "$out/Policy_Desk_Offline.html"
python verify_export.py < "$out/WIRE-101-evidence.json"
```

Chrome goes offline before opening the file. The test saves evidence next to the HTML and refuses to overwrite an existing download. Export twice without edits to get identical JSON. Each file holds the original wire and up to 29 runs, including the selected index, dates, amounts in cents, outcomes and clause text. Python replays each run to check consistency. It cannot verify authorship.

## Publish a new build

The [static workflow](.github/workflows/static.yml) archives `Policy_Desk_Offline.html`. Its Pages job only runs when this repository uses Actions for Pages. The [portfolio demo](https://raghavbobal.com/policy-desk/) lives separately. Pushing here does not refresh that copy.

After updating the portfolio copy, run `node tests/browser.cjs --public` or trigger the [release check](.github/workflows/public.yml). It checks the README link and policy snapshot, runs the phone walkthrough in a fresh browser and verifies the downloaded evidence.
