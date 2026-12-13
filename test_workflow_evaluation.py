import json

from copy import deepcopy
from workflow_evaluation import evaluate_workflow


result = {

    "evidence": [
        "[M1] 8 HTTP 500 responses out of 8 order requests",
        "[L1] Application configuration error: ORDER_RULES_REGION environment variable is unset."
    ],

    "hypothesis": (
        "The order service is missing the "
        "ORDER_RULES_REGION environment variable."
    ),

    "citation_validation": {
        "status": "pass",
        "missing_ids": [],
        "unknown_ids": []
    },

    "retrieved_knowledge": [
        {
            "hop": 1,
            "document": "order_config_runbook.md"
        },
        {
            "hop": 2,
            "document": "order_config_guide.md"
        }
    ],

    "critic_review": {
        "verdict": "needs_revision"
    },

    "revision": {
        "status": "revision_validated",
        "original_hypothesis": (
            "The order service is missing "
            "a required region configuration."
        )
    }
}


print("=" * 60)
print("MULTI-AGENT WORKFLOW EVALUATION")
print("=" * 60)


print("\nTEST 1: Correct workflow")

evaluation = evaluate_workflow(result)

print(json.dumps(evaluation, indent=2))

assert evaluation["score"] == 100.0


print("\nTEST 2: Incorrect critic verdict")

incorrect_critic = deepcopy(result)

incorrect_critic["critic_review"]["verdict"] = "accepted"

evaluation = evaluate_workflow(incorrect_critic)

print(json.dumps(evaluation, indent=2))

assert evaluation["checks"]["Critic verdict consistency"] is False
assert evaluation["score"] == 83.33


print("\nTEST 3: Incorrect final hypothesis")

incorrect_hypothesis = deepcopy(result)

incorrect_hypothesis["hypothesis"] = (
    "The service has an unspecified application issue."
)

evaluation = evaluate_workflow(incorrect_hypothesis)

print(json.dumps(evaluation, indent=2))

assert evaluation["checks"]["Telemetry grounding"] is False
assert evaluation["checks"]["Revision effectiveness"] is False


print("\nAll 3 evaluation tests passed.")