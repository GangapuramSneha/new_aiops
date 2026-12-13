"""Validate structured evidence references for local telemetry failures."""

from telemetry_grounding import validate_failure_hypothesis


def apply_structured_citations(result, references):
    supplied = {
        line.split("]", 1)[0][1:]
        for line in result["evidence"] if line.startswith("[")
    }
    if not isinstance(references, list) or any(
        not isinstance(item, str) or not item.strip() for item in references
    ):
        references = []
    requested = {item.strip().upper() for item in references}
    known = requested & supplied
    result["evidence_ids"] = sorted(known)
    result["citation_validation"] = {
        "status": "review" if requested - supplied else "pass",
        "missing_ids": [],
        "unknown_ids": sorted(requested - supplied),
    }
    validate_failure_hypothesis(result)
