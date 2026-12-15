import time

import httpx

from app.ai.base import AIProvider, AIRequest, AIResult, ProviderError, estimate_tokens

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, *, base_url: str = "", timeout: float = 30.0) -> None:
        self._api_key = api_key
        self.model = model
        self._base_url = (base_url or DEFAULT_BASE_URL).rstrip("/")
        self._timeout = timeout

    def complete(self, request: AIRequest) -> AIResult:
        payload = {
            "system_instruction": {"parts": [{"text": request.system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": request.user_prompt}]}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._api_key}
        url = f"{self._base_url}/models/{self.model}:generateContent"
        started = time.perf_counter()
        try:
            response = httpx.post(url, json=payload, headers=headers, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise ProviderError("gemini timeout") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"gemini network error: {type(exc).__name__}") from exc

        if response.status_code >= 400:
            retryable = response.status_code in (408, 409, 429) or response.status_code >= 500
            raise ProviderError(f"gemini http {response.status_code}: {response.text[:300]}", retryable=retryable)

        data = response.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("gemini returned an unexpected payload", retryable=False) from exc

        usage = data.get("usageMetadata") or {}
        return AIResult(
            text=text.strip(),
            provider=self.name,
            model=self.model,
            input_tokens=int(usage.get("promptTokenCount") or estimate_tokens(request.user_prompt)),
            output_tokens=int(usage.get("candidatesTokenCount") or estimate_tokens(text)),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )