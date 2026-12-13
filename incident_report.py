"""Build a report from the incident and its saved records."""

import json

from investigation_evaluation import SCENARIOS, evaluate_investigation, validate_citations


def approval_review_reason(scenario, result):

    if scenario == "local_order_telemetry":

        import re
        from copy import deepcopy
        from structured_telemetry_citations import (
            apply_structured_citations
        )

        if result.get("model_used") is False:
            return "Approval requires an AI investigation of an observed failure."

        if result.get("grounding_review"):
            return "The diagnosis requires further review."

        if result.get("revision", {}).get("status") == "human_review_required":
            return "Hypothesis revision requires human review."

        evidence = result.get("evidence", [])

        config_logs = [
            line for line in evidence
            if line.startswith("[L")
            and "ORDER_RULES_REGION environment variable is unset" in line
        ]

        if not config_logs:
            return "Missing configuration must be supported by application logs."

        summary = next(
            (line for line in evidence if line.startswith("[M1]")),
            ""
        )

        match = re.search(
            r"(\d+) HTTP 500 responses out of (\d+) order requests",
            summary
        )

        if not match:
            return "Valid failure metrics are required."

        failed, total = map(int, match.groups())

        if total <= 0 or failed <= 0 or failed > total:
            return "An observed application failure is required."

        candidate = deepcopy(result)

        candidate.pop("grounding_review", None)

        apply_structured_citations(
            candidate,
            result.get("evidence_ids", [])
        )

        if candidate["citation_validation"]["status"] != "pass":
            return "Approval requires valid evidence citations."

        if candidate.get("grounding_review"):
            return "The hypothesis does not match the configuration failure."

        cited_ids = set(candidate.get("evidence_ids", []))

        config_ids = {
            line.split("]", 1)[0][1:]
            for line in config_logs
        }

        if not cited_ids.intersection(config_ids):
            return "The diagnosis must cite a missing configuration log."

        return None

    # Preserve approval validation for existing scenarios.
    check = validate_citations(scenario, result)

    if check["status"] != "pass":
        return "Approval requires valid evidence citations in the saved investigation."

    if result.get("grounding_review"):
        return "Approval requires review of the diagnosis against its evidence."

    return None




def build_incident_report(incident, entry, audit):
    lines = [
        f'# Incident report: {incident["id"]}', "",
        f'- Title: {incident["title"]}',
        f'- Service: {incident["service"]}',
        f'- Severity: {incident["severity"]}',
        f'- Status: {incident["status"]}', "",
        incident["description"], "",
    ]
    if entry:
        result = entry["result"]
        scenario = entry["scenario"]
        lines += [
            "## Investigation", "",
            f'- Saved run: {entry["id"]} ({entry["created_at"]})',
            f'- Scenario: {scenario or "Report only"}',
            f'- Evidence source: {result.get("evidence_source") or ("simulated telemetry" if result.get("evidence") else "incident report only")}',
            f'- Hypothesis: {result["hypothesis"]}',
            f'- Next check: {result["next_check"]}', "",
            "### Evidence", "",
        ]
        lines.extend(f"- {item}" for item in result.get("evidence", []))
        lines += ["", "### Evaluation", ""]
        if scenario in SCENARIOS:
            for label, passed in evaluate_investigation(scenario, result).items():
                lines.append(f'- {label}: {"Pass" if passed else "Review"}')
        else:
            check = result.get("citation_validation", {})
            lines.append(f'- Citation status: {check.get("status", "unavailable")}')
        if result.get("grounding_review"):
            lines.append(f'- Diagnosis review: {result["grounding_review"]}')
    else:
        lines += ["## Investigation", "", "No saved investigation selected."]
    lines += ["", "## Audit and simulated recovery", ""]
    for event in audit:
        lines += [
            f'### {event["event_type"]} · {event["created_at"]}', "",
            "```json", json.dumps(event["details"], indent=2, ensure_ascii=False), "```", "",
        ]
    return "\n".join(lines) + "\n"
