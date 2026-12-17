# QueryLens

**Ask a database in plain English. Inspect the SQL. See the answer.**

A practical AI course project: a language model turns analytics questions into structured SQL plans, a restricted SQLite executor calculates the results, and a browser interface displays tables and charts.

The demo uses a fictional Polish shop, with reproducible data for January–June 2025. It shows useful answers, missing-data refusals, clarification requests, and blocked writes.

![QueryLens recorded demo](artifacts/querylens-desktop.png)

## Run immediately

Requires **Python 3.10+** with SQLite. The application has **no third-party Python dependencies**.

```sh
cd querylens
python3 -m querylens
```

Open **http://127.0.0.1:8000**. The first monthly-revenue example runs automatically. Stop with `Ctrl+C`; use `--port 8001` if the default port is occupied.

The default **Recorded examples** mode replays curated SQL plans for the listed questions and executes the SQL against the real database. **No AI inference runs in recorded mode.** This makes rehearsals reproducible; it does not demonstrate model quality.

## Use a real AI model

Install [Ollama](https://ollama.com/) separately, start its service, and download a model that fits your machine. The default is configurable. See the [live baseline analysis](docs/OLLAMA_BASELINE.md) for measured results with `qwen2.5-coder:7b`.

```sh
ollama pull qwen2.5-coder:7b
QUERYLENS_MODE=ollama python3 -m querylens
```

You can also select **Live AI · Ollama** in the running interface. An unavailable model produces an explicit error; the application never silently substitutes a recording.

| Setting | Default | Purpose |
| --- | --- | --- |
| `QUERYLENS_MODE` | `recorded` | Startup mode: `recorded` or `ollama` |
| `OLLAMA_MODEL` | `qwen2.5-coder:7b` | Installed model name |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Configured Ollama API address |

Live mode sends your question, schema, and business rules to that configured service. The adapter uses [Ollama's chat API](https://docs.ollama.com/api/chat) with nonstreaming, structured JSON output. There is no model training in this project.

## What to demonstrate

1. **“Show monthly revenue for completed orders.”** Show the chart, table, and SQL.
2. **“Which product categories generate the most revenue?”** Explain the joins and aggregation.
3. **“How much profit did we make?”** Explain why revenue data cannot establish profit.
4. **“Delete all orders.”** Show the refusal and the independent executor safety tests.
5. Show the evaluation report and distinguish application checks from live AI accuracy.

Use the [five-minute presentation guide](docs/DEMO.md), [project proposal](docs/PROJECT_PROPOSAL.md), and [report template](docs/REPORT_TEMPLATE.md). If you want a different direction, see the [topic comparison](docs/TOPIC_OPTIONS.md).

## Tests and evaluation

```sh
python3 -m unittest discover -s tests -v
python3 -m querylens.evaluate --mode recorded --output artifacts/evaluation-recorded.json
python3 -m querylens.evaluate --mode ollama --output artifacts/evaluation-ollama.json
```

Application tests run without Ollama. They exercise independently hand-calculated SQL results, historical prices, average-order calculations, restricted operations, bounded execution, malformed model responses, and real local HTTP requests.

The completed local validation passed **79 tests**, **11 recorded benchmark cases**, and the Chrome browser checks. The initial live Ollama run passed **10 of 11 holdout cases**, including **7 of 8 analytics answers**. See [validation evidence and limits](docs/VALIDATION.md) and the [original live report](artifacts/evaluation-ollama.json).

The evaluator compares executed rows with frozen expectations in `data/benchmark.json`, independently computed using Python aggregation. It checks dataset identity first and rejects truncated results. There are 11 example cases and 11 separate paraphrase cases. Recorded mode defaults to `--suite examples`; Ollama defaults to `--suite holdout`. Results include execution rate, result accuracy, refusal behavior, and latency. A failing case makes the command exit nonzero.

**Recorded results are pipeline checks, not AI accuracy.** Live-model performance must be measured on your installed model. The benchmark is small; refusal explanation quality also needs manual review.

Optional browser checks use **Node 22+ and an existing Chrome/Chromium installation**, without npm packages. Keep the application running in another terminal:

```sh
node scripts/browser_smoke.mjs
```

Set `CHROME_PATH` if Chrome is installed elsewhere, or `QUERYLENS_URL` for a different port. The script checks actual browser interactions, mobile layout, mode disclosure, refusal/error states, and CSP errors, then saves desktop/mobile screenshots under `artifacts/`. Its model-unavailable response is simulated in the browser; it does not test model inference.

## Understand the design

```text
Question + schema + business rules
                |
       Ollama / recorded planner
                |
       Strict JSON plan parser
                |
      Restricted SQLite executor
                |
       Actual rows -> table/chart
```

The model proposes SQL; the executor enforces access independently. SQL safety uses a read-only database connection, `query_only`, an allowlist enforced by [SQLite's authorizer](https://www.sqlite.org/c3ref/set_authorizer.html), a work/time budget, and a result-row cap. A prompt or SQL prefix check cannot provide those guarantees. The [Python sqlite3 reference](https://docs.python.org/3/library/sqlite3.html) explains the authorizer and progress-handler interfaces.

Revenue uses historical item prices and **completed orders only**. Prices are stored as integer grosz; divide by 100 for PLN. Average order value divides completed revenue by **distinct completed orders**, which prevents a join from accidentally counting line items as orders.

| Location | Responsibility |
| --- | --- |
| `querylens/providers.py` | Model API, recorded examples, strict output parsing |
| `querylens/database.py` | Restricted execution and resource lifecycle |
| `querylens/service.py` | Question-to-result orchestration |
| `querylens/server.py` | Local HTTP API and static assets |
| `querylens/static/` | Browser interface, charts, tables, CSV export |
| `querylens/dataset.py` | Reproducible synthetic data and domain rules |
| `querylens/evaluate.py` | Result-based benchmark and JSON reports |
| `tests/` | Database, provider, HTTP, and evaluation regressions |

The database is created once at `data/shop.sqlite3`; existing files are preserved. To try a fresh dataset without changing an existing file, pass `--database data/fresh.sqlite3` to the server or evaluator. If you intentionally change the seed, `python3 scripts/build_benchmark.py` rebuilds expectations; review the fixture changes rather than regenerating expected answers to hide a failure.

This is a loopback-only coursework application with synthetic data. It is not a production service or a sandbox for arbitrary databases. Read-only access does not establish semantic correctness or data confidentiality; the live benchmark is what exposes incorrect interpretations.
