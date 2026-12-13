from order_knowledge import retrieve_order_knowledge
"""Fixed, read-only order investigation workflow."""

import asyncio
from datetime import datetime, timezone
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from order_mcp_client import fetch_order_telemetry


class OrderState(TypedDict, total=False):
    evidence: list[str]
    tool_result: dict
    knowledge: list[dict]
    investigation: dict
    model_data: dict


def run_order_graph(generate, validate, save):
    def collect(_state):
        async def fetch():
            async with asyncio.timeout(30):
                return await fetch_order_telemetry(datetime.now(timezone.utc))

        result = asyncio.run(fetch())
        return {"evidence": result["evidence"], "tool_result": result}

    def retrieve(state):
        return {"knowledge": retrieve_order_knowledge(state["evidence"])}

    def analyze(state):
        investigation, model_data = generate(state["evidence"], state["knowledge"])
        investigation["retrieved_knowledge"] = state["knowledge"]
        return {"investigation": investigation, "model_data": model_data}

    def verify(state):
        investigation = state["investigation"]
        validate(investigation, state["model_data"])
        investigation["workflow_trace"] = {
            "engine": "LangGraph",
            "tool": "get_order_telemetry",
            "window_end_utc": state["tool_result"]["window_end_utc"],
            "evidence_items": len(state["evidence"]),
        }
        return {"investigation": investigation}

    def persist(state):
        save(state["investigation"])
        return {}

    graph = StateGraph(OrderState)
    for name, callback in (
        ("collect", collect), ("retrieve", retrieve), ("analyze", analyze),
        ("verify", verify), ("persist", persist),
    ):
        graph.add_node(name, callback)
    for left, right in zip(
        (START, "collect", "retrieve", "analyze", "verify", "persist"),
        ("collect", "retrieve", "analyze", "verify", "persist", END),
    ):
        graph.add_edge(left, right)
    return graph.compile().invoke({})["investigation"]
