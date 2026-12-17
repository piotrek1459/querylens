# Live Ollama baseline

Run on **17 December 2026** with `qwen2.5-coder:7b` on the user's MacBook Air M1 with 16 GB RAM. This is the initial live baseline, before any changes prompted by inspecting its failure.

The [original JSON report](../artifacts/evaluation-ollama.json) contains every question, generated SQL query, expected and actual result, and observed latency. Its timestamp is `2026-12-17T10:49:36.984783+00:00`. The dataset fingerprint and temperature setting are recorded there.

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/evaluation-ollama.json
```

| Measure | Observed result |
| --- | --- |
| Overall cases passed | 10 / 11 |
| Analytics queries executed successfully | 8 / 8 (100%) |
| Analytics answers matching expected results | 7 / 8 (87.5%) |
| Refusal/clarification checks passed | 3 / 3 (100%) |
| Median end-to-end latency | 8.85 seconds |
| 95th-percentile end-to-end latency | 25.83 seconds |

These are results from one small benchmark run. The refusal checks establish that SQL was withheld; they do not automatically assess explanation quality. The latency includes planning and database execution, without separating model loading from generation. The first request took 25.83 seconds; the report does not establish how much of that was model loading. Model digest, Ollama version, and detailed runtime context configuration were not captured, which limits exact reproducibility.

## Failed case: average order value

Question: “Give the mean completed basket value in PLN for every month, ordered from January to June.”

The model generated:

```sql
SELECT strftime('%Y-%m', ordered_at) AS month,
       AVG(quantity * unit_price_cents / 100.0) AS mean_basket_value
FROM orders
JOIN order_items ON orders.id = order_items.order_id
WHERE status = 'completed'
GROUP BY month
ORDER BY month
```

The join produces one row per order item. Averaging those rows calculates average item-line value, rather than average whole-order value. The query executed successfully and still answered the wrong question.

January has PLN 14,664.40 in completed revenue, 59 item rows, and 28 distinct completed orders:

| Calculation | January result |
| --- | --- |
| Revenue / item rows | PLN 248.55 — model result |
| Revenue / distinct completed orders | PLN 523.73 — expected result |

The correct monthly aggregate is:

```sql
ROUND(
    SUM(quantity * unit_price_cents) / 100.0
    / COUNT(DISTINCT orders.id),
    2
)
```

The existing business rules already specify this denominator, so this failure demonstrates that a model can overlook an explicit rule. Output validation and read-only execution do not establish analytical correctness.

## Next experiment

Preserve this report as the baseline. A future change can add a small order-versus-item example to the prompt, then compare its results with this run. Since the failed question has now been inspected, use fresh unseen questions to assess generalization. No prompt or model changes are included with this report.
