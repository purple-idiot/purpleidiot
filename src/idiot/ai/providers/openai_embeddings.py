import json
import math
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ...exceptions import ProviderMalformedResponseError, provider_connection_error, provider_http_error
from ..embeddings import EmbeddingRequest, EmbeddingResponse


class OpenAICompatibleEmbeddingProvider:
    """HTTP adapter for OpenAI-compatible /embeddings endpoints."""

    def __init__(
        self,
        model,
        *,
        api_key=None,
        api_key_env="OPENAI_API_KEY",
        base_url="https://api.openai.com/v1",
        name="openai-compatible-embeddings",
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
            raise ValueError(
                "base_url must be an HTTP(S) URL without credentials, query or fragment"
            )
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

    def embed(self, request):
        if not isinstance(request, EmbeddingRequest):
            raise TypeError("request must be an EmbeddingRequest")

        model = request.model or self.model
        payload = {"model": model, "input": list(request.texts)}
        if request.dimensions is not None:
            payload["dimensions"] = request.dimensions

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        http_request = Request(
            self.base_url + "/embeddings",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(http_request, timeout=self.timeout) as response:
                raw_response = response.read()
            result = json.loads(raw_response.decode("utf-8"))
        except HTTPError as exc:
            raise provider_http_error(exc.code, "embedding provider") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise provider_connection_error(exc, "embedding provider") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderMalformedResponseError(
                "embedding provider returned invalid JSON or text encoding"
            ) from exc

        if not isinstance(result, dict):
            raise ProviderMalformedResponseError(
                "embedding provider response must be a JSON object"
            )

        data = result.get("data")
        if not isinstance(data, list) or len(data) != len(request.texts):
            raise ProviderMalformedResponseError(
                "embedding provider returned an invalid number of embeddings"
            )

        ordered_vectors = [None] * len(request.texts)
        for item in data:
            if not isinstance(item, dict):
                raise ProviderMalformedResponseError(
                    "embedding provider returned an invalid embedding item"
                )
            index = item.get("index")
            vector = item.get("embedding")
            if (
                isinstance(index, bool)
                or not isinstance(index, int)
                or index < 0
                or index >= len(ordered_vectors)
                or ordered_vectors[index] is not None
            ):
                raise ProviderMalformedResponseError(
                    "embedding provider returned invalid embedding indexes"
                )
            if not isinstance(vector, list):
                raise ProviderMalformedResponseError(
                    "embedding provider returned an invalid vector"
                )
            ordered_vectors[index] = vector

        if any(vector is None for vector in ordered_vectors):
            raise ProviderMalformedResponseError(
                "embedding provider response omitted an embedding"
            )

        response_model = result.get("model", model)
        usage = result.get("usage", {})
        if not isinstance(response_model, str) or not response_model.strip():
            raise ProviderMalformedResponseError(
                "embedding provider returned an invalid model identifier"
            )
        if not isinstance(usage, dict):
            raise ProviderMalformedResponseError(
                "embedding provider returned invalid usage metadata"
            )

        try:
            return EmbeddingResponse(
                vectors=ordered_vectors,
                provider=self.name,
                model=response_model,
                usage=usage,
            )
        except (TypeError, ValueError, OverflowError) as exc:
            raise ProviderMalformedResponseError(
                "embedding provider returned invalid vector data"
            ) from exc
