"""Order investigation workflow with independent AI critic."""

import asyncio
from datetime import datetime, timezone
from typing import TypedDict
from copy import deepcopy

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
        model_data = state["model_data"]

        # Validate the original investigation.
        validate(investigation, model_data)

        original_hypothesis = investigation["hypothesis"]

        revision = {
            "status": "not_required",
            "original_hypothesis": original_hypothesis,
            "revised_hypothesis": "",
            "reason": ""
        }

        critic = investigation.get("critic_review", {})

        original_failed = (
            bool(investigation.get("grounding_review"))
            or investigation.get(
                "citation_validation", {}
            ).get("status") != "pass"
        )

        suggestion = critic.get("revised_hypothesis", "")

        if model_data is not None and original_failed:

            revision["status"] = "human_review_required"

            revision["reason"] = (
                "Original investigation failed validation."
            )

            if (
                critic.get("verdict")
                in ("accepted", "needs_revision")
                and isinstance(suggestion, str)
                and suggestion.strip()
            ):

                candidate = deepcopy(investigation)

                candidate["hypothesis"] = suggestion.strip()

                # Remove the old grounding warning so the
                # revised hypothesis is evaluated independently.
                candidate.pop("grounding_review", None)

                validate(candidate, model_data)

                candidate_passed = (
                    not candidate.get("grounding_review")
                    and candidate.get(
                        "citation_validation", {}
                    ).get("status") == "pass"
                )

                revision["revised_hypothesis"] = suggestion

                if candidate_passed:

                    investigation = candidate

                    revision["status"] = (
                        "revision_validated"
                    )

                    revision["reason"] = (
                        "Critic suggestion passed existing "
                        "telemetry grounding and citation checks."
                    )

                else:

                    revision["reason"] = (
                        "Critic suggestion also failed "
                        "validation. Human review required."
                    )

        investigation["revision"] = revision

        investigation["workflow_trace"] = {
            "engine": "LangGraph",
            "tool": "get_order_telemetry",
            "window_end_utc": (
                state["tool_result"]["window_end_utc"]
            ),
            "evidence_items": len(state["evidence"]),
            "critic_verdict": critic.get(
                "verdict", "unavailable"
            ),
            "revision_status": revision["status"]
        }

        print("Revision status:", revision["status"])
        print("Revision reason:", revision["reason"])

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