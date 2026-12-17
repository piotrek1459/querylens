# QueryLens: Ask a Database in Plain English

**Proposed course topic:** A natural-language analytics assistant that generates SQL, executes permitted read queries against a synthetic shop database, and presents the results as a table and chart.

## Problem and goal

A person may know the business question they want to ask without knowing SQL. QueryLens connects a question such as “Which product categories generate the most revenue?” to an inspectable SQL query and a result calculated by the database.

The project demonstrates an AI application's full path: model input, structured output, validation, controlled execution, useful presentation, and evaluation. It uses an existing language model; it does not claim to train one. Confirm that this meets the course requirements before treating it as the final submission.

## What the demo includes

- A browser interface with sample questions, SQL, result tables, and charts.
- Synthetic Northstar Shop data covering January–June 2025.
- A local Ollama model for live question-to-SQL generation.
- A recorded mode for repeatable demonstrations without a running model.
- Refusal or clarification for unsupported, unsafe, and ambiguous questions.
- Automated application tests and a separate question-based evaluation runner.

Recorded mode selects a saved response for a known example question, then executes its SQL against the real demo database. **It performs no model inference.** Its results verify the recorded demonstration path, not model quality.

## Architecture and mental model

```text
Question
   |
   v
Planner: live language model OR explicitly labeled recorded example
   |
   v
Structured plan: SQL, explanation, optional chart description
   |
   v
Validation and restricted SQLite execution
   |
   v
Database result --> table and chart in the browser
```

The model proposes a query. The application and database enforce what can run. A prompt saying “only generate SELECT” can influence model behavior, but it cannot replace execution restrictions.

Keep these responsibilities separate:

| Component | Responsibility | Typical failure |
| --- | --- | --- |
| Planner | Translate a question using schema and business rules | Plausible SQL with the wrong meaning |
| Plan parser | Check the response's structure and types | Malformed or unexpected model output |
| Query executor | Restrict access and bound execution | Forbidden SQL or an expensive query |
| SQLite | Calculate the actual result | Invalid column or SQL syntax |
| Interface | Present results and disclose the selected mode | Misleading empty, loading, or error state |
| Evaluation | Compare behavior with independent expectations | A test accepting the same mistake as the implementation |

## Dataset and business rules

The four related tables are `customers`, `products`, `orders`, and `order_items`. The data is synthetic, so it can be shared with the project and reproduced for a presentation.

- Currency is PLN. Stored monetary values are integer cents.
- Revenue is `SUM(quantity * unit_price_cents) / 100.0` for **completed orders only**.
- Use the order item's recorded price, rather than the product's current price.
- Average order value is completed-order revenue divided by the number of **distinct completed orders**.
- The reporting date is `orders.ordered_at`.
- Cancelled and pending orders do not contribute to completed-order revenue.
- Profit cannot be calculated because costs are not supplied.
- A request such as “What is our revenue?” needs an agreed period or clarification.

## Evaluation plan

Application tests answer “Does the software enforce its contract?” Model evaluation answers “Does this model answer these questions correctly?” Report them separately.

| Evaluation layer | Evidence to collect |
| --- | --- |
| Known database fixture | Independently hand-calculated totals, joins, and cancellation behavior |
| Execution restrictions | Rejection of writes, forbidden access, multiple statements, and excessive work |
| Provider contract | Valid plans, malformed responses, connection failure, and refusal handling |
| Question evaluation | Generated result sets versus expected result sets, including refusals |
| Browser demonstration | Sample question, chart, SQL, loading state, and failure presentation |

The frozen benchmark in `data/benchmark.json` contains **22 cases: 11 example questions and 11 held-out paraphrases**. The expected rows are computed independently using Python aggregation in `scripts/build_benchmark.py`, rather than executing the recorded SQL. The normal evaluator reads the frozen file; it does not regenerate expectations. A database fingerprint rejects scoring against modified demo data.

Compare query results rather than exact SQL strings: different SQL can answer the same question correctly. The evaluator compares columns by position and ignores output aliases. Numeric values use an absolute tolerance of **0.005 PLN**, half a grosz, so a whole-grosz error fails. Non-finite numbers and coercions from strings or booleans do not count as matching numeric answers. Row order is significant except for category and order-status breakdowns, which use unordered multiset comparison. Sorting quality for those two breakdowns is therefore not scored. Truncated previews do not pass as complete answers.

Recorded evaluation defaults to the `examples` suite. Ollama evaluation defaults to the `holdout` suite; choose either explicitly with `--suite`. The held-out wording is absent from the recorded examples and model prompt, but the cases cover the same small set of analytics tasks. They do not establish broad generalization.

Report model name, configuration, dataset, question set, failure count, and latency. The evaluator checks refusal presence, **not the quality of the refusal or clarification explanation**; review those manually. Do not describe recorded-mode accuracy as AI accuracy. Automated provider tests can verify request handling without running a real model; live model behavior must be measured separately.

## Scope and limitations

This is a local coursework application for a fixed synthetic database. It is not a permission system for arbitrary production databases. Read-only access prevents modification; it does not by itself prevent disclosure of readable data or incorrect analysis.

The initial scope excludes arbitrary database uploads, user accounts, multi-user deployment, and SQL writes. A model can still misunderstand a business question, select the wrong aggregation, or generate invalid SQL. Showing the query helps inspection but does not prove that it is correct.

## Three small learning extensions

1. Add a query for repeat customers. First define whether “repeat” means two completed orders or two orders of any status; write a small fixture that distinguishes the definitions.
2. Add a seventh month to the dataset. Predict which tests should change and which tests should remain stable before running them.
3. Evaluate five new paraphrases with the live model. Classify each failure as planning, business-rule interpretation, SQL execution, or presentation.

## Primary documentation

- [Ollama: Chat API](https://docs.ollama.com/api/chat) — inspect the chat request, structured format, and non-streaming response fields.
- [SQLite: SQL statement authorizer](https://www.sqlite.org/c3ref/set_authorizer.html) — understand the authorization callback and allowed/denied operations.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html) — look for `set_authorizer`, `set_progress_handler`, and URI connections.
