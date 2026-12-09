"""Language-neutral JSON-lines wire contract for optional UEIF adapter runtimes.

This module validates messages and handshakes only. It does not spawn processes,
open pipes/sockets, discover adapters, or execute foreign-language code.
"""
import json
from dataclasses import dataclass

from .compatibility import (
    UEIF_API_VERSION, ApiVersion, ApiCompatibilityResult,
    negotiate_api_compatibility,
)
from .contracts import ToolCapabilities


ADAPTER_WIRE_PROTOCOL = "ueif.adapter.v1"
ADAPTER_WIRE_MAX_MESSAGE_BYTES = 1024 * 1024
_REQUEST_METHODS = frozenset(("initialize", "submit", "status", "cancel", "shutdown"))


def _text(value, label, maximum=128):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError("{} must be a non-empty string of at most {} characters".format(label, maximum))
    return value.strip()


def _strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-finite JSON numbers are not permitted: {}".format(value))


def _json_object(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a JSON object".format(label))
    try:
        return json.loads(
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False),
            object_pairs_hook=_strict_object,
            parse_constant=_reject_constant,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(label)) from exc


def _encode(value):
    rendered = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    encoded = rendered.encode("utf-8")
    if len(encoded) > ADAPTER_WIRE_MAX_MESSAGE_BYTES:
        raise ValueError("wire message exceeds maximum size")
    return rendered + "\n"


def encode_request(message_id, method, params=None):
    """Encode one request line using a fixed method allowlist."""
    message_id = _text(message_id, "message_id")
    if not isinstance(method, str) or method not in _REQUEST_METHODS:
        raise ValueError("unsupported adapter wire method")
    params = {} if params is None else _json_object(params, "params")
    return _encode({
        "protocol": ADAPTER_WIRE_PROTOCOL,
        "kind": "request",
        "id": message_id,
        "method": method,
        "params": params,
    })


def encode_response(message_id, result):
    """Encode one successful response line."""
    return _encode({
        "protocol": ADAPTER_WIRE_PROTOCOL,
        "kind": "response",
        "id": _text(message_id, "message_id"),
        "result": _json_object(result, "result"),
    })


def encode_error(message_id, code, message):
    """Encode one normalized error response line."""
    return _encode({
        "protocol": ADAPTER_WIRE_PROTOCOL,
        "kind": "error",
        "id": _text(message_id, "message_id"),
        "error": {
            "code": _text(code, "error.code"),
            "message": _text(message, "error.message", maximum=2048),
        },
    })


def decode_message(line):
    """Decode and strictly validate one UTF-8 JSON-lines message."""
    if isinstance(line, bytes):
        try:
            line = line.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("wire message must be UTF-8") from exc
    if not isinstance(line, str):
        raise TypeError("wire message must be str or bytes")
    if len(line.encode("utf-8")) > ADAPTER_WIRE_MAX_MESSAGE_BYTES:
        raise ValueError("wire message exceeds maximum size")
    raw = line.strip()
    if not raw:
        raise ValueError("wire message must not be empty")
    try:
        value = json.loads(
            raw, object_pairs_hook=_strict_object, parse_constant=_reject_constant
        )
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("wire message is not valid JSON") from exc
    if not isinstance(value, dict):
        raise ValueError("wire message must be a JSON object")
    kind = value.get("kind")
    common = {"protocol", "kind", "id"}
    if value.get("protocol") != ADAPTER_WIRE_PROTOCOL:
        raise ValueError("unsupported adapter wire protocol")
    _text(value.get("id"), "message id")
    if kind == "request":
        if set(value) != common | {"method", "params"}:
            raise ValueError("request message has missing or unsupported fields")
        if not isinstance(value["method"], str) or value["method"] not in _REQUEST_METHODS:
            raise ValueError("unsupported adapter wire method")
        _json_object(value["params"], "params")
    elif kind == "response":
        if set(value) != common | {"result"}:
            raise ValueError("response message has missing or unsupported fields")
        _json_object(value["result"], "result")
    elif kind == "error":
        if set(value) != common | {"error"}:
            raise ValueError("error message has missing or unsupported fields")
        error = value["error"]
        if not isinstance(error, dict) or set(error) != {"code", "message"}:
            raise ValueError("error must contain exactly code and message")
        _text(error["code"], "error.code")
        _text(error["message"], "error.message", maximum=2048)
    else:
        raise ValueError("unsupported adapter wire message kind")
    return value


@dataclass(frozen=True)
class AdapterWireHandshake:
    """Adapter identity, capabilities and supported UEIF API compatibility range."""
    adapter_id: str
    adapter_version: str
    minimum_ueif_api: str
    maximum_ueif_api: str
    capabilities: ToolCapabilities
    protocol: str = ADAPTER_WIRE_PROTOCOL

    def __post_init__(self):
        _text(self.adapter_id, "adapter_id")
        _text(self.adapter_version, "adapter_version")
        if self.protocol != ADAPTER_WIRE_PROTOCOL:
            raise ValueError("unsupported adapter wire protocol")
        minimum = ApiVersion.parse(self.minimum_ueif_api)
        maximum = ApiVersion.parse(self.maximum_ueif_api)
        if minimum > maximum or minimum.major != maximum.major:
            raise ValueError("UEIF API compatibility range must be ordered and same-major")
        if not isinstance(self.capabilities, ToolCapabilities):
            raise TypeError("capabilities must be ToolCapabilities")
        if self.capabilities.adapter_id != self.adapter_id:
            raise ValueError("handshake adapter_id must match capabilities")
        if self.capabilities.adapter_version != self.adapter_version:
            raise ValueError("handshake adapter_version must match capabilities")

    def as_dict(self):
        return {
            "protocol": self.protocol,
            "adapter_id": self.adapter_id,
            "adapter_version": self.adapter_version,
            "minimum_ueif_api": str(ApiVersion.parse(self.minimum_ueif_api)),
            "maximum_ueif_api": str(ApiVersion.parse(self.maximum_ueif_api)),
            "capabilities": self.capabilities.as_dict(),
        }

    @classmethod
    def from_dict(cls, value):
        data = _json_object(value, "handshake")
        expected = {
            "protocol", "adapter_id", "adapter_version",
            "minimum_ueif_api", "maximum_ueif_api", "capabilities",
        }
        if set(data) != expected:
            raise ValueError("handshake has missing or unsupported fields")
        if not isinstance(data["capabilities"], dict):
            raise TypeError("handshake capabilities must be an object")
        return cls(
            adapter_id=data["adapter_id"],
            adapter_version=data["adapter_version"],
            minimum_ueif_api=data["minimum_ueif_api"],
            maximum_ueif_api=data["maximum_ueif_api"],
            capabilities=ToolCapabilities(**data["capabilities"]),
            protocol=data["protocol"],
        )


def evaluate_handshake_compatibility(handshake, host_api_version=UEIF_API_VERSION):
    """Check the handshake's inclusive API range without loading adapter code."""
    if not isinstance(handshake, AdapterWireHandshake):
        raise TypeError("handshake must be an AdapterWireHandshake")
    return negotiate_api_compatibility(
        host_api_version, handshake.minimum_ueif_api, handshake.maximum_ueif_api
    )


__all__ = [
    "ADAPTER_WIRE_PROTOCOL", "ADAPTER_WIRE_MAX_MESSAGE_BYTES",
    "encode_request", "encode_response", "encode_error", "decode_message",
    "AdapterWireHandshake", "evaluate_handshake_compatibility",
]
