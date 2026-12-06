"""Versioned reference-dataset manifests with deterministic integrity checks.

A SHA-256 digest detects changes to the serialized manifest payload. It does not
authenticate the publisher, establish source accuracy, or grant data-use rights.
"""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import hmac
import json
import re

from .device_model import _non_empty
from .reference_data import ReferenceDataset

REFERENCE_MANIFEST_SCHEMA_VERSION = "1.0"
REFERENCE_EVIDENCE_CLASSIFICATIONS = (
    "unspecified",
    "synthetic",
    "published_reference",
    "user_measurement",
    "hardware_observation",
)
_DIGEST_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_MANIFEST_KEYS = {
    "manifest_schema_version",
    "dataset",
    "source_uri",
    "citation",
    "publisher",
    "license_terms",
    "retrieved_at",
    "evidence_classification",
    "content_digest",
}


def _optional_text(name, value):
    if value is None:
        return None
    return _non_empty(name, value)


def _retrieval_timestamp(value):
    if value is None:
        return None
    value = _non_empty("retrieved_at", value)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("retrieved_at must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("retrieved_at must include a timezone")
    return value


def _canonical_json(payload):
    """Serialize JSON deterministically, rejecting non-finite/non-JSON values."""
    try:
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError("manifest payload must contain finite JSON values") from exc


@dataclass(frozen=True)
class ReferenceDatasetManifest:
    """Integrity envelope and optional provenance for one ReferenceDataset.

    Missing source, citation, publisher, license and retrieval information stays
    None. Evidence classification defaults to 'unspecified'; it is never inferred.
    """

    dataset: ReferenceDataset
    source_uri: str = None
    citation: str = None
    publisher: str = None
    license_terms: str = None
    retrieved_at: str = None
    evidence_classification: str = "unspecified"
    schema_version: str = REFERENCE_MANIFEST_SCHEMA_VERSION

    def __post_init__(self):
        if not isinstance(self.dataset, ReferenceDataset):
            raise TypeError("dataset must be a ReferenceDataset")
        if self.schema_version != REFERENCE_MANIFEST_SCHEMA_VERSION:
            raise ValueError("unsupported reference manifest schema version")
        for field in ("source_uri", "citation", "publisher", "license_terms"):
            object.__setattr__(self, field, _optional_text(field, getattr(self, field)))
        object.__setattr__(self, "retrieved_at", _retrieval_timestamp(self.retrieved_at))
        if self.evidence_classification not in REFERENCE_EVIDENCE_CLASSIFICATIONS:
            raise ValueError("unsupported evidence classification")

    def _payload(self):
        return {
            "manifest_schema_version": self.schema_version,
            "dataset": self.dataset.as_dict(),
            "source_uri": self.source_uri,
            "citation": self.citation,
            "publisher": self.publisher,
            "license_terms": self.license_terms,
            "retrieved_at": self.retrieved_at,
            "evidence_classification": self.evidence_classification,
        }

    @property
    def content_digest(self):
        """SHA-256 of canonical manifest content, excluding the digest field."""
        encoded = _canonical_json(self._payload()).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def as_dict(self):
        """Return the manifest, including its reproducible SHA-256 digest."""
        payload = self._payload()
        payload["content_digest"] = self.content_digest
        return payload

    def to_json(self):
        """Export canonical UTF-8-compatible JSON text."""
        return _canonical_json(self.as_dict())

    @classmethod
    def from_dict(cls, payload):
        """Import and verify a manifest; reject unsupported versions/tampering."""
        if not isinstance(payload, dict):
            raise TypeError("reference manifest payload must be a dictionary")
        if set(payload) != _MANIFEST_KEYS:
            raise ValueError("manifest fields do not match the supported schema")
        if payload.get("manifest_schema_version") != REFERENCE_MANIFEST_SCHEMA_VERSION:
            raise ValueError("unsupported reference manifest schema version")
        supplied_digest = payload.get("content_digest")
        if not isinstance(supplied_digest, str) or not _DIGEST_PATTERN.match(supplied_digest):
            raise ValueError("content_digest must be a lowercase SHA-256 hex digest")
        manifest = cls(
            dataset=ReferenceDataset.from_dict(payload.get("dataset")),
            source_uri=payload.get("source_uri"),
            citation=payload.get("citation"),
            publisher=payload.get("publisher"),
            license_terms=payload.get("license_terms"),
            retrieved_at=payload.get("retrieved_at"),
            evidence_classification=payload.get("evidence_classification"),
            schema_version=payload.get("manifest_schema_version"),
        )
        if not hmac.compare_digest(manifest.content_digest, supplied_digest):
            raise ValueError("reference manifest content digest mismatch")
        return manifest

    @classmethod
    def from_json(cls, serialized):
        """Import canonical or ordinary JSON text and verify its content digest."""
        if not isinstance(serialized, str):
            raise TypeError("serialized manifest must be a string")
        try:
            payload = json.loads(serialized)
        except (TypeError, ValueError) as exc:
            raise ValueError("serialized manifest is not valid JSON") from exc
        return cls.from_dict(payload)
