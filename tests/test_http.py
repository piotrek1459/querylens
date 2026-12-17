"""Real loopback HTTP integration tests; model requests are explicitly mocked."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from querylens.database import execute_readonly
from querylens.providers import Plan, ProviderError
from querylens.server import make_server
from querylens.service import Application


class HttpIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        cls.database = Path(cls.directory.name) / "shop.db"
        cls.application = Application(cls.database)
        cls.server = make_server(cls.application, 0)
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        cls.thread.start()
        cls.addClassCleanup(cls.stop_server)

    @classmethod
    def stop_server(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, method, path, body=None, headers=None):
        request_headers = dict(headers or {})
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            request_headers.setdefault("Content-Type", "application/json")
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            connection.request(method, path, body=body, headers=request_headers)
            response = connection.getresponse()
            payload = response.read()
            response_headers = dict(response.getheaders())
            self.assertEqual(response_headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(response_headers.get("Cache-Control"), "no-store")
            policy = response_headers.get("Content-Security-Policy", "")
            self.assertIn("default-src 'self'", policy)
            self.assertIn("frame-ancestors 'none'", policy)
            self.assertEqual(int(response_headers["Content-Length"]), len(payload))
            if response_headers.get("Content-Type", "").startswith("application/json"):
                payload = json.loads(payload)
            return response.status, payload, response_headers
        finally:
            connection.close()

    def assert_error(self, response, status, code):
        actual_status, payload, headers = response
        self.assertEqual(actual_status, status)
        self.assertIn("application/json", headers["Content-Type"])
        self.assertEqual(set(payload), {"error"})
        self.assertEqual(payload["error"]["code"], code)
        self.assertIsInstance(payload["error"]["message"], str)
        self.assertTrue(payload["error"]["message"])

    def test_health_discloses_recorded_mode_without_model_claim(self):
        status, payload, _ = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"status": "ok", "mode": "recorded", "model": None})

    def test_catalog_contains_reproducible_dataset_and_demonstration_questions(self):
        status, payload, _ = self.request("GET", "/api/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(payload["currency"], "PLN")
        self.assertEqual(set(payload["counts"]), {"customers", "products", "orders", "order_items"})
        self.assertGreater(payload["counts"]["orders"], 0)
        self.assertGreater(payload["metrics"]["revenue"], 0)
        self.assertIn("Show monthly revenue for completed orders.", [e["question"] for e in payload["examples"]])
        self.assertEqual(len(payload["tables"]), 4)
        self.assertTrue(payload["business_rules"])

    def test_recorded_question_executes_sql_and_returns_chartable_rows(self):
        status, payload, _ = self.request(
            "POST", "/api/query", {"question": "Show monthly revenue for completed orders.", "mode": "recorded"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["mode"], "recorded")
        self.assertIsNone(payload["model"])
        self.assertEqual(payload["columns"], ["month", "revenue_pln"])
        self.assertEqual(payload["row_count"], 6)
        self.assertEqual([row[0] for row in payload["rows"]], ["2025-0" + str(i) for i in range(1, 7)])
        self.assertEqual(payload["chart"], {"type": "line", "label": "month", "value": "revenue_pln"})
        self.assertTrue(payload["safety"]["read_only"])
        self.assertFalse(payload["truncated"])

    def test_unsupported_question_is_an_explicit_refusal_without_sql(self):
        status, payload, _ = self.request("POST", "/api/query", {"question": "Predict tomorrow's stock prices."})
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "refused")
        self.assertIsNone(payload["sql"])
        self.assertEqual(payload["rows"], [])
        self.assertEqual(payload["row_count"], 0)
        self.assertIn("Recorded mode", payload["explanation"])

    def test_invalid_json_and_invalid_utf8_receive_structured_errors(self):
        for body in (b"{", b"not JSON", b"\xff"):
            with self.subTest(body=body):
                self.assert_error(
                    self.request("POST", "/api/query", body, {"Content-Type": "application/json"}),
                    400, "invalid_json",
                )

    def test_deeply_nested_json_receives_structured_error(self):
        body = b'{"question":' + b"[" * 1100 + b"0" + b"]" * 1100 + b"}"
        self.assertLess(len(body), 8192)
        self.assert_error(
            self.request("POST", "/api/query", body, {"Content-Type": "application/json"}),
            400, "invalid_json",
        )

    def test_non_object_bodies_and_unexpected_fields_are_rejected(self):
        bodies = [b"[]", b"null", b"42", b'{"question":"Count orders","extra":true}']
        for body in bodies:
            with self.subTest(body=body):
                self.assert_error(
                    self.request("POST", "/api/query", body, {"Content-Type": "application/json"}),
                    400, "invalid_question",
                )

    def test_missing_blank_wrong_type_and_too_long_questions_are_rejected(self):
        bodies = [{}, {"question": " "}, {"question": 12}, {"question": None}, {"question": ["Count orders"]}, {"question": "x" * 1001}]
        for body in bodies:
            with self.subTest(body=body):
                self.assert_error(self.request("POST", "/api/query", body), 400, "invalid_question")

    def test_invalid_modes_are_rejected_before_any_model_request(self):
        for mode in ("unknown", "", 4, [], {}):
            with self.subTest(mode=mode):
                self.assert_error(
                    self.request("POST", "/api/query", {"question": "Count orders", "mode": mode}),
                    400, "invalid_question",
                )

    def test_content_type_is_required(self):
        self.assert_error(
            self.request("POST", "/api/query", b'{"question":"Count orders"}', {"Content-Type": "text/plain"}),
            415, "content_type",
        )

    def test_empty_oversized_and_malformed_length_requests_are_rejected(self):
        for body in (b"", b"x" * 8193):
            with self.subTest(size=len(body)):
                self.assert_error(
                    self.request("POST", "/api/query", body, {"Content-Type": "application/json"}),
                    413, "body_size",
                )
        self.assert_error(
            self.request("POST", "/api/query", b"x", {"Content-Type": "application/json", "Content-Length": "invalid"}),
            400, "invalid_request",
        )

    def test_missing_endpoints_and_static_traversal_are_rejected(self):
        for path in ("/missing", "/api/missing", "/../providers.py", "/%2e%2e/providers.py", "/static/../../querylens/providers.py"):
            with self.subTest(path=path):
                self.assert_error(self.request("GET", path), 404, "not_found")
        self.assert_error(self.request("POST", "/missing", {"question": "Count orders"}), 404, "not_found")

    def test_static_page_and_assets_have_restrictive_security_headers(self):
        status, payload, headers = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b"QueryLens", payload)
        for path, content_type in (("/app.js", "text/javascript"), ("/app.css", "text/css")):
            with self.subTest(path=path):
                status, payload, headers = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(content_type, headers["Content-Type"])
                self.assertTrue(payload)

    def test_external_origin_and_host_are_rejected(self):
        for headers in ({"Origin": "https://attacker.example"}, {"Host": "attacker.example"}):
            with self.subTest(headers=headers):
                self.assert_error(self.request("GET", "/api/catalog", headers=headers), 403, "origin_rejected")
                self.assert_error(
                    self.request("POST", "/api/query", {"question": "Count orders"}, headers),
                    403, "origin_rejected",
                )

    def test_same_origin_is_accepted(self):
        status, payload, _ = self.request(
            "GET", "/api/health", headers={"Origin": "http://127.0.0.1:" + str(self.port)}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")

    def test_live_provider_failure_returns_actionable_503(self):
        fake = Mock(model="test-model")
        fake.generate.side_effect = ProviderError("The local model is unavailable.")
        with patch.dict(self.application.providers, {"ollama": fake}):
            response = self.request("POST", "/api/query", {"question": "Count orders", "mode": "ollama"})
        self.assert_error(response, 503, "model_unavailable")
        self.assertIn("unavailable", response[1]["error"]["message"])
        fake.generate.assert_called_once_with("Count orders")

    def test_unsafe_model_plan_is_blocked_and_database_remains_unchanged(self):
        initial_count = execute_readonly(self.database, "SELECT COUNT(*) FROM orders").rows
        fake = Mock(model="test-model")
        fake.generate.return_value = Plan("DELETE FROM orders", "An unsafe generated plan.", None)
        with patch.dict(self.application.providers, {"ollama": fake}):
            response = self.request("POST", "/api/query", {"question": "Delete all orders", "mode": "ollama"})
        self.assert_error(response, 422, "query_rejected")
        self.assertEqual(execute_readonly(self.database, "SELECT COUNT(*) FROM orders").rows, initial_count)


if __name__ == "__main__":
    unittest.main()
