"""Rule-based evaluation for the project's simulated investigation scenarios."""

import re


SCENARIOS = {
    "workers_stopped": {
        "label": "Inventory workers stopped",
        "expected": "Workers exited or stopped processing messages.",
        "cause": r"(?:workers?|consumers?).*\b(?:stop\w*|exit\w*|fail\w*|shutdown|shut down|offline|crash\w*)\b|\b(?:stop\w*|exit\w*|fail\w*|shutdown|offline|crash\w*)\b.*(?:workers?|consumers?)",
        "references": {"M2", "L1"},
        "next_check": r"acknowledg|consumer|worker|restart|exit",
    },
    "workers_overloaded": {
        "label": "Inventory workers overloaded",
        "expected": "Active workers have insufficient throughput to keep up.",
        "cause": r"capacity|throughput|overload|outpac|keep up|process\w* too slow|(?:arrival|incoming|ingress).*\b(?:exceed|higher|more)\w*",
        "references": {"M2"},
        "next_check": r"acknowledg|arrival|incoming|processing rate|throughput|per worker",
    },
    "signing_key_rotation": {
        "label": "Auth signing-key rotation",
        "expected": "The token verifier has a stale public key cache after rotation.",
        "cause": r"(?=.*(?:signing key|public key|key id|jwks))(?=.*(?:stale|missing|absent|unknown|mismatch|cached|cache|not found))",
        "references": {"L1"},
        "next_check": r"public key|signing key|key id|jwks|verifier|cache",
    },
    "missing_config": {
        "label": "Order deployment missing configuration",
        "expected": "The deployment is missing the ORDER_RULES_REGION environment variable.",
        "cause": r"(?=.*\border_rules_region\b)(?=.*\b(?:env(?:ironment)? variable|configuration|deployment setting)\b)(?=.*\b(?:missing|unset|absent|not set)\b)",
        "references": {"L1"},
        "next_check": r"deployment|running instances?|environment|previous version|last working",
    },
}


def _without_ids(text):
    return re.sub(r"\[(?:[A-Z]+\d+)(?:\s*,\s*[A-Z]+\d+)*\]", "", text)


def _normalized(text):
    return " ".join(re.findall(r"\w+", _without_ids(text).casefold()))


def _citation_ids(text):
    return {
        item.strip()
        for group in re.findall(r"\[([A-Z]+\d+(?:\s*,\s*[A-Z]+\d+)*)\]", text)
        for item in group.split(",")
    }


def validate_citations(scenario, result):
    evidence = result.get("evidence", [])
    supplied_ids = {
        match.group(1)
        for line in evidence
        if (match := re.match(r"\[([A-Z]+\d+)\]", line))
    }
    required_ids = SCENARIOS.get(scenario, {}).get("references", set())
    hypothesis_ids = _citation_ids(result["hypothesis"])
    cited_ids = hypothesis_ids | _citation_ids(result["next_check"])
    missing_ids = sorted(required_ids - hypothesis_ids)
    unknown_ids = sorted(cited_ids - supplied_ids)
    status = "not_applicable"
    if missing_ids or unknown_ids:
        status = "review"
    elif supplied_ids:
        status = "pass"
    return {
        "status": status,
        "missing_ids": missing_ids,
        "unknown_ids": unknown_ids,
    }


def evaluate_investigation(scenario, result):
    rules = SCENARIOS[scenario]
    hypothesis = " ".join(result["hypothesis"].casefold().split())
    next_check = result["next_check"]
    clean_check = _normalized(next_check)
    evidence = result.get("evidence", [])
    repeats_evidence = any(
        clean_check and clean_check in _normalized(line) for line in evidence
    )
    cause_matches = bool(re.search(rules["cause"], hypothesis))
    if scenario == "missing_config" and re.search(r"request parameters?|incoming requests", hypothesis):
        cause_matches = False
    return {
        "Hypothesis match": cause_matches,
        "Evidence citations": validate_citations(scenario, result)["status"] == "pass",
        "Next check": (
            bool(re.search(r"\b(?:check|verify|compare|inspect|review|confirm|measure|monitor|look)\b", clean_check))
            and bool(re.search(rules["next_check"], clean_check))
            and not repeats_evidence
        ),
    }
