"""The model proposes SQL; SQLite's authorizer enforces access independently."""

from dataclasses import dataclass
from pathlib import Path
import math
import sqlite3
import time

from .dataset import SCHEMA_SQL, seed_rows


ALLOWED_TABLES = frozenset({"customers", "products", "orders", "order_items"})
ALLOWED_FUNCTIONS = frozenset({
    "sum", "count", "avg", "min", "max", "round", "abs", "coalesce", "ifnull", "nullif",
    "strftime", "date", "datetime", "julianday", "substr", "substring", "lower", "upper",
    "length", "trim", "like", "glob", "total", "typeof", "cast",
})
MAX_SQL_LENGTH = 12000


class QueryRejected(ValueError):
    """The SQL is outside the application's allowed read-only policy."""


class QueryExecutionError(ValueError):
    """SQL failed to execute or exhausted its work budget."""


class ColumnError(QueryExecutionError):
    """A missing or ambiguous column can be corrected before any rows are read."""


@dataclass
class QueryResult:
    columns: list
    rows: list
    truncated: bool

    def as_dict(self):
        return {"columns": self.columns, "rows": self.rows, "row_count": len(self.rows),
                "truncated": self.truncated}


def initialize_database(path: Path):
    """Create the demo database once. Existing user files are never overwritten."""
    path = Path(path)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(SCHEMA_SQL)
        for table, rows in seed_rows().items():
            placeholders = ",".join("?" for _ in rows[0])
            con.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
        con.commit()
    finally:
        con.close()


def execute_readonly(path: Path, sql: str, *, row_limit=100, timeout_ms=750, step_limit=100000):
    if not isinstance(sql, str) or not sql.strip() or len(sql) > MAX_SQL_LENGTH:
        raise QueryRejected("Provide a non-empty SQL query of at most 12,000 characters.")
    if not 1 <= row_limit <= 1000 or timeout_ms <= 0 or step_limit <= 0:
        raise ValueError("Invalid execution limits.")
    deadline = time.monotonic() + timeout_ms / 1000
    denied = []
    steps = 0

    def authorize(action, arg1, arg2, database, source):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        # Older SQLite versions omit the database for implicit count(*) table reads.
        # ATTACH and temporary schema creation are denied, so only main can contain these tables.
        if action == sqlite3.SQLITE_READ and database in ("main", None) and arg1 in ALLOWED_TABLES:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in ALLOWED_FUNCTIONS:
            return sqlite3.SQLITE_OK
        # Recursive CTEs are deliberately excluded: bounded analytical SELECTs suffice here.
        denied.append(action)
        return sqlite3.SQLITE_DENY

    def interrupt():
        nonlocal steps
        steps += 100
        return int(steps >= step_limit or time.monotonic() >= deadline)

    uri = Path(path).resolve().as_uri() + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True, timeout=min(timeout_ms / 1000, 1))
    except sqlite3.Error as exc:
        raise QueryExecutionError("The demo database could not be opened read-only.") from exc
    try:
        con.execute("PRAGMA query_only = ON")
        # Available on newer Python builds. The function allowlist also denies allocations
        # such as randomblob/zeroblob on Python 3.10, which lacks setlimit().
        if hasattr(con, "setlimit"):
            con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1000000)
            con.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, MAX_SQL_LENGTH)
        con.set_authorizer(authorize)
        con.set_progress_handler(interrupt, 100)
        cursor = con.execute(sql)
        if cursor.description is None:
            raise QueryRejected("Only queries returning a result table are allowed.")
        columns = [description[0] for description in cursor.description]
        rows = cursor.fetchmany(row_limit + 1)
        for row in rows:
            for value in row:
                if isinstance(value, bytes) or (isinstance(value, float) and not math.isfinite(value)):
                    raise QueryExecutionError("The result contains a binary or non-finite value that cannot be displayed.")
        return QueryResult(columns, [list(row) for row in rows[:row_limit]], len(rows) > row_limit)
    except (sqlite3.Error, sqlite3.Warning) as exc:
        if denied or "one statement" in str(exc).lower() or "readonly" in str(exc).lower():
            raise QueryRejected("Only a single read-only query on the four demo tables is allowed.") from exc
        if "interrupted" in str(exc).lower() or "locked" in str(exc).lower():
            raise QueryExecutionError("Query exceeded the execution budget. Try a smaller aggregation.") from exc
        if str(exc).startswith(("no such column:", "ambiguous column name:")):
            raise ColumnError(str(exc)) from exc
        raise QueryExecutionError(f"SQLite could not execute this query: {exc}") from exc
    finally:
        con.close()
