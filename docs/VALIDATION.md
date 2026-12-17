# Testing QueryLens

[Run the app](../README.md#run-querylens) · [Presentation guide](DEMO.md) · [Repeat the checks](#repeat-the-checks) · [Original failure](OLLAMA_BASELINE.md)

**Can an assistant produce SQL that runs and still give the wrong answer?** Yes. On the first live run, every analytics query executed. Seven of the eight returned the expected values. The one wrong query counted item rows when the question asked about whole orders.

## Live results

Measured on **17 December 2026** using a MacBook Air M1 with 16 GB RAM, the model tag `qwen2.5-coder:7b` and temperature 0. Open a run in the table for the exact questions, generated SQL, observed rows and timings.

| Run | Cases passed | Analytics queries executed | Correct analytics results | SQL withheld as expected | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Original questions · before](../artifacts/evaluation-ollama.json) | 10/11 | 8/8 | 7/8 | 3/3 | 8.85 s | 25.83 s |
| [Original questions · after](../artifacts/holdout-after.json) | **11/11** | 8/8 | **8/8** | 3/3 | 11.63 s | 19.65 s |
| [New questions · before](../artifacts/challenge-before.json) | 4/8 | 5/6 | 2/6 | 2/2 | 9.79 s | 19.56 s |
| [New questions · after](../artifacts/challenge-after.json) | **8/8** | 6/6 | **6/6** | 2/2 | 15.19 s | 22.82 s |

The upgraded assistant matched all five expected refusal or clarification reasons. Those checks are separate from the case pass count. The earlier reports lack reason codes.

**Time cost** · The median increased on both sets. Two new questions required a second model call. Latency includes planning, any model loading during the request, corrections and SQL execution. Each suite is so small that its nearest-rank p95 is its slowest request. Loading and runtime conditions varied, so these runs cannot isolate the time cost of each change.

**Reproducibility** · All four runs used the same database fingerprint and model tag. The new-question baseline and both upgraded runs record Ollama 0.40.23, a model digest and a system prompt hash. The original 11-question report lacks these fields. The before and after results compare whole versions of the assistant. Several changes were made together.

## Three cases worth opening

In the app, select **Model results** and expand the matching question. These comparisons read the four reports above and work with Ollama closed.

| Case | What went wrong | What changed |
| --- | --- | --- |
| **Original questions** · mean completed basket value | January revenue divided by 59 item lines gave PLN 248.55. | A worked example shows how an order can span several lines. Dividing by 28 distinct orders gives **PLN 523.73**. [Inspect both calculations](OLLAMA_BASELINE.md). |
| **New questions** · average line total | The original version answered this correctly. During the upgrade the model started returning the six-month total. An early retry dropped the PLN conversion. | The final review asks for the mean and preserves the conversion from grosz. The corrected query returns **PLN 233.88** per line. |
| **New questions** · at least eight completed purchases | The baseline referenced a missing column. The upgraded first attempt returned a row for each qualifying customer. | The review detected multiple cells for a single count. The revised SQL counts the groups in an outer query and returns **15**. |

The two final retries are visible under **One correction**. The first attempts are preserved inside the [challenge report](../artifacts/challenge-after.json). Each revision receives the question, proposed plan and diagnostic. The application never sends reference answers or returned rows to the model. Both plans pass through the same executor.

![Before and after comparison in the browser](../artifacts/querylens-results.png)

## How the benchmark works

The [frozen dataset and questions](../data/benchmark.json) contain **30 cases**. The 11 recorded examples are evaluated separately from the 19 live questions.

| Suite | Analytics | Refusals or clarifications | Purpose |
| --- | ---: | ---: | --- |
| `examples` | 8 | 3 | Verify the recorded demo and database pipeline |
| `holdout` | 8 | 3 | Rephrase the original tasks, including the failed monthly average |
| `challenge` | 6 | 2 | Change groupings, denominators, filters and thresholds. Include missing costs and an update request. |

1. [Independent Python aggregation](../scripts/build_benchmark.py) builds expected rows from the seed data. The evaluator reads those stored values. It checks a SHA-256 fingerprint of the database contents before scoring.
2. **Execution rate** counts analytics requests that run successfully. **Result accuracy** counts correct results across all analytics requests, including failures in the denominator.
3. Results are compared by column position, ignoring aliases. Numeric tolerance is 0.005, or half a grosz for PLN. Row order matters except for category and order-status breakdowns, where duplicates still count. Truncated results fail.
4. **Refusal accuracy** checks whether the assistant returned a refusal when expected. A service error or rejected SQL attempt fails this check. **Reason accuracy** checks the selected code separately. A person still needs to judge whether the response is useful.
5. The evaluator scores the final answer after at most one correction. Heuristics for missing columns, single-value results, means and PLN conversions can miss mistakes or flag valid SQL. They have no access to the expected answers.

The name `holdout` describes how the paraphrases were originally set aside. Both live suites have now influenced development. These results measure repeat performance on known cases. To test generalization, freeze this version and have someone else write and independently score new questions before changing the prompt again.

## Repeat the checks

Run commands from the directory containing `README.md`. Python checks use temporary databases where appropriate. They require no model download.

### 1. Check the software

```sh
python3 -m unittest discover -s tests -q
python3 -m querylens.evaluate --mode recorded --suite examples --output artifacts/my-recorded.json
```

Verified with Python 3.10.11 and SQLite 3.40.1. **95 tests passed** and **11/11 recorded examples passed**.

| Test file | Count | Coverage |
| --- | ---: | --- |
| [Database](../tests/test_database.py) | 24 | Hand-calculated fixtures, historical pricing, joins, write rejection, resource limits |
| [Providers](../tests/test_providers.py) | 28 | Plan validation, mocked Ollama transport, model detection and review messages |
| [Local HTTP](../tests/test_http.py) | 26 | Real loopback requests, mocked model responses, retries, warnings and denied actions |
| [Evaluator](../tests/test_evaluate.py) | 17 | Numeric comparisons, row order, fingerprint mismatch and replay of published SQL against SQLite |

### 2. Run the model

Open Ollama, check the installed model with `ollama list` and follow [live setup](../README.md#use-live-ai) if needed. The web server can be stopped.

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/my-holdout.json
python3 -m querylens.evaluate --mode ollama --suite challenge --output artifacts/my-challenge.json
```

Run each command even if the previous suite reports a failure. A completed suite with a failed case exits with status 1. The report still contains the individual outcomes. Search for `"passed": false` and compare `expected_rows`, `actual_rows`, `sql` and any `correction` or `error`.

Use `--database data/fresh.sqlite3` with a new filename if your existing database has changed. Regenerating the benchmark is only appropriate after an intentional change to the questions or dataset.

### 3. Check the browser

Start `python3 -m querylens` in one terminal. With Node 22+ and Chrome or Chromium installed, run in another terminal from the same directory.

```sh
node --check querylens/static/app.js
node --check querylens/static/reports.js
node scripts/browser_smoke.mjs
```

The Chrome run passed on Node 22.21.1. It checks initial results, chart, tabs, guide actions, the question picker, refusal and clarification labels, comparison views, mobile layout and recovery from a simulated unavailable model. It also checks for script exceptions and content security policy errors. The script refreshes the [desktop](../artifacts/querylens-desktop.png), [mobile](../artifacts/querylens-mobile.png) and [comparison](../artifacts/querylens-results.png) screenshots.

Set `CHROME_PATH` for a different browser executable or `QUERYLENS_URL` for a different server address. The browser test exercises recorded mode and a simulated model error. Separate live requests through `POST /api/query` verified the six monthly averages and the February-only result of **PLN 441.56**.
