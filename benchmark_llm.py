
import json
import time
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434"

MODELS = [
    "llama-3.2-3b-it:latest",
    "qwen-2.5.1-coder-it:latest",
    "gemma-3-4b-it:latest"
]

PROMPT = """
You are an enterprise incident investigation assistant.

Analyze the following synthetic evidence:

E1: Deployment changed database connection pool size
    from 100 to 5.What is the root cause analysis fo r
E2: Database connection pool utilization reached 100%.
E3: Application logs show database connection timeouts.
E4: API requests return HTTP 503 errors.
E5: Database CPU utilization is normal at 30%.

Return only a JSON object containing:
- root_cause
- severity
- evidence_ids (list of evidence IDs)
- remediation
- confidence (number between 0 and 1)

Keep the response concise.
"""


def ollama_request(endpoint, payload=None, timeout=120):
    url = OLLAMA_URL + endpoint

    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data is not None else "GET"
    )

    with urllib.request.urlopen(
        request, timeout=timeout
    ) as response:
        return json.loads(response.read().decode("utf-8"))


def get_installed_models():
    response = ollama_request("/api/tags")
    return [
        model["name"]
        for model in response.get("models", [])
    ]


def validate_response(answer):
    required_fields = {
        "root_cause",
        "severity",
        "evidence_ids",
        "remediation",
        "confidence"
    }

    try:
        parsed = json.loads(answer)

        if not isinstance(parsed, dict):
            return False, None

        if not required_fields.issubset(parsed):
            return False, parsed

        evidence = parsed["evidence_ids"]
        confidence = parsed["confidence"]

        valid = (
            isinstance(parsed["root_cause"], str)
            and bool(parsed["root_cause"].strip())
            and isinstance(parsed["severity"], str)
            and isinstance(parsed["remediation"], str)
            and isinstance(evidence, list)
            and bool(evidence)
            and all(
                item in ["E1", "E2", "E3", "E4", "E5"]
                for item in evidence
            )
            and type(confidence) in (int, float)
            and 0 <= confidence <= 1
        )

        return valid, parsed

    except (json.JSONDecodeError, TypeError):
        return False, None


def benchmark_model(model):
    print("\n" + "=" * 60)
    print("Testing model:", model)
    print("=" * 60)

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": PROMPT
            }
        ],
        "stream": False,
        "format": "json",
        "keep_alive": 0,
        "options": {
            "temperature": 0,
            "num_predict": 220,
            "num_ctx": 2048
        }
    }

    start_time = time.perf_counter()

    try:
        result = ollama_request("/api/chat", payload)

        latency = time.perf_counter() - start_time

        answer = result["message"]["content"]

        valid_json, parsed = validate_response(answer)

        input_tokens = result.get("prompt_eval_count", 0)
        output_tokens = result.get("eval_count", 0)

        load_time = result.get("load_duration", 0) / 1e9
        generation_time = result.get("eval_duration", 0) / 1e9

        tokens_per_second = (
            output_tokens / generation_time
            if generation_time > 0
            else 0
        )

        print(f"Response time: {latency:.2f} seconds")
        print(f"Model loading time: {load_time:.2f} seconds")
        print(f"Input tokens: {input_tokens}")
        print(f"Output tokens: {output_tokens}")
        print(f"Generation speed: {tokens_per_second:.2f} tokens/sec")
        print(f"Valid structured response: {valid_json}")

        print("\nModel response:")

        if parsed is not None:
            print(json.dumps(parsed, indent=4))
        else:
            print(answer)

        return {
            "model": model,
            "latency": latency,
            "valid": valid_json,
            "response": parsed
        }

    except Exception as error:
        print("Benchmark failed:", error)
        return None


def main():
    print("AGENTIC AIOPS - LOCAL LLM BENCHMARK")

    try:
        installed_models = get_installed_models()
    except Exception as error:
        print("Unable to connect to Ollama:", error)
        return

    results = []

    for model in MODELS:
        if model not in installed_models:
            print("Model not available:", model)
            continue

        result = benchmark_model(model)

        if result is not None:
            results.append(result)

    print("\n" + "=" * 60)
    print("BENCHMARK SUMMARY")
    print("=" * 60)

    for result in sorted(
        results, key=lambda item: item["latency"]
    ):
        print(
            f"{result['model']} | "
            f"{result['latency']:.2f}s | "
            f"Valid JSON: {result['valid']}"
        )

    print("\nReview root cause and remediation correctness")
    print("before selecting the final model.")


if __name__ == "__main__":
    main()
