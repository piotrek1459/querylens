# QueryLens course report

Replace the prompts below with your actual observations. Keep failures and unverified parts visible; do not fill them with assumed results.

## 1. Objective

Explain the user problem in two or three sentences. State the supported domain and whether the course accepts using an existing model.

Example research question: **How reliably can a local language model translate shop analytics questions into correct, restricted read queries?**

## 2. Application design

Describe the question → structured plan → restricted execution → table/chart flow. Explain why the model proposes SQL while the application enforces execution rules.

Record the runtime and model configuration actually used:

| Item | Actual value |
| --- | --- |
| Python version | Fill in |
| SQLite version | Fill in |
| Operating system and machine | Fill in |
| Model name and version/tag | Fill in; “recorded” if no inference ran |
| Provider configuration | Fill in; omit secrets |
| Dataset version or generation settings | Fill in |
| Evaluation command and question set | Fill in |
| Date of measurement | Fill in |

## 3. Data and business semantics

Describe the four synthetic tables and their relationships. Define completed-order revenue, average order value, date handling, and currency. Explain why product price and recorded item price can differ.

State what the data cannot answer, including profit without cost information. Document any interpretation choices made for ambiguous questions.

## 4. Implementation decisions

Explain the choices that affect correctness, rather than listing every function:

- Why use structured model output?
- Which SQL operations, tables, and functions are allowed?
- How are execution work and returned rows bounded?
- What happens when the model is unavailable or returns invalid output?
- How does the interface distinguish recorded examples from live inference?

Include one correct query and one rejected or incorrect query with a short explanation.

## 5. Verification and evaluation

Keep application test results separate from model results.

| Check | Command or method | Observed outcome |
| --- | --- | --- |
| Application tests | `python3 -m unittest discover -s tests -v` | Fill in actual counts and failures |
| Recorded evaluation | `python3 -m querylens.evaluate --mode recorded --suite examples` | Fill in; this is not model accuracy |
| Live model evaluation | `python3 -m querylens.evaluate --mode ollama --suite holdout` | Fill in, or mark not run |
| Browser demonstration | Record the scenarios actually exercised | Fill in |

For model evaluation, define the denominator for every percentage. Distinguish valid SQL from a correct answer: a query can execute successfully and still count the wrong rows.

The supplied benchmark has 22 cases: 11 examples and 11 held-out paraphrases. The evaluator defaults to examples in recorded mode and holdout in Ollama mode. It reads `data/benchmark.json`, whose expected values are independently calculated by Python aggregation in `scripts/build_benchmark.py`, rather than the recorded SQL. A database fingerprint prevents scoring modified data against the original expected results.

Describe the comparison's practical limits: columns are compared by position, with output aliases ignored; numeric tolerance is an absolute 0.005 PLN, half a grosz; and truncated previews fail. Row order matters except for category and status breakdowns, which are compared as multisets, including duplicate counts. Refusal scoring checks status, not explanation quality. Review refusal and clarification explanations manually.

State which suite you actually ran. The held-out questions are paraphrases of the same small task set; success on them does not establish broad generalization. The software tests do not run a live model. If no live evaluation was run, say so explicitly and omit model accuracy claims.

| Question | Expected behavior/result | Observed behavior/result | Assessment and cause |
| --- | --- | --- | --- |
| Fill in | Fill in | Fill in | Fill in |

Report latency measurements only if actually collected. State whether they include model loading, generation, SQL execution, and network time.

## 6. Limitations and failure analysis

Describe at least one observed failure or a deliberately tested boundary. Do not infer general reliability from a few successful questions.

Consider semantic mistakes, unavailable data, unsupported questions, model latency, recorded-example coverage, and the boundary between a local demo and production access control.

## 7. Next experiment

Choose one concrete improvement and a test that would show whether it helped. Examples: a held-out paraphrase set, clearer business-rule context, or a new metric with an independently calculated fixture.

## 8. References and assistance

List the primary documentation and models you actually used. Describe third-party or AI assistance according to your course's academic rules. Cite model and software versions accurately; do not invent sources or claim to have trained a pretrained model.

Relevant primary references include the [Ollama Chat API](https://docs.ollama.com/api/chat), [SQLite SQL statement authorizer](https://www.sqlite.org/c3ref/set_authorizer.html), and [Python sqlite3 reference](https://docs.python.org/3/library/sqlite3.html). Explain which behavior each source helped you verify.
