"""Call the order telemetry MCP tool and compare it with a direct read."""

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from order_telemetry import read_order_evidence


async def fetch_order_telemetry(window_end):
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("order_mcp_server.py").resolve())],
    )
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            response = await session.call_tool(
                "get_order_telemetry",
                {"window_end_utc": window_end.isoformat()},
            )
    if response.isError:
        raise RuntimeError(f"MCP tool failed: {response.content}")
    return json.loads(response.content[0].text)


async def main():
    window_end = datetime.now(timezone.utc)
    direct = read_order_evidence(now=window_end)
    async with asyncio.timeout(30):
        result = await fetch_order_telemetry(window_end)
    print(json.dumps(result, indent=2))
    if result["evidence"] != direct:
        raise SystemExit("FAIL: MCP evidence differs from the direct reader.")
    if not direct:
        print("Connection verified. No records in the window. Send test requests and rerun.")
    else:
        print("PASS: MCP evidence matches the direct reader.")


if __name__ == "__main__":
    asyncio.run(main())
