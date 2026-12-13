
import json
import time
from benchmark_llm import ollama_request


MODEL = "llama-3.2-3b-it:latest"

SERVICES = [
    "payment-service",
    "order-service",
    "database"
]


# ---------------------------------------
# 1. Sample monitoring tools
# ---------------------------------------

def get_service_logs(service_name):
    logs = {
        "payment-service": [
            "ERROR: Database connection timeout",
            "ERROR: HTTP 503 Service Unavailable",
            "WARN: Connection pool exhausted"
        ],
        "order-service": [
            "INFO: Order processed successfully"
        ],
        "database": [
            "WARN: Maximum connections reached"
        ]
    }

    return logs.get(service_name, [])


def get_service_metrics(service_name):
    metrics = {
        "payment-service": {
            "cpu_percent": 35,
            "memory_percent": 60,
            "error_rate_percent": 42,
            "latency_ms": 4500
        },
        "order-service": {
            "cpu_percent": 20,
            "memory_percent": 40,
            "error_rate_percent": 0,
            "latency_ms": 120
        },
        "database": {
            "cpu_percent": 30,
            "connection_pool_percent": 100
        }
    }

    return metrics.get(service_name, {})


def get_service_dependencies(service_name):
    dependencies = {
        "payment-service": ["database"],
        "order-service": ["payment-service"],
        "database": []
    }

    return dependencies.get(service_name, [])


# ---------------------------------------
# 2. Tool registry
# ---------------------------------------

TOOL_REGISTRY = {
    "get_service_logs": get_service_logs,
    "get_service_metrics": get_service_metrics,
    "get_service_dependencies":
        get_service_dependencies
}


# ---------------------------------------
# 3. Native tool definitions
# ---------------------------------------

TOOL_DESCRIPTIONS = {
    "get_service_logs":
        "Retrieve error logs of a service",

    "get_service_metrics":
        "Retrieve CPU, memory, latency and error metrics",

    "get_service_dependencies":
        "Retrieve downstream service dependencies"
}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "enum": SERVICES,
                        "description": "Name of the service"
                    }
                },
                "required": ["service_name"]
            }
        }
    }
    for name, description
    in TOOL_DESCRIPTIONS.items()
]


# ---------------------------------------
# 4. Validate and execute tool
# ---------------------------------------

def execute_tool(tool_name, arguments):

    if tool_name not in TOOL_REGISTRY:
        raise ValueError("Unauthorized tool")

    if isinstance(arguments, str):
        arguments = json.loads(arguments)

    if not isinstance(arguments, dict):
        raise ValueError("Invalid arguments")

    if set(arguments) != {"service_name"}:
        raise ValueError("Unexpected parameters")

    service_name = arguments["service_name"]

    if service_name not in SERVICES:
        raise ValueError("Unknown service")

    print("\nExecuting tool:", tool_name)
    print("Arguments:", arguments)

    result = TOOL_REGISTRY[tool_name](
        service_name=service_name
    )

    print("\nTool result:")
    print(json.dumps(result, indent=4))

    return result


# ---------------------------------------
# 5. Native tool-calling test
# ---------------------------------------

def test_native_tool_calling(query):

    print("\nTEST 1: NATIVE TOOL CALLING")

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content":
                    "Select the most appropriate tool "
                    "for the user's request."
            },
            {
                "role": "user",
                "content": query
            }
        ],
        "tools": TOOLS,
        "stream": False,
        "keep_alive": "10m",
        "options": {
            "temperature": 0,
            "num_ctx": 2048,
            "num_predict": 150
        }
    }

    start = time.perf_counter()

    try:
        response = ollama_request(
            "/api/chat", payload
        )

        elapsed = time.perf_counter() - start

        print(f"LLM latency: {elapsed:.2f}s")

        message = response.get("message", {})

        calls = message.get("tool_calls") or []

        if not calls:
            print("No native tool call generated.")
            print(message.get("content", ""))
            return False

        for call in calls:

            function = call["function"]

            execute_tool(
                function["name"],
                function["arguments"]
            )

        print("\nNative tool execution: SUCCESS")

        return True

    except Exception as error:
        print("Native tool test failed:", error)
        return False


# ---------------------------------------
# 6. Structured tool-selection test
# ---------------------------------------

def test_structured_tool_selection(query):

    print("\nTEST 2: STRUCTURED TOOL SELECTION")

    prompt = f"""
You are an incident investigation agent.

Available tools:

1. get_service_logs:
   Retrieve error logs.

2. get_service_metrics:
   Retrieve performance metrics.

3. get_service_dependencies:
   Retrieve service dependencies.

Allowed services:
{json.dumps(SERVICES)}

Select exactly one appropriate tool.

Return only a JSON object with this structure:

{{
    "tool_name": "tool name",
    "arguments": {{
        "service_name": "service name"
    }}
}}

User query: {query}
"""

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "format": "json",
        "stream": False,
        "keep_alive": "10m",
        "options": {
            "temperature": 0,
            "num_ctx": 2048,
            "num_predict": 100
        }
    }

    start = time.perf_counter()

    try:
        response = ollama_request(
            "/api/chat", payload
        )

        elapsed = time.perf_counter() - start

        print(f"LLM latency: {elapsed:.2f}s")

        content = response["message"]["content"]

        print("\nAI-generated tool selection:")
        print(content)

        selection = json.loads(content)

        execute_tool(
            selection["tool_name"],
            selection["arguments"]
        )

        print("\nStructured tool execution: SUCCESS")

        return True

    except Exception as error:
        print("Structured tool test failed:", error)
        return False


# ---------------------------------------
# 7. Main program
# ---------------------------------------

def main():

    print("AGENTIC AIOPS - TOOL CALLING TEST")

    query = (
        "Retrieve the error logs "
        "of payment-service"
    )

    print("\nUser query:", query)

    native_success = test_native_tool_calling(
        query
    )

    structured_success = (
        test_structured_tool_selection(query)
    )

    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)

    print("Native tool execution:", native_success)
    print("Structured tool execution:",
          structured_success)

    print("\nExpected tool: get_service_logs")
    print("Expected service: payment-service")
    print("Verify both selections against expectation.")


if __name__ == "__main__":
    main()
