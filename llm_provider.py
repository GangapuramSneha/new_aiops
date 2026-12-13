
import json
import time
import uuid
import urllib.request
import urllib.error

from config import (
    LLM_PROVIDER,
    OLLAMA_URL,
    LLM_MODEL,
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
    LLM_TIMEOUT,
    LLM_TEMPERATURE,
    LLM_MAX_TOKENS,
    LLM_CONTEXT_SIZE,
    LLM_KEEP_ALIVE,
    EMBEDDING_KEEP_ALIVE
)


class LLMProviderError(RuntimeError):
    """Raised when the AI provider fails."""
    pass


class OllamaProvider:

    def __init__(self, model=LLM_MODEL):
        self.model = model
        self.base_url = OLLAMA_URL

    # Common HTTP communication
    def _request(self, endpoint, payload):

        url = self.base_url + endpoint

        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:

            with urllib.request.urlopen(
                request,
                timeout=LLM_TIMEOUT
            ) as response:

                return json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as error:

            details = error.read().decode(
                "utf-8", errors="replace"
            )

            raise LLMProviderError(
                f"Ollama HTTP {error.code}: {details}"
            ) from error

        except (
            urllib.error.URLError,
            TimeoutError,
            json.JSONDecodeError
        ) as error:

            raise LLMProviderError(
                f"Ollama request failed: {error}"
            ) from error

    # Generate an AI response
    def chat(
        self,
        messages,
        tools=None,
        json_mode=False,
        max_tokens=LLM_MAX_TOKENS,
        *, json_schema=None
    ):

        trace_id = str(uuid.uuid4())

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": LLM_KEEP_ALIVE,
            "options": {
                "temperature": LLM_TEMPERATURE,
                "num_predict": max_tokens,
                "num_ctx": LLM_CONTEXT_SIZE
            }
        }

        if tools is not None:
            payload["tools"] = tools

        if json_schema is not None:
            payload["format"] = json_schema
        elif json_mode:
            payload["format"] = "json"

        start = time.perf_counter()

        response = self._request(
            "/api/chat",
            payload
        )

        latency = time.perf_counter() - start

        message = response.get("message")

        if not isinstance(message, dict):
            raise LLMProviderError(
                "Missing or invalid AI response message"
            )

        metrics = {
            "trace_id": trace_id,
            "provider": "ollama",
            "model": self.model,
            "latency_seconds": round(latency, 2),
            "input_tokens": response.get(
                "prompt_eval_count", 0
            ),
            "output_tokens": response.get(
                "eval_count", 0
            ),
            "load_time_seconds": round(
                response.get("load_duration", 0) / 1e9,
                2
            )
        }

        return {
            "content": message.get("content", ""),
            "tool_calls": message.get("tool_calls") or [],
            "message": message,
            "metrics": metrics
        }

    # Generate structured JSON
    def generate_json(
        self,
        prompt,
        max_tokens=LLM_MAX_TOKENS,
        *, json_schema=None
    ):

        result = self.chat(
            messages=[
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            json_mode=True,
            max_tokens=max_tokens,
            json_schema=json_schema
        )

        try:
            parsed = json.loads(result["content"])

        except json.JSONDecodeError as error:

            raise LLMProviderError(
                "LLM returned invalid JSON"
            ) from error

        if not isinstance(parsed, dict):

            raise LLMProviderError(
                "Expected a JSON object"
            )

        return {
            "data": parsed,
            "metrics": result["metrics"]
        }

    # Generate embeddings
    def embed(self, text):

        if not isinstance(text, str) or not text.strip():


            raise ValueError(
                "Embedding input must be non-empty text"
            )

        payload = {
            "model": EMBEDDING_MODEL,
            "input": text,
            "keep_alive": EMBEDDING_KEEP_ALIVE
        }

        response = self._request(
            "/api/embed",
            payload
        )

        embeddings = response.get("embeddings", [])

        if not embeddings:

            raise LLMProviderError(
                "No embedding returned"
            )

        vector = embeddings[0]

        if len(vector) != EMBEDDING_DIMENSION:

            raise LLMProviderError(
                "Unexpected embedding dimension"
            )

        return vector


# Provider factory
def get_llm_provider(model=None):

    if LLM_PROVIDER == "ollama":

        return OllamaProvider(
            model=model or LLM_MODEL
        )

    raise LLMProviderError(
        f"Provider '{LLM_PROVIDER}' "
        "is not implemented yet"
    )
