
import json

from llm_provider import get_llm_provider

from test_tool_calling import (
    TOOLS,
    execute_tool
)


def main():

    print("=" * 60)
    print("AGENTIC AIOPS - LLM PROVIDER TEST")
    print("=" * 60)

    llm = get_llm_provider()

    print("\nSelected model:", llm.model)

    # Test 1: Normal AI response
    print("\nTEST 1: TEXT GENERATION")

    result = llm.chat(
        messages=[
            {
                "role": "user",
                "content":
                    "Explain HTTP 503 in one sentence."
            }
        ],
        max_tokens=60
    )

    print(result["content"])

    print("\nMetrics:")
    print(json.dumps(result["metrics"], indent=4))

    # Test 2: Structured output
    print("\nTEST 2: STRUCTURED JSON")

    result = llm.generate_json(
        """
        An application reports database connection
        timeouts and HTTP 503 errors.

        Return a JSON object with:
        - symptom
        - suspected_cause
        - next_investigation_step

        Keep values concise.
        """,
        max_tokens=120
    )

    required_fields = {
        "symptom",
        "suspected_cause",
        "next_investigation_step"
    }

    valid = required_fields.issubset(result["data"])

    print(json.dumps(result["data"], indent=4))
    print("Required fields present:", valid)

    print("\nMetrics:")
    print(json.dumps(result["metrics"], indent=4))

    # Test 3: Native tool calling
    print("\nTEST 3: NATIVE TOOL CALLING")

    result = llm.chat(
        messages=[
            {
                "role": "system",
                "content":
                    "Select the appropriate tool "
                    "for the user's request."
            },
            {
                "role": "user",
                "content":
                    "Retrieve performance metrics "
                    "for payment-service."
            }
        ],
        tools=TOOLS,
        max_tokens=150
    )

    calls = result["tool_calls"]

    correct_tool = False

    for call in calls:

        function = call["function"]

        arguments = function["arguments"]

        if isinstance(arguments, str):
            arguments = json.loads(arguments)

        execute_tool(
            function["name"],
            arguments
        )

        if (
            function["name"] == "get_service_metrics"
            and arguments.get("service_name")
            == "payment-service"
        ):
            correct_tool = True

    print("\nCorrect tool selected:", correct_tool)

    print("\nMetrics:")
    print(json.dumps(result["metrics"], indent=4))

    # Test 4: Embedding generation
    print("\nTEST 4: EMBEDDING GENERATION")

    vector = llm.embed(
        "Database connection timeout"
    )

    print("Embedding dimension:", len(vector))

    print("First five values:", vector[:5])

    print("\n" + "=" * 60)
    print("FINAL SUMMARY")
    print("=" * 60)

    print("Structured JSON:", valid)
    print("Native tool selection:", correct_tool)
    print("Embedding dimension:", len(vector))


if __name__ == "__main__":
    main()
