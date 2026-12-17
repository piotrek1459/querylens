"""Application orchestration, independent of HTTP and model implementation."""

from pathlib import Path
import re
import time

from .database import ColumnError, execute_readonly, initialize_database
from .dataset import BUSINESS_RULES, TABLES
from .examples import EXAMPLES
from .providers import OllamaProvider, RecordedProvider

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE = ROOT / "data" / "shop.sqlite3"
SAFETY = {"read_only": True, "row_limit": 100, "execution_budget_ms": 750}


class InputError(ValueError):
    pass


def review_result(question, sql, result):
    """Conservative hints for a second look, never an authorization or scoring rule."""
    # Only flag an explicit request for one overall value. Grouped averages are legitimate.
    if not re.search(r"\b(?:one|single) (?:number|count|value|figure)\b", question, re.I):
        return None
    if re.search(r"\b(?:each|per (?:month|year|country|customer|category|product|status)|grouped by)\b", question, re.I):
        return None
    if len(result.columns) != 1 or len(result.rows) != 1:
        return ("The request specifies a single value but the query returned multiple cells or no rows. "
                "For a count of qualifying groups, put GROUP BY and HAVING in a subquery "
                "and SELECT COUNT(*) from that subquery.")
    in_pln = re.search(r"\bPLN\b", question, re.I) and re.search(r"\b(?:unit_)?price_cents\b", sql, re.I)
    if in_pln and not re.search(r"\b(?:100(?:\.0+)?|0\.01)\b", sql):
        return ("The price is stored in integer grosz. Check the units. Convert to PLN by "
                "dividing by 100.0 and avoid integer division. Round the final result to two decimals.")
    if not re.search(r"\b(?:mean|average)\b", question, re.I):
        return None
    # A currency conversion alone cannot turn a sum into a mean. Leave unfamiliar
    # expressions alone and show the model both the original query and the concern.
    expression = re.sub(r"/\s*100(?:\.0+)?\b", "", sql)
    if (re.search(r"\bSUM\s*\(", sql, re.I) and "/" not in expression
            and not re.search(r"\b(?:AVG|COUNT)\s*\(", sql, re.I)):
        hint = "The request asks for a mean. SUM alone gives a total. Use AVG of the requested unit."
        if in_pln:
            hint += " Keep the currency conversion. Divide the average in grosz by 100.0 before rounding to two decimals."
        return hint
    return None


class Application:
    def __init__(self, database=DEFAULT_DATABASE, *, mode="recorded", base_url="http://127.0.0.1:11434",
                 model="qwen2.5-coder:7b", providers=None):
        if mode not in ("recorded", "ollama"):
            raise ValueError("Mode must be recorded or ollama.")
        self.database = Path(database)
        self.mode = mode
        self.model = model
        self.providers = providers if providers is not None else {
            "recorded": RecordedProvider(), "ollama": OllamaProvider(base_url, model),
        }
        initialize_database(self.database)

    def health(self):
        # This is application health, not a claim that the configured model is reachable.
        return {"status": "ok", "mode": self.mode, "model": self.model if self.mode == "ollama" else None}

    def catalog(self):
        counts = {table["name"]: execute_readonly(self.database, f"SELECT COUNT(*) FROM {table['name']}").rows[0][0]
                  for table in TABLES}
        metrics = execute_readonly(self.database, """
            SELECT ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0, 2),
                   COUNT(DISTINCT o.id),
                   ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0 / COUNT(DISTINCT o.id), 2)
            FROM orders o JOIN order_items i ON i.order_id = o.id WHERE o.status = 'completed'
        """).rows[0]
        return {
            "name": "Northstar Shop", "description": "A fictional shop for reproducible analytics experiments.",
            "currency": "PLN", "period": "January – June 2025", "counts": counts, "tables": TABLES,
            "examples": [{key: e[key] for key in ("id", "question", "category")} for e in EXAMPLES],
            "metrics": dict(zip(("revenue", "completed_orders", "average_order_value"), metrics)),
            "business_rules": BUSINESS_RULES,
        }

    def ask(self, question, mode=None):
        if not isinstance(question, str) or not question.strip() or len(question) > 1000:
            raise InputError("Enter a question between 1 and 1,000 characters.")
        selected_mode = self.mode if mode is None else mode
        if not isinstance(selected_mode, str) or selected_mode not in self.providers:
            raise InputError("Choose recorded or ollama mode.")
        started = time.perf_counter()
        provider = self.providers[selected_mode]
        plan = provider.generate(question.strip())
        planning_time = time.perf_counter() - started
        result = {"columns": [], "rows": [], "row_count": 0, "truncated": False}
        correction = None
        warning = None
        for attempt in range(2):
            if plan.sql is None:
                break
            problem = None
            try:
                table = execute_readonly(self.database, plan.sql)
            except ColumnError as exc:
                if selected_mode != "ollama" or attempt:
                    raise
                problem = str(exc)
            else:
                if selected_mode == "ollama":
                    problem = review_result(question, plan.sql, table)
                if not problem or attempt:
                    warning = problem
                    result = table.as_dict()
                    break
            # Only a column error or a consistency hint can reach this point.
            # Do not send query results to the model. Recheck the new SQL from scratch.
            correction = {"sql": plan.sql, "error": problem}
            retry_started = time.perf_counter()
            plan = provider.repair(question.strip(), plan, problem)
            planning_time += time.perf_counter() - retry_started
        chart = plan.chart
        if chart and (chart["label"] not in result["columns"] or chart["value"] not in result["columns"]):
            # The result is still useful if a model makes a mistake in optional chart metadata.
            chart = None
        return {
            "status": "ok" if plan.sql is not None else "refused", "question": question.strip(),
            "mode": selected_mode, "model": provider.model, "sql": plan.sql,
            "explanation": plan.explanation, "reason": plan.reason, **result, "chart": chart,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "planning_ms": round(planning_time * 1000, 2), "correction": correction, "warning": warning,
            "safety": dict(SAFETY),
        }
