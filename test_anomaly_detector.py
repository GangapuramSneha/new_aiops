import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from anomaly_detector import detect_order_anomaly


def run_test(name, healthy, failed, expected):

    now = datetime.now(timezone.utc)

    with TemporaryDirectory() as directory:

        path = Path(directory) / "test_telemetry.jsonl"

        with path.open("w", encoding="utf-8") as file:

            for code in [200] * healthy + [500] * failed:

                event = {
                    "timestamp": now.isoformat(),
                    "service": "order-service",
                    "status": code,
                    "message": "Synthetic test request"
                }

                file.write(json.dumps(event) + "\n")

        result = detect_order_anomaly(
            path=path,
            now=now
        )

        passed = result["status"] == expected

        print("\nTest:", name)
        print("Requests:", result["total_requests"])
        print("Failures:", result["failed_requests"])
        print("Error rate:", result["error_rate"], "%")
        print("Expected:", expected)
        print("Actual:", result["status"])
        print("Result:", "PASS" if passed else "FAIL")

        return passed


tests = [
    ("Healthy service", 10, 0, "NORMAL"),
    ("Low error rate", 9, 1, "NORMAL"),
    ("Warning threshold", 8, 2, "WARNING"),
    ("Critical threshold", 5, 5, "CRITICAL"),
    ("Severe failure", 2, 8, "CRITICAL"),
    ("Insufficient requests", 0, 2, "INSUFFICIENT_DATA"),
    ("No traffic", 0, 0, "INSUFFICIENT_DATA")
]


print("=" * 60)
print("ANOMALY DETECTION EVALUATION")
print("=" * 60)

passed = sum(run_test(*test) for test in tests)

print("\nTotal tests:", len(tests))
print("Passed:", passed)
print("Failed:", len(tests) - passed)

assert passed == len(tests), "Anomaly detection test failed"