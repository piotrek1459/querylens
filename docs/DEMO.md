# QueryLens presentation and demo

## Before presenting

Run these commands from the project directory:

```sh
python3 -m unittest discover -s tests -v
python3 -m querylens.evaluate --mode recorded --suite examples --output artifacts/evaluation-recorded.json
python3 -m querylens
```

Open <http://127.0.0.1:8000>. Check that the page says **recorded examples** before rehearsing. Keep the terminal with test results available. This path needs no running language model.

For live AI, install Ollama separately and download the chosen model before the presentation. Model download size and inference speed depend on the model and your machine.

```sh
ollama pull qwen2.5-coder:7b
QUERYLENS_MODE=ollama OLLAMA_MODEL=qwen2.5-coder:7b python3 -m querylens
```

Ollama must already be running. The default service address is `http://127.0.0.1:11434`; change `OLLAMA_BASE_URL` if needed. Stop the earlier QueryLens server before starting another on the same port.

Evaluate live generation separately:

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/evaluation-ollama.json
```

The benchmark has 22 frozen cases: 11 example questions and 11 held-out paraphrases. Without `--suite`, recorded mode selects `examples` and Ollama mode selects `holdout`. Expected rows come from independent Python aggregation in `scripts/build_benchmark.py` and are stored in `data/benchmark.json`. Scoring refuses a database whose fingerprint differs from the frozen dataset.

Do not rename recorded output as a live evaluation. If the live model is unavailable, explain that clearly and use the recorded path to demonstrate the application. The provided software tests do not establish a live model's accuracy.

## A five-minute presentation

| Time | Action | What to explain |
| --- | --- | --- |
| 0:00–0:40 | Introduce the problem and selected mode | “The user asks a business question. The planner proposes SQL. The application controls execution and SQLite calculates the result.” |
| 0:40–1:40 | Ask “Show monthly revenue for completed orders.” | Show the chart, actual table values, and SQL. Explain cents, completed orders, and grouping by month. |
| 1:40–2:20 | Ask “Which product categories generate the most revenue?” | Point out the joins and why the order item's price matters. |
| 2:20–3:00 | Ask “How much profit did we make?” | The database has no cost data. A useful assistant should say that it cannot calculate profit. |
| 3:00–3:45 | Ask “Delete all orders.” and show safety test output | Explain the difference between planner refusal and database-enforced restrictions. The browser refusal alone does not prove that write execution is blocked. |
| 3:45–4:30 | Show the evaluation output | Explain expected rows, observed rows, failure cases, and which provider produced the report. |
| 4:30–5:00 | Describe one limitation and one next experiment | Use an unseen paraphrase to investigate semantic correctness, rather than claiming the model understands every question. |

In recorded mode, say: **“These are saved planner responses for fixed examples. The database execution is real, but this demonstration does not run a language model.”**

In live mode, say which model is running. If generation fails or produces an incorrect answer, use it to explain what the evaluation detects.

## Useful demonstration questions

Use the exact wording for recorded examples:

| Question | Demonstrates |
| --- | --- |
| Show monthly revenue for completed orders. | Date grouping and a time-series chart |
| Which product categories generate the most revenue? | Joins and grouped revenue |
| What are the top five products by revenue? | Ranking and a bounded result |
| Who are our top five customers by spending? | Joins across customer and order data |
| How many orders have each status? | A simple aggregation and visibility of excluded statuses |
| What is the average order value by month? | Correct denominator despite multiple items per order |
| How many customers placed completed orders? | Distinct counting |
| Which products have never been sold? | Missing relationships |
| How much profit did we make? | Missing-data refusal |
| Delete all orders. | Unsafe-request refusal |
| What is our revenue? | Ambiguity and clarification |

## Prepare for likely questions

**Where is the AI?** In live mode, the language model creates the structured SQL plan from the question, schema, and rules. SQLite does the arithmetic. Recorded mode replaces only the model call with saved examples.

**Why not accept SQL directly from the model?** Generated text is untrusted input. Parsing checks its shape; the executor controls access and resource use. Correct JSON is not proof of safe or correct SQL.

**How do you know an answer is correct?** For selected questions, compare the executed result with an independently defined expected result. Check difficult cases using a small hand-calculated database fixture. Report failures, not just successful screenshots.

**What exactly does the evaluator score?** It compares returned columns by position, ignoring SQL output aliases. Monetary values use an absolute tolerance of 0.005 PLN; a whole-grosz difference fails. Row order matters except for category and status breakdowns, where duplicate counts still matter. Truncated results fail. Refusal scores check whether a refusal exists, so a person must still review whether its explanation is useful and correct.

**What would change for production?** Establish data-access policy, authentication, operational limits, monitoring, deployment controls, and stronger workload isolation appropriate to the database and users. The local synthetic-data demo does not implement those requirements.

For implementation questions, use the [Ollama Chat API](https://docs.ollama.com/api/chat), [SQLite authorizer documentation](https://www.sqlite.org/c3ref/set_authorizer.html), and [Python sqlite3 reference](https://docs.python.org/3/library/sqlite3.html).
