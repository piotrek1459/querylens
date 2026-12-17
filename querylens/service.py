"""Application orchestration, independent of HTTP and model implementation."""

from pathlib import Path
import time

from .database import execute_readonly, initialize_database
from .dataset import BUSINESS_RULES, TABLES
from .examples import EXAMPLES
from .providers import OllamaProvider, RecordedProvider

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE = ROOT / "data" / "shop.sqlite3"
SAFETY = {"read_only": True, "row_limit": 100, "execution_budget_ms": 750}


class InputError(ValueError):
    pass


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
        result = {"columns": [], "rows": [], "row_count": 0, "truncated": False}
        if plan.sql is not None:
            result = execute_readonly(self.database, plan.sql).as_dict()
        chart = plan.chart
        if chart and (chart["label"] not in result["columns"] or chart["value"] not in result["columns"]):
            # The result is still useful if a model makes a mistake in optional chart metadata.
            chart = None
        return {
            "status": "ok" if plan.sql is not None else "refused", "question": question.strip(),
            "mode": selected_mode, "model": provider.model, "sql": plan.sql,
            "explanation": plan.explanation, **result, "chart": chart,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2), "safety": dict(SAFETY),
        }
