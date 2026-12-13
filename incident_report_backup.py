"""Build a report from the incident and its saved records."""

import json

from investigation_evaluation import SCENARIOS, evaluate_investigation, validate_citations


def approval_review_reason(scenario, result):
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
