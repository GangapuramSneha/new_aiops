from vector_store import search_knowledge


test_cases = [
    {
        "query": "Checkout cannot proceed because regional settings are absent",
        "expected": "order_config_runbook.md"
    },
    {
        "query": "Order transactions fail because connections to persistent storage are timing out",
        "expected": "order_database_runbook.md"
    },
    {
        "query": "Too many incoming requests are exhausting application processing capacity",
        "expected": "order_overload_runbook.md"
    }
]


passed = 0

print("=" * 60)
print("AGENTIC AIOPS - SEMANTIC RETRIEVAL EVALUATION")
print("=" * 60)

for case in test_cases:

    print("\nQuery:", case["query"])

    results = search_knowledge(
        case["query"],
        top_k=3
    )

    print("\nRanked results:")

    for rank, result in enumerate(results, start=1):

        print(
            f"{rank}. {result['document']} "
            f"| Similarity: {result['similarity']:.4f}"
        )

    actual = (
        results[0]["document"]
        if results else None
    )

    print("Expected:", case["expected"])
    print("Retrieved:", actual)

    if actual == case["expected"]:
        print("Result: PASS")
        passed += 1
    else:
        print("Result: FAIL")

    print("-" * 60)


accuracy = passed / len(test_cases) * 100

print("\nTotal tests:", len(test_cases))
print("Passed:", passed)
print("Failed:", len(test_cases) - passed)
print(f"Top-1 retrieval accuracy: {accuracy:.2f}%")