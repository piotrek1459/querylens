# QueryLens course report

Use the [measured results](VALIDATION.md) as a starting point. Identify which runs you conducted and record any differences in your own results.

## 1. Objective

Explain the user problem in two or three sentences. State the supported domain and whether the course accepts using an existing model.

**How reliably can a local language model translate shop analytics questions into correct, restricted read queries?**

## 2. Application design

Describe the question → structured plan → restricted execution → table/chart flow. Explain why the model proposes SQL while the application enforces execution rules.

Record the runtime and model configuration used in your experiment.

| Item | Actual value |
| --- | --- |
| Python version | Fill in |
| SQLite version | Fill in |
| Operating system and machine | Fill in |
| Model tag, digest and Ollama version | Fill in, or write “recorded” for a rehearsal |
| Provider configuration | Temperature and prompt hash, if available |
| Dataset version or generation settings | Fill in |
| Evaluation command and question set | Fill in |
| Date of measurement | Fill in |

## 3. Data and business semantics

Describe the four synthetic tables and their relationships. Define completed-order revenue, average order value, date handling, and currency. Explain why product price and recorded item price can differ.

State what the data cannot answer, including profit without cost information. Document any interpretation choices made for ambiguous questions.

## 4. Implementation decisions

Explain how these decisions affect correctness.

- Why use structured model output?
- Which SQL operations, tables, and functions are allowed?
- How are execution work and returned rows bounded?
- What happens when the model is unavailable or returns invalid output?
- What can trigger a correction, and how is the second query checked?
- How does the interface distinguish recorded examples from live inference?

Include one correct query and one rejected or incorrect query with a short explanation.

## 5. Verification and evaluation

Keep application test results separate from model results.

| Check | Command or method | Observed outcome |
| --- | --- | --- |
| Application tests | `python3 -m unittest discover -s tests -v` | Fill in actual counts and failures |
| Recorded examples | `python3 -m querylens.evaluate --mode recorded --suite examples` | Report separately from inference |
| Original live questions | `python3 -m querylens.evaluate --mode ollama --suite holdout` | Fill in, or mark not run |
| Additional live questions | `python3 -m querylens.evaluate --mode ollama --suite challenge` | Fill in, or mark not run |
| Browser demonstration | Record the scenarios actually exercised | Fill in |

For model evaluation, define the denominator for every percentage. A query can execute successfully and still count the wrong rows.

The supplied benchmark has 30 cases across 11 examples, 11 paraphrases and 8 challenge questions. The evaluator reads `data/benchmark.json`. Python aggregation in `scripts/build_benchmark.py` independently calculates the expected values. A database fingerprint prevents scoring modified data against the original expected results.

Document the scoring limits. Columns are compared by position, output aliases are ignored, and numeric tolerance is 0.005. Truncated previews fail. Row order matters except for category and status breakdowns, which are compared as multisets. Refusal status and reason codes are scored separately. Review the explanations manually.

Name each suite you ran. Both live suites informed development. Explain what you would need to test generalization and how you would keep those questions separate. If no live evaluation was run, state that explicitly.

| Question | Expected behavior/result | Observed behavior/result | Assessment and cause |
| --- | --- | --- | --- |
| Fill in | Fill in | Fill in | Fill in |

Report latency measurements only if actually collected. State whether they include model loading, generation, SQL execution, and network time.

## 6. Limitations and failure analysis

Describe at least one observed failure or a deliberately tested boundary. Do not infer general reliability from a few successful questions.

Consider semantic mistakes, unavailable data, unsupported questions, model latency, recorded-example coverage, and the boundary between a local demo and production access control.

## 7. Next experiment

Choose one concrete improvement and a test that would show whether it helped. For instance, compare the cost and benefit of a retry on fresh questions.

## 8. References and assistance

List the documentation, software versions and models you used. Describe third-party or AI assistance according to your course's academic rules.

Relevant primary references include the [Ollama Chat API](https://docs.ollama.com/api/chat), [SQLite SQL statement authorizer](https://www.sqlite.org/c3ref/set_authorizer.html), and [Python sqlite3 reference](https://docs.python.org/3/library/sqlite3.html). Explain which behavior each source helped you verify.
