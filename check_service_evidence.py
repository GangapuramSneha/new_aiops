import asyncio
from datetime import datetime, timezone

from backend import EVIDENCE_BY_SERVICE
from order_mcp_client import fetch_order_telemetry
from order_telemetry import read_order_evidence


async def main():
    services = [
        "order-service",
        "auth-service",
        "inventory-service",
        "payment-service",
        "database",
        "notification-service",
    ]

    window_end = datetime.now(timezone.utc)
    print("SERVICE             EVIDENCE CHECK")
    print("-" * 66)
    failed = False

    for service in services:
        if service == "order-service":
            try:
                async with asyncio.timeout(30):
                    result = await fetch_order_telemetry(window_end)
                direct = read_order_evidence(now=window_end)
                if result["evidence"] != direct:
                    failed = True
                    status = "FAIL: MCP output differs from the direct reader"
                elif direct:
                    status = "PASS: local MCP telemetry matches the direct reader"
                else:
                    status = "CONNECTED: no order records in the last 30 minutes"
            except Exception as error:
                failed = True
                status = f"FAIL: {error!r}"
        else:
            scenarios = EVIDENCE_BY_SERVICE.get(service, {})
            configured = [name for name, evidence in scenarios.items() if evidence]
            if configured:
                status = "SIMULATED FIXTURES: " + ", ".join(configured)
            else:
                status = "NO TELEMETRY SOURCE CONFIGURED"

        print(f"{service:<24}{status}")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())