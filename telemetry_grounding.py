"""Ground local order investigation results in the controlled test evidence."""

import re

def observed_http_500_count(evidence):
    match = re.search(r": (\d+) HTTP 500 responses out of \d+ order requests ", evidence[0])
    if not match:
        raise ValueError("Order telemetry summary has an unexpected format")
    return int(match.group(1))


def validate_failure_hypothesis(result):
    hypothesis = result["hypothesis"]
    citations = set(result["evidence_ids"])
    logs = {
        row.split("]", 1)[0][1:]: row
        for row in result["evidence"] if row.startswith("[L")
    }
    validation = result["citation_validation"]
    if "M1" not in citations:
        validation["missing_ids"].append("M1")
    if not citations.intersection(logs):
        validation["missing_ids"].append("at least one supplied failure log ID")
    if validation["missing_ids"] or validation["unknown_ids"]:
        validation["status"] = "review"

    config_logs = {
        key for key, row in logs.items()
        if "ORDER_RULES_REGION environment variable is unset" in row
    }
    if config_logs:
        text = hypothesis.casefold()
        describes_unset = (
            "order_rules_region" in text
            and re.search(r"\b(?:unset|missing|absent|not set|not configured)\b", text)
            and not re.search(r"\b(?:invalid|incorrect|malformed)\b", text)
        )
        if not describes_unset:
            result["grounding_review"] = (
                "The log reports that ORDER_RULES_REGION is unset. "
                "The model draft does not clearly match that finding."
            )
