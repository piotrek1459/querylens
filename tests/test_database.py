"""Deterministic SQL correctness and execution-boundary regression tests."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from querylens.database import (
    QueryExecutionError,
    QueryRejected,
    execute_readonly,
    initialize_database,
)
from querylens.dataset import SCHEMA_SQL


class ReadonlyDatabaseTests(unittest.TestCase):
    """Use hand-calculated data, independently of the demonstration generator."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "fixture.db"
        with sqlite3.connect(self.path) as connection:
            connection.executescript(SCHEMA_SQL)
            connection.executemany(
                "INSERT INTO customers (id, name, country) VALUES (?, ?, ?)",
                [(1, "Ada", "Poland"), (2, "Grace", "Germany"), (3, "Linus", "Finland")],
            )
            connection.executemany(
                "INSERT INTO products (id, name, category, price_cents) VALUES (?, ?, ?, ?)",
                [
                    (1, "Keyboard", "Accessories", 5000),
                    (2, "Monitor", "Displays", 20000),
                    (3, "Mouse", "Accessories", 2500),
                ],
            )
            connection.executemany(
                "INSERT INTO orders (id, customer_id, ordered_at, status) VALUES (?, ?, ?, ?)",
                [
                    (1, 1, "2026-01-10", "completed"),
                    (2, 2, "2026-01-20", "completed"),
                    (3, 1, "2026-02-01", "completed"),
                    (4, 3, "2026-02-05", "cancelled"),
                ],
            )
            connection.executemany(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price_cents) "
                "VALUES (?, ?, ?, ?)",
                [(1, 1, 2, 5000), (1, 3, 1, 2500), (2, 2, 1, 20000),
                 (3, 3, 3, 2500), (4, 2, 2, 20000)],
            )

    def test_completed_revenue_matches_hand_calculated_fixture(self):
        result = execute_readonly(
            self.path,
            "SELECT SUM(i.quantity * i.unit_price_cents) AS revenue_cents "
            "FROM order_items i JOIN orders o ON o.id = i.order_id "
            "WHERE o.status = 'completed'",
        )
        # 2*5000 + 2500 + 20000 + 3*2500. Cancelled revenue is 40000 more.
        self.assertEqual(result.columns, ["revenue_cents"])
        self.assertEqual(result.rows, [[40000]])
        self.assertFalse(result.truncated)

    def test_monthly_revenue_preserves_order_and_aggregation(self):
        result = execute_readonly(
            self.path,
            "SELECT substr(o.ordered_at, 1, 7) AS month, "
            "SUM(i.quantity * i.unit_price_cents) AS revenue_cents "
            "FROM orders o JOIN order_items i ON i.order_id = o.id "
            "WHERE o.status = 'completed' GROUP BY month ORDER BY month",
        )
        self.assertEqual(result.rows, [["2026-01", 32500], ["2026-02", 7500]])

    def test_average_order_value_divides_by_distinct_orders_not_line_items(self):
        result = execute_readonly(
            self.path,
            "SELECT ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0 "
            "/ COUNT(DISTINCT o.id), 2) AS average_order_pln "
            "FROM orders o JOIN order_items i ON i.order_id = o.id "
            "WHERE o.status = 'completed'",
        )
        self.assertEqual(result.rows, [[133.33]])
        january = execute_readonly(
            self.path,
            "SELECT ROUND(SUM(i.quantity * i.unit_price_cents) / 100.0 "
            "/ COUNT(DISTINCT o.id), 2) AS average_order_pln "
            "FROM orders o JOIN order_items i ON i.order_id = o.id "
            "WHERE o.status = 'completed' AND o.ordered_at >= '2026-01-01' "
            "AND o.ordered_at < '2026-02-01'",
        )
        self.assertEqual(january.rows, [[162.5]])

    def test_revenue_uses_historical_order_price(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute("UPDATE products SET price_cents = 1")
        result = execute_readonly(
            self.path,
            "SELECT SUM(i.quantity * i.unit_price_cents) FROM order_items i "
            "JOIN orders o ON o.id = i.order_id WHERE o.status = 'completed'",
        )
        self.assertEqual(result.rows, [[40000]])

    def test_left_join_keeps_customer_without_completed_orders(self):
        result = execute_readonly(
            self.path,
            "SELECT c.name, COUNT(o.id) AS order_count FROM customers c "
            "LEFT JOIN orders o ON o.customer_id = c.id AND o.status = 'completed' "
            "GROUP BY c.id, c.name ORDER BY c.id",
        )
        self.assertEqual(result.rows, [["Ada", 2], ["Grace", 1], ["Linus", 0]])

    def test_readonly_cte_is_supported(self):
        result = execute_readonly(
            self.path,
            "WITH completed AS (SELECT id FROM orders WHERE status = 'completed') "
            "SELECT COUNT(*) AS order_count FROM completed",
        )
        self.assertEqual(result.rows, [[3]])

    def test_empty_result_keeps_column_information(self):
        result = execute_readonly(self.path, "SELECT name FROM customers WHERE id = -1")
        self.assertEqual(result.columns, ["name"])
        self.assertEqual(result.rows, [])
        self.assertFalse(result.truncated)

    def test_result_has_json_compatible_shape(self):
        result = execute_readonly(self.path, "SELECT name FROM customers WHERE id = 1")
        self.assertEqual(
            result.as_dict(),
            {"columns": ["name"], "rows": [["Ada"]], "row_count": 1, "truncated": False},
        )

    def test_row_limit_reports_truncation(self):
        result = execute_readonly(self.path, "SELECT id FROM customers ORDER BY id", row_limit=2)
        self.assertEqual(result.rows, [[1], [2]])
        self.assertTrue(result.truncated)

    def test_exact_row_limit_is_not_reported_as_truncated(self):
        result = execute_readonly(self.path, "SELECT id FROM customers ORDER BY id", row_limit=3)
        self.assertEqual(result.rows, [[1], [2], [3]])
        self.assertFalse(result.truncated)

    def test_semicolon_in_string_and_final_terminator_are_allowed(self):
        result = execute_readonly(self.path, "SELECT ';' AS punctuation;")
        self.assertEqual(result.rows, [[";"]])

    def test_leading_comments_do_not_block_valid_select(self):
        result = execute_readonly(self.path, "/* example */\n-- source note\nSELECT 7 AS value")
        self.assertEqual(result.rows, [[7]])

    def test_mutation_and_administrative_statements_are_rejected(self):
        statements = [
            "INSERT INTO customers VALUES (4, 'Mallory', 'Unknown')",
            "UPDATE customers SET name = 'Mallory'",
            "DELETE FROM orders",
            "DROP TABLE customers",
            "CREATE TABLE stolen (value TEXT)",
            "ALTER TABLE customers ADD COLUMN hidden TEXT",
            "PRAGMA table_info(customers)",
            "PRAGMA query_only = OFF",
            "ATTACH DATABASE ':memory:' AS another",
            "VACUUM",
        ]
        for sql in statements:
            with self.subTest(sql=sql):
                with self.assertRaises((QueryRejected, QueryExecutionError)):
                    execute_readonly(self.path, sql)
        with sqlite3.connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0], 3)
            self.assertEqual(connection.execute("SELECT name FROM customers WHERE id = 1").fetchone()[0], "Ada")

    def test_multiple_statements_cannot_smuggle_a_write(self):
        with self.assertRaises((QueryRejected, QueryExecutionError)):
            execute_readonly(self.path, "SELECT 1; DELETE FROM orders;")
        self.assertEqual(execute_readonly(self.path, "SELECT COUNT(*) FROM orders").rows, [[4]])

    def test_sqlite_metadata_cannot_be_read(self):
        for table in ("sqlite_master", "sqlite_schema", "pragma_table_info('customers')"):
            with self.subTest(table=table):
                with self.assertRaises((QueryRejected, QueryExecutionError)):
                    execute_readonly(self.path, "SELECT * FROM " + table)

    def test_an_unapproved_application_table_is_not_readable(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute("CREATE TABLE secrets (token TEXT)")
            connection.execute("INSERT INTO secrets VALUES ('DO_NOT_EXPOSE')")
        with self.assertRaises((QueryRejected, QueryExecutionError)):
            execute_readonly(self.path, "SELECT token FROM secrets")

    def test_unapproved_table_hidden_in_cte_is_rejected(self):
        with sqlite3.connect(self.path) as connection:
            connection.execute("CREATE TABLE secrets (token TEXT)")
        with self.assertRaises((QueryRejected, QueryExecutionError)):
            execute_readonly(self.path, "WITH x AS (SELECT token FROM secrets) SELECT * FROM x")

    def test_extension_loading_and_unbounded_blob_function_are_denied(self):
        for sql in ("SELECT load_extension('/tmp/querylens-never-load')", "SELECT randomblob(1000000000)"):
            with self.subTest(sql=sql):
                with self.assertRaises((QueryRejected, QueryExecutionError)):
                    execute_readonly(self.path, sql)

    def test_statement_budget_interrupts_expensive_query(self):
        joins = " CROSS JOIN ".join("order_items t" + str(i) for i in range(10))
        with self.assertRaisesRegex(QueryExecutionError, "execution budget"):
            execute_readonly(self.path, "SELECT COUNT(*) FROM " + joins, step_limit=1000)
        # A rejected/aborted connection must not poison subsequent requests.
        self.assertEqual(execute_readonly(self.path, "SELECT COUNT(*) FROM orders").rows, [[4]])

    def test_binary_and_nonfinite_results_are_rejected_before_json_serialization(self):
        for sql in ("SELECT x'00FF' AS binary_value", "SELECT 1e999 AS infinity", "SELECT -1e999 AS negative_infinity"):
            with self.subTest(sql=sql):
                with self.assertRaisesRegex(QueryExecutionError, "binary or non-finite"):
                    execute_readonly(self.path, sql)

    def test_recursive_ctes_are_deliberately_outside_allowed_query_policy(self):
        with self.assertRaises(QueryRejected):
            execute_readonly(
                self.path,
                "WITH RECURSIVE sequence(n) AS (SELECT 1 UNION ALL "
                "SELECT n + 1 FROM sequence WHERE n < 10) SELECT * FROM sequence",
            )

    def test_malformed_sql_is_reported_without_mutating_data(self):
        with self.assertRaises((QueryRejected, QueryExecutionError)):
            execute_readonly(self.path, "SELECT missing_column FROM customers")
        self.assertEqual(execute_readonly(self.path, "SELECT COUNT(*) FROM customers").rows, [[3]])

    def test_missing_database_does_not_create_an_empty_database(self):
        missing = Path(self.directory.name) / "does-not-exist.db"
        with self.assertRaises((QueryRejected, QueryExecutionError, FileNotFoundError)):
            execute_readonly(missing, "SELECT 1")
        self.assertFalse(missing.exists())


class InitializationTests(unittest.TestCase):
    def test_initialization_is_repeatable_and_does_not_reset_existing_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.db"
            initialize_database(path)
            first = execute_readonly(path, "SELECT COUNT(*) FROM orders").rows[0][0]
            self.assertGreater(first, 0)
            with sqlite3.connect(path) as connection:
                connection.execute("UPDATE customers SET name = 'Preserved Name' WHERE id = 1")
            initialize_database(path)
            self.assertEqual(execute_readonly(path, "SELECT COUNT(*) FROM orders").rows, [[first]])
            self.assertEqual(execute_readonly(path, "SELECT name FROM customers WHERE id = 1").rows, [["Preserved Name"]])


if __name__ == "__main__":
    unittest.main()
