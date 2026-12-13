"""Threshold-based anomaly detection for the order service."""

import json
from datetime import datetime, timedelta, timezone

from order_telemetry import TELEMETRY_PATH


WINDOW_MINUTES = 5
MIN_REQUESTS = 5
WARNING_THRESHOLD = 20.0
CRITICAL_THRESHOLD = 50.0


def detect_order_anomaly(path=TELEMETRY_PATH, now=None):

    end = now or datetime.now(timezone.utc)
    start = end - timedelta(minutes=WINDOW_MINUTES)

    events = []
    invalid_records = 0

    try:

        with path.open(encoding="utf-8") as file:

            for line in file:

                if not line.strip():
                    continue

                try:

                    event = json.loads(line)

                    if event.get("service") != "order-service":
                        continue

                    timestamp = datetime.fromisoformat(
                        event["timestamp"]
                    )

                    status_code = int(event["status"])

                    if start <= timestamp <= end:
                        events.append(event)

                except (ValueError, KeyError, TypeError):
                    invalid_records += 1

    except FileNotFoundError:
        pass

    total_requests = len(events)

    failed_requests = sum(
        1 for event in events
        if 500 <= int(event["status"]) <= 599
    )

    successful_requests = sum(
        1 for event in events
        if 200 <= int(event["status"]) <= 299
    )

    error_rate = (
        failed_requests / total_requests * 100
        if total_requests else 0.0
    )

    anomaly_detected = False
    severity = None

    if total_requests < MIN_REQUESTS:

        status = "INSUFFICIENT_DATA"

        reason = (
            "Not enough requests to evaluate "
            "service behaviour."
        )

    elif error_rate >= CRITICAL_THRESHOLD:

        status = "CRITICAL"
        severity = "CRITICAL"
        anomaly_detected = True

        reason = "Error rate exceeded critical threshold."

    elif error_rate >= WARNING_THRESHOLD:

        status = "WARNING"
        severity = "HIGH"
        anomaly_detected = True

        reason = "Error rate exceeded warning threshold."

    else:

        status = "NORMAL"

        reason = "Error rate is within configured limits."

    return {
        "service": "order-service",
        "window_minutes": WINDOW_MINUTES,
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "total_requests": total_requests,
        "successful_requests": successful_requests,
        "failed_requests": failed_requests,
        "error_rate": round(error_rate, 2),
        "status": status,
        "severity": severity,
        "anomaly_detected": anomaly_detected,
        "reason": reason,
        "invalid_records": invalid_records
    }


if __name__ == "__main__":

    result = detect_order_anomaly()

    print("=" * 60)
    print("AGENTIC AIOPS - ANOMALY DETECTION")
    print("=" * 60)

    print(json.dumps(result, indent=2))