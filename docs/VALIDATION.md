# Validation evidence

Application and browser checks were verified on **21 November 2026** in this workspace with Python 3.10.11, Node 22.21.1, and the installed Google Chrome. A live Ollama benchmark was subsequently run on **17 December 2026**.

| Check | Actual result | What it establishes |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -v` | **79 tests passed** | Database semantics/restrictions, provider contracts, local HTTP behavior, evaluator correctness |
| `python3 -m querylens.evaluate --mode recorded --output artifacts/evaluation-recorded.json` | **11 of 11 passed** | Fixed recorded examples produce expected results against the matching dataset |
| `node --check querylens/static/app.js` | Passed | JavaScript parses successfully |
| `node scripts/browser_smoke.mjs` | Passed | Actual browser interactions, desktop/mobile layout, refusal/error recovery, mode disclosure, and no uncaught exceptions or CSP violations |
| Live Ollama holdout evaluation | **10 of 11 passed** with `qwen2.5-coder:7b` | Seven of eight analytics answers matched expected rows; three of three refusal/clarification cases passed automated checks |

The automated model adapter tests use mocked HTTP responses. The browser model-error check simulates a 503 response in that browser only. Neither establishes live model quality.

The recorded benchmark report is saved at `artifacts/evaluation-recorded.json`. Its latency describes local recorded-plan lookup plus database execution; it is not language-model latency. Re-running the commands updates measured timing values.

Browser screenshots:

- [Desktop](../artifacts/querylens-desktop.png)
- [Mobile](../artifacts/querylens-mobile.png)

The [live evaluation report](../artifacts/evaluation-ollama.json) preserves the original generated SQL, observed rows, expected rows, and timings. See the [baseline analysis](OLLAMA_BASELINE.md) for the failed average-order query and measurement limits. To reproduce the live evaluation with Ollama running:

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/evaluation-ollama.json
```
