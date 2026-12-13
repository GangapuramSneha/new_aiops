"""Order investigation workflow with independent AI critic."""

import asyncio
from datetime import datetime, timezone
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from order_knowledge import retrieve_order_knowledge
from order_mcp_client import fetch_order_telemetry
from critic_agent import review_investigation


class OrderState(TypedDict, total=False):
    evidence: list[str]
    tool_result: dict
    knowledge: list[dict]
    investigation: dict
    model_data: dict | None


def run_order_graph(generate, validate, save):

    def collect(_state):

        async def fetch():
            async with asyncio.timeout(30):
                return await fetch_order_telemetry(
                    datetime.now(timezone.utc)
                )

        result = asyncio.run(fetch())

        return {
            "evidence": result["evidence"],
            "tool_result": result
        }

    def retrieve(state):

        return {
            "knowledge": retrieve_order_knowledge(
                state["evidence"]
            )
        }

    def analyze(state):

        investigation, model_data = generate(
            state["evidence"],
            state["knowledge"]
        )

        investigation["retrieved_knowledge"] = (
            state["knowledge"]
        )

        return {
            "investigation": investigation,
            "model_data": model_data
        }

    def critic(state):

        investigation = state["investigation"]

        # Skip AI review if no model-generated diagnosis exists.
        if state["model_data"] is None:

            investigation["critic_review"] = {
                "verdict": "skipped",
                "reason": "No model-generated diagnosis to review.",
                "revised_hypothesis": "",
                "metrics": {}
            }

            return {"investigation": investigation}

        review = review_investigation(investigation)

        investigation["critic_review"] = review

        print(
            "Critic Agent verdict:",
            review["verdict"]
        )

        print(
            "Critic Agent reason:",
            review["reason"]
        )

        print(
            "Critic Agent suggested hypothesis:",
            review["revised_hypothesis"]
        )

        return {"investigation": investigation}

    def verify(state):

        investigation = state["investigation"]

        validate(
            investigation,
            state["model_data"]
        )

        investigation["workflow_trace"] = {
            "engine": "LangGraph",
            "tool": "get_order_telemetry",
            "window_end_utc": (
                state["tool_result"]["window_end_utc"]
            ),
            "evidence_items": len(state["evidence"]),
            "critic_verdict": (
                investigation.get("critic_review", {})
                .get("verdict", "unavailable")
            )
        }

        return {"investigation": investigation}

    def persist(state):

        save(state["investigation"])

        return {}

    graph = StateGraph(OrderState)

    for name, callback in (
        ("collect", collect),
        ("retrieve", retrieve),
        ("analyze", analyze),
        ("critic", critic),
        ("verify", verify),
        ("persist", persist),
    ):
        graph.add_node(name, callback)

    for left, right in zip(
        (
            START,
            "collect",
            "retrieve",
            "analyze",
            "critic",
            "verify",
            "persist"
        ),
        (
            "collect",
            "retrieve",
            "analyze",
            "critic",
            "verify",
            "persist",
            END
        ),
    ):
        graph.add_edge(left, right)

    return graph.compile().invoke({})["investigation"]