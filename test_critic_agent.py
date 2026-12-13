import json

from critic_agent import review_investigation


investigation = {
    "evidence": [
        "[M1] 3 HTTP 500 responses out of 4 order requests (75.0%).",
        "[L1] Application configuration error: ORDER_RULES_REGION environment variable is unset."
    ],
    "hypothesis": (
        "The order service may be missing "
        "a required region configuration."
    ),
    "next_check": (
        "Verify the deployment configuration."
    )
}


print("=" * 50)
print("AGENTIC AIOPS - CRITIC AGENT TEST")
print("=" * 50)

print("\nOriginal hypothesis:")
print(investigation["hypothesis"])

print("\nRunning independent critic review...")

review = review_investigation(investigation)

print("\nCritic Agent output:")

print(json.dumps(review, indent=2))

print("\nTest completed.")