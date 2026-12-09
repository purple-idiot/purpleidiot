"""Host-owned secret-provider boundary for UEIF.

Only opaque secret references may cross request/model boundaries. Secret bytes are
resolved by trusted host code and exposed to a trusted adapter only through a
short-lived lease. This module does not implement a vault or persist credentials.
"""
import re
from dataclasses import dataclass


SECRET_PROVIDER_SCHEMA_VERSION = "1.0"
_IDENTIFIER = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")


def _identifier(value, field):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError("{} must be a stable lowercase identifier".format(field))
    return value


def _opaque_id(value, field):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError("{} must be a non-empty trimmed opaque identifier".format(field))
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("{} contains a control character".format(field))
    return value


@dataclass(frozen=True)
class SecretReference:
    """Immutable non-secret pointer to a host-managed secret."""

    provider_id: str
    secret_id: str
    version: object = None
    allowed_purposes: tuple = ()

    def __post_init__(self):
        object.__setattr__(self, "provider_id", _identifier(self.provider_id, "provider_id"))
        object.__setattr__(self, "secret_id", _opaque_id(self.secret_id, "secret_id"))
        if self.version is not None:
            object.__setattr__(self, "version", _opaque_id(self.version, "version"))
        if isinstance(self.allowed_purposes, str) or not isinstance(
            self.allowed_purposes, (tuple, list)
        ):
            raise TypeError("allowed_purposes must be a sequence")
        purposes = tuple(
            _identifier(item, "allowed_purposes") for item in self.allowed_purposes
        )
        if len(purposes) != len(set(purposes)):
            raise ValueError("allowed_purposes must not contain duplicates")
        object.__setattr__(self, "allowed_purposes", purposes)

    def as_dict(self):
        """Return reference metadata only; never returns secret material."""
        return {
            "provider_id": self.provider_id,
            "secret_id": self.secret_id,
            "version": self.version,
            "allowed_purposes": list(self.allowed_purposes),
        }


class SecretLease:
    """Short-lived, explicitly closeable secret buffer for trusted adapter code.

    Use as a context manager. The exported memoryview is released and the
    backing bytearray is overwritten on close. Python cannot guarantee erasure
    of copies made by callers or copies retained by an external provider/runtime.
    """

    __slots__ = ("provider_id", "secret_id", "_buffer", "_view", "_closed")

    def __init__(self, reference, material):
        self.provider_id = reference.provider_id
        self.secret_id = reference.secret_id
        self._buffer = bytearray(material)
        self._view = None
        self._closed = False

    @property
    def closed(self):
        return self._closed

    def __enter__(self):
        if self._closed:
            raise RuntimeError("secret lease is closed")
        if self._view is None:
            self._view = memoryview(self._buffer)
        return self._view

    def close(self):
        if self._closed:
            return
        if self._view is not None:
            self._view.release()
            self._view = None
        for index in range(len(self._buffer)):
            self._buffer[index] = 0
        self._closed = True

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()
        return False

    def __repr__(self):
        return "SecretLease(provider_id={!r}, secret_id={!r}, closed={!r})".format(
            self.provider_id, self.secret_id, self._closed
        )

    __str__ = __repr__

    def __reduce__(self):
        raise TypeError("secret leases cannot be serialized")


class SecretProviderBoundary:
    """Resolve references through trusted host-configured providers only.

    Each provider must implement get_secret(secret_id, version=None), returning
    bytes, bytearray or text. authorize_access is a trusted host callback that
    receives only reference metadata and the requested purpose. Neither callback
    can be supplied or replaced by an EDA request or model-generated content.
    """

    def __init__(self, providers, authorize_access):
        if not isinstance(providers, dict) or not providers:
            raise ValueError("providers must be a non-empty host-configured mapping")
        normalized = {}
        for provider_id, provider in providers.items():
            key = _identifier(provider_id, "provider_id")
            if not callable(getattr(provider, "get_secret", None)):
                raise TypeError("provider {!r} must implement get_secret".format(key))
            normalized[key] = provider
        if not callable(authorize_access):
            raise TypeError("authorize_access must be a trusted host callback")
        self._providers = normalized
        self._authorize_access = authorize_access

    def resolve(self, reference, purpose):
        """Return a lease after host authorization; never logs or returns raw bytes."""
        if not isinstance(reference, SecretReference):
            raise TypeError("reference must be a SecretReference")
        purpose = _identifier(purpose, "purpose")
        if reference.allowed_purposes and purpose not in reference.allowed_purposes:
            raise PermissionError("secret reference does not allow this purpose")
        provider = self._providers.get(reference.provider_id)
        if provider is None:
            raise PermissionError("secret provider is not configured")
        authorization_failed = False
        try:
            authorized = self._authorize_access(reference, purpose)
        except Exception:
            authorization_failed = True
            authorized = False
        if authorization_failed:
            raise PermissionError("secret access authorization failed")
        if authorized is not True:
            raise PermissionError("secret access is not authorized")
        provider_failed = False
        try:
            material = provider.get_secret(reference.secret_id, version=reference.version)
        except Exception:
            provider_failed = True
            material = None
        if provider_failed:
            raise RuntimeError("secret provider resolution failed")
        if isinstance(material, str):
            material = material.encode("utf-8")
        elif isinstance(material, bytearray):
            material = bytes(material)
        if not isinstance(material, bytes) or not material:
            raise RuntimeError("secret provider returned invalid secret material")
        return SecretLease(reference, material)


__all__ = [
    "SECRET_PROVIDER_SCHEMA_VERSION",
    "SecretReference",
    "SecretLease",
    "SecretProviderBoundary",
]
