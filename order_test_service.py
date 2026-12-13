"""Controlled local order app. Requests write one telemetry event each."""

import json
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException

from order_telemetry import TELEMETRY_PATH

app = FastAPI(title="Local Order Test Service")


@app.post("/orders")
async def create_test_order(mode: Literal["healthy", "missing_config"] = "healthy"):
    failing = mode == "missing_config"
    message = (
        "Application configuration error: ORDER_RULES_REGION environment variable is unset."
        if failing else "Test order accepted."
    )
    event = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "service": "order-service",
        "status": 500 if failing else 200,
        "message": message,
    }
    with TELEMETRY_PATH.open("a", encoding="utf-8") as records:
        records.write(json.dumps(event) + "\n")
    if failing:
        raise HTTPException(status_code=500, detail=message)
    return {"status": "accepted"}
