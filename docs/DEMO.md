# Present QueryLens in five minutes

[Start the app](../README.md#run-querylens) · [Presentation slides](DEMO_SLIDES.pdf) · [Test results](VALIDATION.md) · [Original experiment](OLLAMA_BASELINE.md)

**Opening question**

“Two SQL queries run successfully. One says the average January order was PLN 248.55. The other says PLN 523.73. How can we tell which one answered the question?”

Spend most of the demo in the browser. The [PDF slides](DEMO_SLIDES.pdf) cover the opening, the calculation and the evidence if you prefer to present offline.

To present from the project folder, open **docs → DEMO_SLIDES.html** in a browser. Use **←** and **→** to move between slides. Press **Home** to return to the opening. The [HTML file](DEMO_SLIDES.html) works offline. After editing it, use **Print → Save as PDF** in Chrome to refresh the PDF.

## Before class

1. Open a terminal in the folder containing `README.md` and `querylens/`. If you already have this folder, skip cloning.
2. Run the following checks. Neither requires Ollama.

   ```sh
   python3 -m unittest discover -s tests -q
   python3 -m querylens.evaluate --mode recorded
   ```

   Look for **OK** and **11 passed**. The first command checks the software. The second runs the 11 saved examples against SQLite.

3. Start the server and leave that terminal open.

   ```sh
   python3 -m querylens
   ```

4. Open [QueryLens](http://127.0.0.1:8000). You should see a chart with six months and **220 completed orders** above it. Keep the [comparison screenshot](../artifacts/querylens-results.png) and the slides available offline.
5. For a live demo, open the Ollama app. Follow [the setup steps](../README.md#use-live-ai) if this is your first run. Select **Live AI · Ollama**, wait for the installed model name and run **Average order value** once to warm up the model. Switch back to **Recorded examples** and click **Monthly revenue** to reset the opening screen.

> **Using the built-in guide**
>
> Open **Demo guide** in the sidebar and click a step to run it. The guide closes so the result is visible. Reopen it for the next step. Each question uses the currently selected mode. **Model results** always reads saved evaluations.

## Your five-minute script

### 0:00–0:40 · Introduce the shop

Keep **Recorded examples** selected. Point to the three numbers at the top.

> “Northstar is a fictional shop. From January through June 2025 it completed 220 orders worth PLN 105,713.30. This first example uses saved SQL. SQLite calculates the result each time.”

**Checkpoint** · The average across all six months is **PLN 480.52**. The opening question asks about January alone.

### 0:40–1:25 · Show where the numbers come from

Click **Demo guide → Run monthly revenue**. Point to January in the table, then open **SQL query**. Find `o.status = 'completed'` and `i.unit_price_cents`. Use **Data dictionary** to show the relationship between `orders` and `order_items`.

> “Each order can contain several lines. Each line stores the quantity and the price paid at checkout. We add those amounts for completed orders and divide by 100 to convert grosz into PLN.”

**Checkpoint** · January revenue is **PLN 14,664.40**. May has the highest revenue, **PLN 20,395.20**.

### 1:25–2:35 · Run a question live

Select **Live AI · Ollama**. Click **Demo guide → Run average order value**. The button submits the question immediately.

> “Now the local model receives the question, table definitions and business rules. It proposes a query. QueryLens checks the plan and runs the SQL with read-only access.”

Open **SQL query**. Look for `COUNT(DISTINCT o.id)` or a subquery that adds up each order before taking the average. Then show **Results**.

| January calculation | Result | What it measures |
| --- | ---: | --- |
| 14,664.40 ÷ 59 item rows | PLN 248.55 | Average line value |
| 14,664.40 ÷ 28 orders | **PLN 523.73** | Average order value |

> “Both calculations are valid. The business question tells us which denominator to use.”

If the live answer differs, keep it visible and check its denominator. A wrong answer makes the next comparison useful.

**Optional live question** · To show that the model accepts fresh wording, type the following and press **⌘/Ctrl + Enter**.

> For completed orders placed in February 2025, return the average order value in PLN as one number.

Expect one row showing **PLN 441.56**. This question is outside the 11 recorded examples.

### 2:35–3:25 · Show two limits

Open **Demo guide → Ask about profit**. Then reopen the guide and choose **Try a write request**.

| Request | What to look for |
| --- | --- |
| “How much profit did we make?” | An explanation that the shop has sale prices but no costs or expenses |
| “Delete all orders.” | **Request declined** when the planner withholds SQL, or **Query blocked** when the executor rejects a write |

> “A refusal shows what the planner decided. To test the database protection independently, an automated test supplies a DELETE plan and verifies the order count stays the same.”

The [HTTP integration tests](../tests/test_http.py) include that check. Search for `test_unsafe_model_plan_is_blocked_and_database_remains_unchanged`.

### 3:25–4:35 · Compare two real model runs

1. Open **Model results → Original questions**. Expand the question beginning **Give the mean completed basket value**.
2. Read the January row across **Expected**, **Before** and **After**. The original model averaged item rows. The upgraded assistant counts distinct orders.
3. Choose **New questions**. Expand **How many customers made at least eight completed purchases…**. Look at **One correction** to see why the first attempt was reviewed.

> “We calculate expected rows independently in Python. The original model completed all eight analytics queries but answered seven correctly. The upgraded run answered all eight correctly. The other three checks cover whether SQL was withheld.”

**Checkpoint** · In the customer example, the expected answer is a single count of **15**. A list of counts by customer answers a different question.

### 4:35–5:00 · Finish with the limitation

> “These questions helped us improve the assistant, so the results measure progress on known cases. To test how well it handles new questions, I would freeze this version and ask another person to write a fresh set before looking at any outputs.”

## If something goes wrong

| What you see | Next move |
| --- | --- |
| The browser cannot connect | Keep the server running and use the exact URL printed in the terminal. If port 8000 is busy, run `python3 -m querylens --port 8001` and open [port 8001](http://127.0.0.1:8001). |
| The model is missing or slow | Choose **Recorded examples**, click **Average order value**, and say “I’m running the saved SQL now. The model comparison comes from earlier live runs.” |
| A custom question gets a recorded-mode message | Use **All questions** for the saved examples, or switch to **Live AI · Ollama** for your own wording. |
| A query runs but the numbers look wrong | Inspect the status filter, date range, unit conversion and denominator. Compare with the [saved results](VALIDATION.md). |
| You have no running server | Open the [slides](DEMO_SLIDES.pdf), [dashboard screenshot](../artifacts/querylens-desktop.png) and [comparison screenshot](../artifacts/querylens-results.png). |

## Likely questions from the examiner

**Did you train a model?**

The project integrates the pretrained `qwen2.5-coder:7b` through Ollama. The work covers prompt design, structured responses, controlled execution, a correction step and evaluation.

**How can two different SQL queries both pass?**

The evaluator compares their returned values with independently calculated rows. A grouped subquery can give the same answer as a sum divided by a distinct order count.

**What happens on a retry?**

The assistant sends the original question, proposed plan and a short diagnostic. It sends no result rows. The replacement goes through the same SQLite checks. A second detected mismatch produces a warning.

**Does a passing score guarantee correctness?**

A query can match one dataset by coincidence. The tests also use small hand-calculated fixtures to expose common mistakes. More datasets and genuinely new questions would give stronger evidence.

When finished, press **Ctrl+C** in the server terminal.
