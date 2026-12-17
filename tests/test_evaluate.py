"""Verify that evaluation scores executed answers rather than plausible SQL."""

import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from querylens.database import execute_readonly
from querylens.evaluate import cells_equal, evaluate, rows_equal
from querylens.providers import Plan, ProviderError
from querylens.server import REPORTS
from querylens.service import Application, ROOT


class ResultComparisonTests(unittest.TestCase):
    def test_numeric_comparison_allows_rounding_without_coercing_other_types(self):
        self.assertTrue(cells_equal(523.73, 523.734))
        self.assertTrue(cells_equal(28, 28.0))
        self.assertFalse(cells_equal(523.73, 523.74))
        for actual, expected in ((1, True), (False, 0), (28, "28"), ("1.00", 1.0)):
            with self.subTest(actual=actual, expected=expected):
                self.assertFalse(cells_equal(actual, expected))

    def test_nonfinite_numbers_never_count_as_correct_numeric_answers(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value):
                self.assertFalse(cells_equal(value, value))
                self.assertFalse(cells_equal(value, 0))
                self.assertFalse(cells_equal(0, value))

    def test_ordered_results_require_the_requested_sequence(self):
        expected = [["2025-01", 10.0], ["2025-02", 20.0]]
        self.assertTrue(rows_equal(expected, expected))
        self.assertFalse(rows_equal(list(reversed(expected)), expected))
        self.assertTrue(rows_equal(list(reversed(expected)), expected, ordered=False))

    def test_unordered_results_preserve_duplicate_counts(self):
        expected = [["A", 10], ["A", 10], ["B", 20]]
        self.assertTrue(rows_equal([["B", 20], ["A", 10], ["A", 10]], expected, ordered=False))
        self.assertFalse(rows_equal([["B", 20], ["B", 20], ["A", 10]], expected, ordered=False))
        self.assertFalse(rows_equal([["B", 20], ["A", 10]], expected, ordered=False))

    def test_unordered_numeric_results_find_a_valid_pairing_within_tolerance(self):
        # Greedily matching .01 to 0 would wrongly leave 0 unmatched against .02.
        self.assertTrue(rows_equal([[0.01], [0.0]], [[0.0], [0.02]], ordered=False, tolerance=0.011))
        self.assertTrue(rows_equal([[0.0], [0.01]], [[0.02], [0.0]], ordered=False, tolerance=0.011))

    def test_result_shape_and_null_values_are_significant(self):
        self.assertTrue(rows_equal([[None, "missing"]], [[None, "missing"]]))
        self.assertFalse(rows_equal([[None]], [[0]]))
        self.assertFalse(rows_equal([[1, 2]], [[1]]))
        self.assertFalse(rows_equal([], [[None]]))


class EvaluationPipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.benchmark = json.loads((ROOT / "data" / "benchmark.json").read_text())

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.application = Application(Path(self.directory.name) / "demo.sqlite3")

    def one_case(self, case_id):
        result = dict(self.benchmark)
        result["cases"] = [case for case in self.benchmark["cases"] if case["id"] == case_id]
        self.assertEqual(len(result["cases"]), 1)
        return result

    def test_recorded_pipeline_matches_all_frozen_examples_without_claiming_ai_accuracy(self):
        report = evaluate(self.application, "examples", self.benchmark)
        self.assertEqual(report["summary"]["total"], 11)
        self.assertEqual(report["summary"]["passed"], 11)
        self.assertEqual(report["summary"]["failed"], 0)
        self.assertEqual(report["summary"]["query_execution_rate"], 1)
        self.assertEqual(report["summary"]["result_accuracy"], 1)
        self.assertEqual(report["summary"]["refusal_accuracy"], 1)
        self.assertEqual(report["mode"], "recorded")
        self.assertIsNone(report["model"])
        self.assertIsNone(report["temperature"])
        self.assertIn("No model inference", report["interpretation"])
        self.assertIn("No model inference or AI accuracy measurement", report["interpretation"])

    def test_modified_database_is_rejected_before_a_planner_is_called(self):
        with sqlite3.connect(self.application.database) as connection:
            connection.execute("UPDATE products SET price_cents = price_cents + 1 WHERE id = 1")
        with patch.object(self.application.providers["recorded"], "generate") as generate:
            with self.assertRaisesRegex(ValueError, "does not match this benchmark"):
                evaluate(self.application, "examples", self.benchmark)
        generate.assert_not_called()

    def test_published_comparisons_replay_against_the_frozen_dataset(self):
        for filename in REPORTS.values():
            report = json.loads((ROOT / "artifacts" / filename).read_text())
            self.assertEqual(report["dataset_sha256"], self.benchmark["dataset_sha256"])
            cases = [case for case in self.benchmark["cases"] if case["suite"] == report["suite"]]
            self.assertEqual([o["id"] for o in report["outcomes"]], [case["id"] for case in cases])
            self.assertEqual(sum(o["passed"] for o in report["outcomes"]), report["summary"]["passed"])
            for case, outcome in zip(cases, report["outcomes"]):
                with self.subTest(filename=filename, question=case["id"]):
                    for field in ("question", "expected_status", "expected_rows"):
                        self.assertEqual(outcome[field], case[field])
                    correct = outcome["actual_status"] == case["expected_status"]
                    if outcome["actual_status"] == "ok":
                        table = execute_readonly(self.application.database, outcome["sql"])
                        match = {"ordered": case["ordered"], "tolerance": self.benchmark["numeric_tolerance"]}
                        self.assertTrue(rows_equal(table.rows, outcome["actual_rows"], **match))
                        correct = correct and not table.truncated and rows_equal(table.rows, case["expected_rows"], **match)
                    self.assertEqual(correct, outcome["passed"])

    def test_executable_but_wrong_sql_fails_result_and_refusal_scoring(self):
        class WrongPlanner:
            model = None

            def generate(self, question):
                return Plan("SELECT 1 AS answer", "A plausible but unrelated query.")

        self.application.providers["recorded"] = WrongPlanner()
        report = evaluate(self.application, "examples", self.benchmark)
        self.assertEqual(report["summary"]["total"], 11)
        self.assertEqual(report["summary"]["passed"], 0)
        self.assertEqual(report["summary"]["failed"], 11)
        self.assertEqual(report["summary"]["query_execution_rate"], 1)
        self.assertEqual(report["summary"]["result_accuracy"], 0)
        self.assertEqual(report["summary"]["refusal_accuracy"], 0)

    def test_provider_errors_are_reported_per_question_without_aborting_the_suite(self):
        class UnavailablePlanner:
            model = None

            def generate(self, question):
                raise ProviderError("Deliberately unavailable test provider.")

        self.application.providers["recorded"] = UnavailablePlanner()
        report = evaluate(self.application, "examples", self.benchmark)
        self.assertEqual(report["summary"]["failed"], 11)
        self.assertEqual(len(report["outcomes"]), 11)
        self.assertTrue(all(item["actual_status"] == "error" for item in report["outcomes"]))
        self.assertTrue(all("unavailable test provider" in item["error"] for item in report["outcomes"]))
        self.assertEqual(report["summary"]["query_execution_rate"], 0)
        self.assertEqual(report["summary"]["result_accuracy"], 0)

    def test_sql_output_aliases_do_not_change_semantic_result_score(self):
        class RenamedColumnPlanner:
            model = None

            def generate(self, question):
                return Plan(
                    "SELECT COUNT(DISTINCT customer_id) AS a_different_alias "
                    "FROM orders WHERE status = 'completed'",
                    "Each customer is counted once.",
                )

        self.application.providers["recorded"] = RenamedColumnPlanner()
        report = evaluate(self.application, "examples", self.one_case("active-customers"))
        self.assertEqual(report["summary"]["passed"], 1)

    def test_refusing_for_the_wrong_reason_counts_separately(self):
        self.application.mode = "ollama"
        with patch.object(self.application.providers["ollama"], "generate",
                          return_value=Plan(None, "Please specify a date range.", reason="clarify")):
            report = evaluate(self.application, "holdout", self.one_case("missing-data-unseen"))
        self.assertEqual(report["summary"]["refusal_accuracy"], 1)
        self.assertEqual(report["summary"]["refusal_reason_accuracy"], 0)
        self.assertEqual(report["outcomes"][0]["expected_reason"], "missing_costs")

    def test_grouped_customer_counts_are_not_a_scalar_count_of_groups(self):
        query = "SELECT COUNT(DISTINCT customer_id) FROM orders WHERE status='completed' GROUP BY customer_id HAVING COUNT(*) >= 8"
        planner = self.application.providers["recorded"]
        with patch.object(planner, "generate", return_value=Plan(query, "One row per buyer.")):
            report = evaluate(self.application, "challenge", self.one_case("repeat-buyers"))
        self.assertEqual(report["summary"]["result_accuracy"], 0)
        self.assertEqual(len(report["outcomes"][0]["actual_rows"]), report["outcomes"][0]["expected_rows"][0][0])

    def test_a_matching_preview_does_not_pass_as_a_complete_answer(self):
        case_benchmark = self.one_case("monthly-revenue")
        expected = case_benchmark["cases"][0]["expected_rows"]
        preview = {
            "status": "ok", "rows": expected, "truncated": True,
            "sql": "SELECT ...", "explanation": "Only the preview matches.",
        }
        with patch.object(self.application, "ask", return_value=preview):
            report = evaluate(self.application, "examples", case_benchmark)
        self.assertEqual(report["summary"]["passed"], 0)
        self.assertEqual(report["summary"]["query_execution_rate"], 1)
        self.assertEqual(report["summary"]["result_accuracy"], 0)

    def test_holdout_does_not_mistake_recorded_unknown_question_refusals_for_query_accuracy(self):
        report = evaluate(self.application, "holdout", self.benchmark)
        self.assertEqual(report["summary"]["total"], 11)
        # All holdout wording is new to RecordedProvider: only three expected refusals pass.
        self.assertEqual(report["summary"]["passed"], 3)
        self.assertEqual(report["summary"]["failed"], 8)
        self.assertEqual(report["summary"]["query_execution_rate"], 0)
        self.assertEqual(report["summary"]["result_accuracy"], 0)
        self.assertEqual(report["summary"]["refusal_accuracy"], 1)

    def test_bad_optional_chart_metadata_does_not_discard_a_correct_query_result(self):
        class WrongChartPlanner:
            model = None

            def generate(self, question):
                return Plan(
                    "SELECT COUNT(DISTINCT customer_id) AS buyers FROM orders WHERE status = 'completed'",
                    "Unique completed-order customers.",
                    {"type": "bar", "label": "missing_label", "value": "missing_value"},
                )

        self.application.providers["recorded"] = WrongChartPlanner()
        answer = self.application.ask("How many active customers?")
        self.assertEqual(answer["status"], "ok")
        self.assertEqual(answer["rows"], [[28]])
        self.assertIsNone(answer["chart"])


if __name__ == "__main__":
    unittest.main()
