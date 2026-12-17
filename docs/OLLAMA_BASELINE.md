# Live Ollama baseline

Measured on **17 December 2026** with `qwen2.5-coder:7b` on a MacBook Air M1 with 16 GB RAM. This report preserves the initial run. See the [before and after comparison](VALIDATION.md) for the follow-up experiment.

The [original JSON report](../artifacts/evaluation-ollama.json) contains every question, generated SQL query, expected and actual result, and observed latency. Its timestamp is `2026-12-17T10:49:36.984783+00:00`. The dataset fingerprint and temperature setting are recorded there.

To try the same questions on the current version, save a new report and keep the baseline intact.

```sh
python3 -m querylens.evaluate --mode ollama --suite holdout --output artifacts/my-holdout.json
```

| Measure | Observed result |
| --- | --- |
| Overall cases passed | 10 / 11 |
| Analytics queries executed successfully | 8 / 8 (100%) |
| Analytics answers matching expected results | 7 / 8 (87.5%) |
| Refusal/clarification checks passed | 3 / 3 (100%) |
| Median end-to-end latency | 8.85 seconds |
| 95th-percentile end-to-end latency | 25.83 seconds |

These results describe one small run. The refusal checks establish that SQL was withheld. Explanation quality needs a separate review. Latency includes planning and database execution. The first request took 25.83 seconds, including any time spent loading the model. The report lacks a model digest, Ollama version and detailed runtime configuration, which limits exact reproducibility.

## Why the average order value failed

> Give the mean completed basket value in PLN for every month, ordered from January to June.

The generated SQL runs successfully.

```sql
SELECT strftime('%Y-%m', ordered_at) AS month,
       AVG(quantity * unit_price_cents / 100.0) AS mean_basket_value
FROM orders
JOIN order_items ON orders.id = order_items.order_id
WHERE status = 'completed'
GROUP BY month
ORDER BY month
```

The join produces one row per order item. Averaging those rows answers a different question about item lines. An order with three lines contributes three observations.

January has PLN 14,664.40 in completed revenue, 59 item rows and 28 distinct completed orders.

| Calculation | January result |
| --- | --- |
| Revenue / item rows | PLN 248.55 — model result |
| Revenue / distinct completed orders | PLN 523.73 — expected result |

Counting distinct orders gives the requested monthly average.

```sql
ROUND(
    SUM(quantity * unit_price_cents) / 100.0
    / COUNT(DISTINCT orders.id),
    2
)
```

The existing business rules already specify this denominator, so this failure demonstrates that a model can overlook an explicit rule. Output validation and read-only execution do not establish analytical correctness.

## Follow-up experiment

The upgraded prompt illustrates two baskets with three item lines. A new review step also checks certain requests for one value. In the [follow-up run](../artifacts/holdout-after.json), the model produced the correct monthly amounts on its first attempt. The failed question informed the upgrade, so the repeat is a regression check. An independent experiment would use new questions chosen after the design is frozen.
