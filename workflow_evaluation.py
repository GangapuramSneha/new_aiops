"""Evaluation of saved multi-agent investigations."""

import re


def evaluate_workflow(result):

    evidence = result.get("evidence", [])
    hypothesis = result.get("hypothesis", "")
    citations = result.get("citation_validation", {})
    documents = result.get("retrieved_knowledge", [])
    critic = result.get("critic_review", {})
    revision = result.get("revision", {})

    config_failure = any(
        line.startswith("[L")
        and "ORDER_RULES_REGION environment variable is unset" in line
        for line in evidence
    )

    checks = {}

    # 1. Evidence citation validation

    checks["Evidence citation accuracy"] = (
        citations.get("status") == "pass"
        and not citations.get("missing_ids")
        and not citations.get("unknown_ids")
    )

    # 2. Telemetry grounding

    if config_failure:

        checks["Telemetry grounding"] = (
            "ORDER_RULES_REGION" in hypothesis
            and bool(
                re.search(
                    r"\b(missing|unset|absent|not set|not configured)\b",
                    hypothesis,
                    re.IGNORECASE
                )
            )
            and not result.get("grounding_review")
        )

    else:

        checks["Telemetry grounding"] = None

    # 3. Retrieval relevance

    first_hop = next(
        (
            doc for doc in documents
            if doc.get("hop") == 1
        ),
        {}
    )

    if config_failure:

        checks["Retrieval relevance"] = (
            first_hop.get("document")
            == "order_config_runbook.md"
        )

    else:

        checks["Retrieval relevance"] = None

    # 4. Multi-hop completeness

    if config_failure:

        checks["Multi-Hop completeness"] = (
            any(
                doc.get("hop") == 1
                and doc.get("document")
                == "order_config_runbook.md"
                for doc in documents
            )
            and any(
                doc.get("hop") == 2
                and doc.get("document")
                == "order_config_guide.md"
                for doc in documents
            )
        )

    else:

        checks["Multi-Hop completeness"] = None

    # 5. Critic verdict consistency

    original = revision.get(
        "original_hypothesis", ""
    )

    verdict = critic.get("verdict")

    if config_failure and original and verdict in (
        "accepted", "needs_revision"
    ):

        if "ORDER_RULES_REGION" not in original:

            checks["Critic verdict consistency"] = (
                verdict == "needs_revision"
            )

        else:

            # Exact variable presence alone is insufficient
            # to determine whether the critic was correct.
            checks["Critic verdict consistency"] = None

    else:

        checks["Critic verdict consistency"] = None

    # 6. Revision effectiveness

    revision_status = revision.get("status")

    if revision_status == "revision_validated":

        checks["Revision effectiveness"] = (
            checks["Telemetry grounding"] is True
            and checks["Evidence citation accuracy"]
        )

    elif revision_status == "human_review_required":

        checks["Revision effectiveness"] = False

    else:

        checks["Revision effectiveness"] = None

    applicable = [
        value for value in checks.values()
        if value is not None
    ]

    passed = sum(
        value is True for value in applicable
    )

    failed = sum(
        value is False for value in applicable
    )

    score = (
        round(passed / len(applicable) * 100, 2)
        if applicable else None
    )

    return {
        "checks": checks,
        "passed": passed,
        "failed": failed,
        "applicable": len(applicable),
        "score": score
    }