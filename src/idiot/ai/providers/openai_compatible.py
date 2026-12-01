import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ...exceptions import ProviderRequestError
from ..contracts import TextGenerationRequest, TextGenerationResponse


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
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("provider name must be a non-empty string")
        if not isinstance(api_key_env, str) or not api_key_env.strip():
            raise ValueError("api_key_env must be a non-empty string")
        if api_key is not None and not isinstance(api_key, str):
            raise TypeError("api_key must be a string or None")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError("base_url must be a non-empty URL")
        parsed_url = urlsplit(base_url)
        if (
            parsed_url.scheme not in ("http", "https")
            or not parsed_url.netloc
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError("base_url must be an HTTP(S) URL without credentials, query or fragment")
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(timeout)
            or timeout <= 0
        ):
            raise ValueError("timeout must be a finite positive number")

        self.name = name.strip()
        self.model = model.strip()
        self.api_key = api_key if api_key is not None else os.getenv(api_key_env)
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)

    def generate_text(self, request):
        if not isinstance(request, TextGenerationRequest):
            raise TypeError("request must be a TextGenerationRequest")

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
                raw_response = response.read()
            result = json.loads(raw_response.decode("utf-8"))
        except HTTPError as exc:
            raise ProviderRequestError(
                "AI provider returned HTTP {}".format(exc.code)
            ) from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise ProviderRequestError("AI provider connection failed") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderRequestError("AI provider returned invalid JSON or text encoding") from exc

        if not isinstance(result, dict):
            raise ProviderRequestError("AI provider response must be a JSON object")
        try:
            choices = result["choices"]
            first_choice = choices[0]
            message = first_choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderRequestError(
                "AI provider response did not contain a completion message"
            ) from exc

        if isinstance(message, list):
            text_parts = []
            for item in message:
                if not isinstance(item, dict):
                    raise ProviderRequestError("AI provider returned an invalid content part")
                if item.get("type") == "text":
                    part_text = item.get("text")
                    if not isinstance(part_text, str):
                        raise ProviderRequestError("AI provider returned an invalid text content part")
                    text_parts.append(part_text)
            message = "".join(text_parts)

        if not isinstance(message, str) or not message.strip():
            raise ProviderRequestError("AI provider returned empty or unsupported generated content")

        response_model = result.get("model", self.model)
        usage = result.get("usage", {})
        if response_model is not None and not isinstance(response_model, str):
            raise ProviderRequestError("AI provider returned an invalid model identifier")
        if not isinstance(usage, dict):
            raise ProviderRequestError("AI provider returned invalid usage metadata")

        return TextGenerationResponse(
            text=message,
            provider=self.name,
            model=response_model,
            usage=usage,
        )
