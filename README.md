# QueryLens

**Ask a shop a question in plain English. See the SQL, the chart and the numbers behind the answer.**

[Run locally](#run-querylens) · [Try live AI](#use-live-ai) · [Five-minute demo](docs/DEMO.md) · [Slides (PDF)](docs/DEMO_SLIDES.pdf) · [Test results](docs/VALIDATION.md)

QueryLens is an **Artificial Intelligence in Practice** project. A local language model turns a question into SQL. A Python application checks the query, runs it against a fictional shop in SQLite and displays the results.

The most interesting question is **“What is the average order value by month?”** The first model run returned PLN 248.55 for January. The correct answer was **PLN 523.73**. Both queries ran successfully. You can inspect the difference in the app.

![QueryLens dashboard with monthly revenue, the six returned rows and a choice of recorded or live AI](artifacts/querylens-desktop.png)

## Run QueryLens

You need **Python 3.10+** with SQLite and a browser. The app uses the Python standard library. The recorded demo works offline with no package installation or API key.

**Already have the project?** Open Terminal in the folder containing this README and the `querylens/` directory.

<details>
<summary>First time on this computer? Get the project from GitHub</summary>

With Git installed and access to the repository, run these two commands.

```sh
git clone https://github.com/piotrek1459/querylens.git
cd querylens
```

You can also use **Code → Download ZIP** on GitHub, extract it and open a terminal in the extracted folder.

</details>

**1. Start the server.**

```sh
python3 -m querylens
```

**2. Open [http://127.0.0.1:8000](http://127.0.0.1:8000).** Keep the terminal open. The app creates its sample database on first launch. Look for **220 completed orders**, **PLN 105,713.30** in revenue and a six-month chart.

**3. Click through the demo.** Each example runs as soon as you select it.

| Choose | What to look for |
| --- | --- |
| **SQL query** | The filter `status = 'completed'` explains which orders count. |
| **Average order value** | January is PLN 523.73. Open **SQL query** to see how each order gets counted once. |
| **Demo guide → Ask about profit** | Sales prices alone cannot establish profit. The shop has no cost records. |
| **Model results → Original questions** | Expand the question beginning “Give the mean completed basket value” to compare actual SQL and results before and after the upgrade. |

Press **Ctrl+C** in the terminal to stop. If port 8000 is busy, start with `python3 -m querylens --port 8001` and open [port 8001](http://127.0.0.1:8001).

## Use live AI

| Mode | What happens | Best use |
| --- | --- | --- |
| **Recorded examples** | The 11 listed questions use saved plans. SQLite executes the SQL each time. No model runs. | Rehearsal, offline demos and software checks |
| **Live AI · Ollama** | A pretrained model generates a fresh plan from the question, schema and shop rules. | Your own wording, live demonstrations and model evaluation |

1. Install and open [Ollama](https://ollama.com/download) if needed. Leave QueryLens running.
2. In a **second terminal**, download the default model once. If it already appears in `ollama list`, skip the download.

   ```sh
   ollama pull qwen2.5-coder:7b
   ```

3. In the app, change **Recorded examples** to **Live AI · Ollama**. Look for **qwen2.5-coder:7b installed**. If the check fails, open Ollama and click **Check again**.
4. Type the question below and press **Ask QueryLens** or **⌘/Ctrl + Enter**.

   > For completed orders placed in February 2025, return the average order value in PLN as one number.

   The expected answer is **PLN 441.56**. Check **SQL query** for a February filter and a distinct order count. The first request can take longer while the model loads.

The model runs locally by default. If Ollama is unavailable, the app shows an error. You can switch back to recorded examples at any time.

<details>
<summary>Startup options and data settings</summary>

| Option | Default | Use |
| --- | --- | --- |
| `--mode ollama` or `QUERYLENS_MODE=ollama` | `recorded` | Open directly in live mode |
| `OLLAMA_MODEL` | `qwen2.5-coder:7b` | Choose an installed model that supports structured responses |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Choose where questions, schema, rules and any correction request are sent |
| `--database data/fresh.sqlite3` | `data/shop.sqlite3` | Create a separate demo database if the chosen file is absent |

Existing database files are preserved. The demo uses fictional records from January through June 2025. Keep it on your own machine and use the provided dataset.

</details>

## What changed in the upgrade?

The prompt now shows how two baskets can contain three item lines. The assistant can also review a missing column or a suspicious single-value answer **once**. Open **SQL query → First attempt and reason for review** when a correction occurs. Both attempts face the same read-only restrictions.

| Saved live run with `qwen2.5-coder:7b` | Cases passed | Correct analytics answers | Median time per request |
| --- | ---: | ---: | ---: |
| [Original questions](artifacts/holdout-after.json) | [10/11](artifacts/evaluation-ollama.json) → **11/11** | 7/8 → **8/8** | 8.85 s → 11.63 s |
| [New questions](artifacts/challenge-after.json) | [4/8](artifacts/challenge-before.json) → **8/8** | 2/6 → **6/6** | 9.79 s → 15.19 s |

Each total includes cases where the assistant should withhold SQL. Two answers on the new set needed a second attempt. These small sets guided development, so the scores show progress on known questions. [See the method, trade-offs and limits](docs/VALIDATION.md).

<details>
<summary>See the comparison screen and understand the January error</summary>

![Saved Ollama runs compared with the reference result and generated SQL](artifacts/querylens-results.png)

January had **28 completed orders** containing **59 item lines**. The first model query averaged all 59 lines. The upgraded query divides the same revenue by the number of distinct orders.

| Calculation | January |
| --- | ---: |
| PLN 14,664.40 ÷ 59 item lines | PLN 248.55 per line |
| PLN 14,664.40 ÷ 28 orders | **PLN 523.73 per order** |

[Inspect the original SQL and corrected calculation](docs/OLLAMA_BASELINE.md)

</details>

## Run the tests

From the project directory, run the two commands below. They work with the server stopped and Ollama closed.

```sh
python3 -m unittest discover -s tests -q
python3 -m querylens.evaluate --mode recorded
```

The verified run passed **95 automated tests** and **11 recorded examples**. To measure your own model, open Ollama and run each command separately.

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/my-holdout.json
python3 -m querylens.evaluate --mode ollama --suite challenge --output artifacts/my-challenge.json
```

Allow a few minutes. The evaluator prints each result as it finishes. A failed case returns exit code 1 and remains in the JSON report for inspection. The `my-*.json` files leave the published comparisons intact. [Browser checks and scoring details](docs/VALIDATION.md#repeat-the-checks)

## How it works

1. **Plan** · [The provider](querylens/providers.py) asks Ollama for a structured SQL plan or a reason to withhold SQL.
2. **Restrict** · [The executor](querylens/database.py) opens SQLite read-only and allows selected operations on four tables. It limits work, checks a 750 ms time budget and returns at most 100 rows.
3. **Review** · [The service](querylens/service.py) can send the proposed plan and a diagnostic back to the model once. Result rows stay in the application.
4. **Inspect** · [The browser](querylens/static/) shows the rows, chart when available, SQL, timing and a CSV download. [The evaluator](querylens/evaluate.py) compares results with [independent Python calculations](scripts/build_benchmark.py).

A query can be safe to run and still answer the wrong question. QueryLens is designed for local coursework with synthetic data. Real customer data would need additional access controls and privacy review.

## Presentation files

- [Five-minute walkthrough](docs/DEMO.md) with exact clicks, speaking notes, expected values and an offline fallback.
- [Slides for presenting offline](docs/DEMO_SLIDES.pdf) and [editable HTML](docs/DEMO_SLIDES.html).
- [Project proposal](docs/PROJECT_PROPOSAL.md) and [course report template](docs/REPORT_TEMPLATE.md).
- [Experiment results](docs/VALIDATION.md), [baseline failure analysis](docs/OLLAMA_BASELINE.md) and [mobile preview](artifacts/querylens-mobile.png).
