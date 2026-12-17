# Validation evidence

Verified on **21 November 2026** in this workspace with Python 3.10.11, Node 22.21.1, and the installed Google Chrome.

| Check | Actual result | What it establishes |
| --- | --- | --- |
| `python3 -m unittest discover -s tests -v` | **79 tests passed** | Database semantics/restrictions, provider contracts, local HTTP behavior, evaluator correctness |
| `python3 -m querylens.evaluate --mode recorded --output artifacts/evaluation-recorded.json` | **11 of 11 passed** | Fixed recorded examples produce expected results against the matching dataset |
| `node --check querylens/static/app.js` | Passed | JavaScript parses successfully |
| `node scripts/browser_smoke.mjs` | Passed | Actual browser interactions, desktop/mobile layout, refusal/error recovery, mode disclosure, and no uncaught exceptions or CSP violations |
| Live Ollama inference | **Not run: Ollama is not installed in this environment** | No live model accuracy or inference performance is claimed |

The automated model adapter tests use mocked HTTP responses. The browser model-error check simulates a 503 response in that browser only. Neither establishes live model quality.

The recorded benchmark report is saved at `artifacts/evaluation-recorded.json`. Its latency describes local recorded-plan lookup plus database execution; it is not language-model latency. Re-running the commands updates measured timing values.

Browser screenshots:

- [Desktop](../artifacts/querylens-desktop.png)
- [Mobile](../artifacts/querylens-mobile.png)

Before submitting a report with AI performance results, install the chosen model, run the separate holdout suite, inspect incorrect SQL and refusals, and record that model's configuration:

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/evaluation-ollama.json
```
