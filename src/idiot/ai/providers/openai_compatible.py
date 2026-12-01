import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ...exceptions import ProviderRequestError
from ..contracts import TextGenerationResponse


class OpenAICompatibleProvider:
    def __init__(
        self,
        model,
        *,
        api_key=None,
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        name="openai-compatible",
        timeout=60,
    ):
        if not model or not model.strip():
            raise ValueError("model must not be empty")
        if not base_url or not base_url.strip():
            raise ValueError("base_url must not be empty")
        if not name or not name.strip():
            raise ValueError("provider name must not be empty")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.name = name
        self.model = model
        self.api_key = api_key or os.getenv(api_key_env)
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate_text(self, request):
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature,
        }
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        http_request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise ProviderRequestError(
                f"AI provider returned HTTP {exc.code}"
            ) from exc
        except URLError as exc:
            raise ProviderRequestError("AI provider connection failed") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderRequestError("AI provider returned an invalid response") from exc
        try:
            message = result["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderRequestError("AI provider response did not contain generated text") from exc
        if isinstance(message, list):
            message = "".join(
                item.get("text", "")
                for item in message
                if isinstance(item, dict) and item.get("type") == "text"
            )
        if not isinstance(message, str) or not message.strip():
            raise ProviderRequestError("AI provider returned empty generated text")
        return TextGenerationResponse(
            text=message,
            provider=self.name,
            model=result.get("model", self.model),
            usage=result.get("usage", {}),
        )
