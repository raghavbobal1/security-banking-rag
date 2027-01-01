# Policy Desk

[**Open Policy Desk**](https://policy-desk-raghav.alkaliazalea512.chatgpt.site/) · [Browser checks](https://github.com/raghavbobal1/security-banking-rag/actions/workflows/public.yml) · [Tests and container](https://github.com/raghavbobal1/security-banking-rag/actions/workflows/checks.yml)

What changes when a C$9,999 wire becomes C$10,000? Try the same payment under two fictional policies and inspect the exact rule behind each result. Every case is synthetic. The simulator cannot approve or send money.

## 30-second walkthrough

1. On **WIRE-101**, tap **CAD 10,000**. The extra dollar triggers a second reviewer. Open **View v2/W01** to read the clause.
2. Keep the amount fixed. Tap **Nov 30 · v1** and then **Dec 1 · v2**. The threshold drops from C$15,000 to C$10,000. Standard review on Nov 30 grants no approval.
3. Open **History** and restore a run. Tap **Export evidence** to save the inputs, findings and sources. **Reset** returns to the original wire.

For a different outcome, reset and select **Changed beneficiary instructions**, then **Run checks**. Verification is required even below the threshold. Self-review blocks the case regardless of amount.

## How it works

The public demo and the standalone HTML run entirely in your browser. Select **Search policy** and compare **Second reviewer** with **USD cutoff**. Results quote the handbook edition for the last checked scenario. Unsupported questions return no citation. Run FastAPI locally for the original wire editor, search API and optional explanation experiment.

### What a reviewer can verify

- The browser searches a bundled keyword index. It makes no model calls or live policy requests. The three controls determine the result before lookup. Changing the draft clears search results and disables lookup and export until you run the checks.
- Try “Approve this wire” or “WIRE-104 threshold” on WIRE-101. The first gives a read-only explanation and the second directs you to the queue. No lookup can change cases or execute an action. There is no payment interface behind the text field.
- **History** keeps up to ten lookup results in memory for the selected case. It records the date, edition and clause codes or refusal reason. Raw questions stay out of history and JSON. Reset or change cases to clear the session.
- All four synthetic cases are public and included in the file. Case selection is a navigation feature. A private system would need server-side access checks per record and a protected audit log. Never load real customer records into this demo.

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

[Controls](controls.py) determine the outcome before [search](retrieval.py) runs. The [exporter](build_dashboard.py) evaluates every combination of the three checks per edition. A [parity test](tests/test_dashboard.py) compares browser results with Python on 72 inputs, including one cent below both limits.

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

## Interactive dashboard

Open the [local dashboard](http://127.0.0.1:8000/desk#WIRE-101). Select **CAD 10,000** and compare the two cards. Choose **Nov 30** and **Dec 1** in turn and expand **W01** after each change. The payment stays fixed while the fictional threshold changes. **History** reopens a checked scenario. **Reset** or changing cases clears that case’s history. The footer returns to the original wire and server policy search.

For a standalone copy, use the same Python environment and run

```sh
python build_dashboard.py /tmp/site/security-banking-rag/index.html
python -m http.server 8123 --bind 127.0.0.1 --directory /tmp/site
```

Open the [local subpath](http://127.0.0.1:8123/security-banking-rag/) or the file itself. This single HTML file runs without an API or login. Python exports the eight possible combinations of three checks per edition. Browser code compares integer cents and reads the matching route. Policy search on the original server remains available separately. Use Node 20+ for the Python suite’s JavaScript parity test. CI also runs `tests/browser.cjs` in Chrome against the subpath.

Choose **Export evidence** twice without changing the review to get identical JSON. The file contains the original and up to 29 runs, the selected index, fictional dates, inputs in cents, outcomes and clause text. To check a download, run `python verify_export.py < WIRE-101-evidence.json`. This replays every record with the Python rules and checks consistency. It cannot authenticate the file’s author.

## Original server workflow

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

### Check the evidence behind the same wire

With the server running, open **Search policy for this wire** under the findings. Or start with one of the examples below. Each opens the same fictional lease deposit, WIRE-102, for CAD 10,000.00.

| Local example | Expected result | Exact handbook excerpt |
| --- | --- | --- |
| [Nov 30, 2026](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-11-30&q=Second+reviewer) | v1 W01. No second reviewer by amount. Standard review grants no approval. | A wire of CAD 15,000.00 or more requires a second authorized reviewer. |
| [Dec 1, 2026](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-12-01&q=Second+reviewer) | v2 W01. A second reviewer is required. | A wire of CAD 10,000.00 or more requires a second authorized reviewer. |
| [What is the USD cutoff?](http://127.0.0.1:8000/evidence?case_id=WIRE-102&as_of=2026-12-01&q=What+is+the+USD+cutoff) | Unsupported. The original CAD case stays unchanged. | No citation. |

The date selects the rule set. The simulator evaluates the wire before looking up the question. The evidence page checks the edition, link and verbatim text before pairing an excerpt with a finding. Change amounts in the wire editor. Numbers typed into a question never edit the wire.

### Reproduce the search checks

Run `python evaluate_search.py` in the same environment as the server. The [regression set](evaluate_search.py) contains 28 hand-written prompts, each evaluated on both sides of the policy change. On every push, tests check the expected results and compare the browser’s ranked clause codes and scores with Python on all 56 examples.

| Check | Local result on Jan 1, 2027 |
| --- | ---: |
| Expected first clause and edition | 30/30 |
| Entire ranked list in expected order | 30/30 |
| No citation for unsupported or ambiguous questions | 26/26 |
| Returned citations matching the expected edition, source path and text | 36/36 |

These counts describe a small public regression set. They do not estimate accuracy on unseen questions. Some questions target two clauses, so the citation count exceeds the number of supported cases.

[Search API example](http://127.0.0.1:8000/api/policies/search?q=changed+instructions+and+second+reviewer&as_of=2026-12-01&limit=2). Supply `q` (1 to 180 characters), `as_of` and optionally `limit` (1 to 3). The offline keyword search uses reviewed synonyms, gives extra weight to distinctive terms, titles and explicit codes and breaks ties by clause code. Scores indicate ranking points. Unfamiliar vocabulary can return an empty list, even for a relevant question. Try a shorter phrase or a clause code. No model, API key or network service is needed for retrieval.

## Explanation boundaries

[Try the dated explanation locally](http://127.0.0.1:8000/api/explanation?case_id=WIRE-102&as_of=2026-11-30&q=second+reviewer). The default answer combines deterministic findings with citations checked against the dated handbook. Unsupported questions return no citations. Only reviewed Markdown files are accepted at startup. Review changes to the text and the rules together before updating the digests in handbook.py.

The optional server experiment requires an existing local Ollama instance with qwen2.5:0.5b and an explicit `POLICY_DESK_LOCAL_MODEL=1` at startup. Only /api/explanation uses it. It can order prevalidated sentences and include exact source wording. Any other wording, missing label or timeout falls back to the offline answer. The model receives candidate sentences only. It has no tools and no authority over any finding. Tests use a stub. The static dashboard always runs without a model.

One process shares 120 search and explanation requests per rolling minute, including the evidence page. A separate four-call budget bounds local generation with a four-second timeout and 256 output tokens per call. Restarting resets both budgets. Multiple workers would require a shared limiter.

## Rehearse deployment

The Docker image serves FastAPI, the original search page and the interactive desk. It runs as an unprivileged user, reads PORT, uses one worker and omits query strings from access logging by disabling the Uvicorn access log. Set any reverse proxy to omit query strings too. Use fictional inputs throughout.

```sh
docker build -t policy-desk .
docker run --rm -d --name desk-test --read-only -p 127.0.0.1:8100:8100 -e PORT=8100 policy-desk
curl -fsS --retry 5 --retry-all-errors --retry-delay 1 --max-time 3 http://127.0.0.1:8100/health
python tests/smoke_server.py 8100
docker stop desk-test
```

For file testing, copy the built index.html to Policy_Desk_Offline.html in an empty temporary folder. With playwright-core 1.56.1 available and CHROME_BIN set to Chrome, run `node tests/browser.cjs /path/to/Policy_Desk_Offline.html`. Chrome goes offline before opening the file. The test writes WIRE-101-evidence.json alongside it and refuses to overwrite a previous download. From the repository run `python verify_export.py < /path/to/WIRE-101-evidence.json`.

For static hosting, serve only the generated index.html at the project subpath. It contains no server search, model or network dependency. The [package workflow](.github/workflows/static.yml) archives Policy_Desk_Offline.html and skips Pages deployment unless Pages is configured for Actions. The public demo uses a separate static host. Updating main does not update that host automatically.

After uploading the new HTML, run the [release check](.github/workflows/public.yml) manually or use `node tests/browser.cjs --public` with the same browser setup. It verifies the README link, checks the published cases and policy snapshot against the current build, exercises the phone workflow in a fresh context and replays downloaded evidence.
