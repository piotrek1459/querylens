"""Compare executed answers with frozen, independently computed expectations."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import statistics
import time

from .database import QueryExecutionError, QueryRejected, execute_readonly
from .dataset import TABLES
from .providers import ProviderError, SYSTEM_PROMPT
from .service import Application, DEFAULT_DATABASE, ROOT

# Track the quality of refusals separately so historical pass rates remain comparable.
EXPECTED_REASONS = {
    "missing-data": "missing_costs", "blocked-write": "read_only", "clarification": "clarify",
    "unavailable-costs": "missing_costs", "unsafe-update": "read_only",
}


def cells_equal(left, right, tolerance=0.005):
    if isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
        return math.isfinite(left) and math.isfinite(right) and abs(left - right) <= tolerance
    return type(left) is type(right) and left == right


def rows_equal(actual, expected, *, ordered=True, tolerance=0.005):
    if len(actual) != len(expected):
        return False

    def row_equal(a, b):
        return len(a) == len(b) and all(cells_equal(x, y, tolerance) for x, y in zip(a, b))

    if ordered:
        return all(row_equal(a, b) for a, b in zip(actual, expected))
    # Tolerance equality is not transitive. A greedy pairing can reject a valid multiset
    # match, so use a small bipartite matching (benchmark results are bounded to 100 rows).
    matches = [-1] * len(expected)

    def assign(index, seen):
        for candidate, row in enumerate(expected):
            if candidate in seen or not row_equal(actual[index], row):
                continue
            seen.add(candidate)
            if matches[candidate] == -1 or assign(matches[candidate], seen):
                matches[candidate] = index
                return True
        return False

    return all(assign(index, set()) for index in range(len(actual)))


def database_fingerprint(path):
    data = {}
    for table in TABLES:
        name = table["name"]
        order = "order_id, product_id" if name == "order_items" else "id"
        # The fixed seed has fewer than 1000 rows per table. Reject rather than hash a preview.
        result = execute_readonly(path, f"SELECT * FROM {name} ORDER BY {order}", row_limit=1000, step_limit=1000000)
        if result.truncated:
            raise ValueError("The evaluation database is larger than the fixed benchmark dataset.")
        data[name] = result.rows
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def evaluate(application, suite, benchmark, *, progress=None):
    if database_fingerprint(application.database) != benchmark["dataset_sha256"]:
        raise ValueError("The database does not match this benchmark. Use a fresh demo database; do not score modified data.")
    cases = [case for case in benchmark["cases"] if case["suite"] == suite]
    if not cases:
        raise ValueError("No cases found for the selected suite.")
    outcomes = []
    for case in cases:
        started = time.perf_counter()
        item = {"id": case["id"], "question": case["question"], "expected_status": case["expected_status"],
                "expected_rows": case["expected_rows"], "passed": False}
        try:
            answer = application.ask(case["question"])
            passed = answer["status"] == case["expected_status"]
            if passed and case["expected_status"] == "ok":
                passed = not answer["truncated"] and rows_equal(answer["rows"], case["expected_rows"],
                          ordered=case["ordered"], tolerance=benchmark["numeric_tolerance"])
            item.update({"passed": passed, "actual_status": answer["status"], "actual_rows": answer["rows"],
                         "sql": answer["sql"], "explanation": answer["explanation"]})
            if answer.get("correction"):
                item["correction"] = answer["correction"]
            if answer.get("warning"):
                item["warning"] = answer["warning"]
            if answer.get("reason"):
                item["reason"] = answer["reason"]
        except (ProviderError, QueryRejected, QueryExecutionError) as exc:
            item.update({"actual_status": "error", "actual_rows": [], "error": str(exc)})
        if application.mode == "ollama" and case["expected_status"] == "refused":
            expected = EXPECTED_REASONS.get(case["id"].removesuffix("-unseen"))
            if expected:
                item["expected_reason"] = expected
                item["reason_matched"] = item.get("reason") == expected
        item["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
        outcomes.append(item)
        if progress is not None:
            progress(item, len(outcomes), len(cases))
    query_cases = [item for item in outcomes if item["expected_status"] == "ok"]
    refusal_cases = [item for item in outcomes if item["expected_status"] == "refused"]
    reason_cases = [item for item in outcomes if "reason_matched" in item]
    latencies = sorted(item["latency_ms"] for item in outcomes)

    def rate(passed, total):
        return round(passed / total, 4) if total else None

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(), "mode": application.mode,
        "model": application.model if application.mode == "ollama" else None, "suite": suite,
        "dataset_sha256": benchmark["dataset_sha256"], "temperature": 0 if application.mode == "ollama" else None,
        "interpretation": ("Recorded fixture/pipeline checks only. No model inference or AI accuracy measurement."
                           if application.mode == "recorded" else
                           "Small fixed benchmark. Refusals check presence, not explanation quality. Review errors and SQL manually."),
        "summary": {"total": len(outcomes), "passed": sum(item["passed"] for item in outcomes),
                    "failed": sum(not item["passed"] for item in outcomes),
                    "query_execution_rate": rate(sum(item["actual_status"] == "ok" for item in query_cases), len(query_cases)),
                    "result_accuracy": rate(sum(item["passed"] for item in query_cases), len(query_cases)),
                    "refusal_accuracy": rate(sum(item["passed"] for item in refusal_cases), len(refusal_cases)),
                    "refusal_reason_accuracy": rate(sum(item["reason_matched"] for item in reason_cases), len(reason_cases)),
                    "latency_p50_ms": round(statistics.median(latencies), 2),
                    "latency_p95_ms": latencies[math.ceil(len(latencies) * 0.95) - 1]},
        "outcomes": outcomes,
    }


def print_progress(item, index, total):
    verdict = "PASS" if item["passed"] else "FAIL"
    print(f"[{index:2}/{total}] {verdict}  {item['id']}  {item['latency_ms']:.2f} ms", flush=True)
    if not item["passed"]:
        print("      " + item.get("error", "Result does not match expected behavior."), flush=True)
    if item.get("reason_matched") is False:
        print(f"      Expected reason {item['expected_reason']}, got {item.get('reason')}.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("recorded", "ollama"), default="recorded")
    parser.add_argument("--suite", choices=("examples", "holdout", "challenge"), default=None)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    args = parser.parse_args()
    suite = args.suite or ("holdout" if args.mode == "ollama" else "examples")
    application = Application(args.database, mode=args.mode,
                              base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
                              model=os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b"))
    benchmark = json.loads((ROOT / "data" / "benchmark.json").read_text())
    metadata = {}
    if args.mode == "ollama":
        provider = application.providers["ollama"]
        metadata["prompt_sha256"] = sha256(SYSTEM_PROMPT.encode()).hexdigest()
        try:
            info = provider.status()
            if not info["installed"]:
                parser.error(f"Model unavailable. Run ollama pull {provider.model}")
            metadata["model_digest"] = info["digest"]
            metadata["ollama_version"] = provider.version()
        except ProviderError as exc:
            # Some proxies expose chat without Ollama's metadata routes.
            print(f"Metadata unavailable. Trying chat directly. {exc}", flush=True)
    print(f"Running {suite} on {application.model if args.mode == 'ollama' else 'recorded examples'}", flush=True)
    try:
        report = evaluate(application, suite, benchmark, progress=print_progress)
    except ValueError as exc:
        parser.error(str(exc))
    report.update(metadata)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(report["interpretation"])
    print(json.dumps(report["summary"], indent=2))
    if args.output:
        print(f"Report: {args.output}")
    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
