# QueryLens · Ask a database in plain English

**Course topic** · A natural-language analytics assistant that generates SQL, executes permitted read queries against a synthetic shop database, and presents the results as a table and chart.

## Problem and goal

A person may know the business question they want to ask without knowing SQL. QueryLens connects a question such as “Which product categories generate the most revenue?” to an inspectable SQL query and a result calculated by the database.

The project integrates a pretrained model. The central question is whether a worked example and a single opportunity to revise a query help the model distinguish orders from their individual items. The [evaluation](VALIDATION.md) measures accuracy and the associated time cost.

## What the demo includes

- A browser interface with sample questions, SQL, result tables, and charts.
- Synthetic Northstar Shop data covering January–June 2025.
- A local Ollama model for live question-to-SQL generation.
- A recorded mode for repeatable demonstrations without a running model.
- Refusal or clarification for unsupported, unsafe, and ambiguous questions.
- Automated application tests, independent reference results and a browser comparison of saved model runs.

Recorded mode selects a saved response for a known example question, then executes its SQL against the demo database. **It performs no model inference.** Use this mode to rehearse the [five-minute demonstration](DEMO.md).

## Architecture and mental model

```text
Question
   |
   v
Live language model or labeled recorded example
   |
   v
Structured plan or reason for withholding SQL
   |
   v
Validation and restricted SQLite execution
   |      ↳ At most one revision in live mode, checked again
   |
   v
Database result --> table and chart in the browser
```

The model proposes a query. The application and database enforce what can run. A prompt saying “only generate SELECT” can influence model behavior, but it cannot replace execution restrictions.

Each stage has a failure mode that can be tested independently.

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

- Currency is PLN. Price columns ending in `_cents` store integer grosz.
- Revenue is `SUM(quantity * unit_price_cents) / 100.0` for **completed orders only**.
- Use the price recorded on the order item at checkout.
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

The frozen [benchmark](../data/benchmark.json) contains **30 cases** across three suites. There are 11 examples, 11 paraphrases of those tasks and 8 additional questions about grouping, averages, limits and missing data. The [reference implementation](../scripts/build_benchmark.py) computes expected rows independently using Python aggregation. The evaluator reads those stored answers and checks the database fingerprint first.

Different SQL statements can produce the same correct result. The evaluator compares columns by position and ignores output aliases. Numeric values use an absolute tolerance of **0.005**, half a grosz for PLN, so a whole-grosz error fails. It rejects non-finite numbers, numeric strings in place of numbers, and truncated previews. Row order matters except for category and order-status breakdowns, which use unordered multiset comparison.

Recorded evaluation defaults to `examples`. Ollama defaults to `holdout`. Select `--suite challenge` for the additional questions. Both live suites informed development, so a separate set of fresh questions is needed to assess generalization.

Report the model, configuration, dataset, suite, errors and latency. A refusal passes when the assistant withholds SQL as expected. The upgraded evaluator scores the reason code separately. Read the explanations to judge whether they help the user.

## Scope and limitations

This local coursework application uses a fixed synthetic database. Read-only access limits modification. Sensitive data would require additional access controls and privacy review.

The initial scope excludes arbitrary database uploads, user accounts, multi-user deployment, and SQL writes. A model can still misunderstand a business question, select the wrong aggregation, or generate invalid SQL. Showing the query helps inspection but does not prove that it is correct.

## Three small learning extensions

1. Change the repeat-customer threshold from eight purchases to two. Write a small fixture that distinguishes completed purchases from orders of any status.
2. Add a seventh month to the dataset. Predict which tests should change and which tests should remain stable before running them.
3. Evaluate five new paraphrases with the live model. Classify each failure as planning, business-rule interpretation, SQL execution, or presentation.

## Primary documentation

- [Ollama: Chat API](https://docs.ollama.com/api/chat) — inspect the chat request, structured format, and non-streaming response fields.
- [SQLite: SQL statement authorizer](https://www.sqlite.org/c3ref/set_authorizer.html) — understand the authorization callback and allowed/denied operations.
- [Python: sqlite3](https://docs.python.org/3/library/sqlite3.html) — look for `set_authorizer`, `set_progress_handler`, and URI connections.
