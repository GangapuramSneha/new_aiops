"""Read local, controlled order-service request telemetry."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

TELEMETRY_PATH = Path(__file__).with_name("order_test_telemetry.jsonl")
SCENARIO = "local_order_telemetry"
LABEL = "Local order test telemetry (last 30 minutes)"


def read_order_evidence(path=TELEMETRY_PATH, now=None):
    end = now or datetime.now(timezone.utc)
    start = end - timedelta(minutes=30)
    try:
        with path.open(encoding="utf-8") as records:
            events = [json.loads(line) for line in records if line.strip()]
    except FileNotFoundError:
        return []
    recent = [
        event for event in events
        if event["service"] == "order-service"
        and start <= datetime.fromisoformat(event["timestamp"]) <= end
    ]
    if not recent:
        return []
    failures = [event for event in recent if event["status"] == 500]
    evidence = [
        f"[M1] From {start.isoformat(timespec='seconds')} to "
        f"{end.isoformat(timespec='seconds')}: {len(failures)} HTTP 500 responses "
        f"out of {len(recent)} order requests ({len(failures) / len(recent):.1%})."
    ]
    for index, event in enumerate(failures[-3:], start=1):
        evidence.append(f'[L{index}] {event["timestamp"]} {event["message"]}')
    return evidence
