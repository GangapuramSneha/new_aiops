"""Read-only stdio MCP server for the local order test service."""

import json
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from order_telemetry import read_order_evidence

server = FastMCP("Local order telemetry")


@server.tool()
def get_order_telemetry(window_end_utc: str) -> str:
    """Read local order request counts and failure logs for a 30-minute UTC window."""
    end = datetime.fromisoformat(window_end_utc)
    if end.utcoffset() is None:
        raise ValueError("window_end_utc must include a UTC offset")
    end = end.astimezone(timezone.utc)
    return json.dumps({
        "source": "local order test service",
        "window_end_utc": end.isoformat(),
        "evidence": read_order_evidence(now=end),
    })


if __name__ == "__main__":
    server.run(transport="stdio")
