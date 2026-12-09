"""Quenting-owned quantum engineering requirement records.

This model deliberately preserves Quenting's quantum-domain terminology and
does not impose these fields on TACTO or the UEIF neutral core.
"""
import json
import math
from dataclasses import dataclass, field
from uuid import uuid4


_CATEGORIES = frozenset({
    "logical", "platform", "connectivity", "performance",
    "reliability", "fabrication", "software", "other",
})
_PRIORITIES = frozenset({"critical", "high", "medium", "low"})
_STATUSES = frozenset({"proposed", "approved", "implemented", "verified", "rejected"})
_METHODS = frozenset({"simulation", "analysis", "inspection", "measurement", "demonstration", "not_set"})


def _text(value, label, allow_empty=False):
    if not isinstance(value, str):
        raise TypeError("{} must be a string".format(label))
    value = value.strip()
    if not value and not allow_empty:
        raise ValueError("{} must not be empty".format(label))
    return value


def _json_mapping(value):
    if not isinstance(value, dict):
        raise TypeError("constraints must be a dictionary")
    try:
        return json.loads(json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ))
    except (TypeError, ValueError) as exc:
        raise ValueError("constraints must contain finite JSON-compatible values") from exc


@dataclass(frozen=True)
class QuantumRequirement:
    title: str
    statement: str
    category: str = "logical"
    priority: str = "medium"
    status: str = "proposed"
    verification_method: str = "not_set"
    target_value: object = None
    unit: str = ""
    constraints: dict = field(default_factory=dict)
    source_ref: str = "unknown"
    owner_ref: str = "unassigned"
    requirement_id: str = field(default_factory=lambda: uuid4().hex)

    def __post_init__(self):
        object.__setattr__(self, "title", _text(self.title, "title"))
        object.__setattr__(self, "statement", _text(self.statement, "statement"))
        object.__setattr__(self, "unit", _text(self.unit, "unit", True))
        object.__setattr__(self, "source_ref", _text(self.source_ref, "source_ref"))
        object.__setattr__(self, "owner_ref", _text(self.owner_ref, "owner_ref"))
        if (
            not isinstance(self.requirement_id, str)
            or len(self.requirement_id) != 32
            or any(ch not in "0123456789abcdef" for ch in self.requirement_id)
        ):
            raise ValueError("requirement_id must be a 32-character lowercase hexadecimal ID")
        if self.category not in _CATEGORIES:
            raise ValueError("unsupported quantum requirement category")
        if self.priority not in _PRIORITIES:
            raise ValueError("unsupported quantum requirement priority")
        if self.status not in _STATUSES:
            raise ValueError("unsupported quantum requirement status")
        if self.verification_method not in _METHODS:
            raise ValueError("unsupported quantum requirement verification method")
        if self.target_value is not None:
            if isinstance(self.target_value, bool) or not isinstance(
                self.target_value, (str, int, float)
            ):
                raise TypeError("target_value must be a JSON scalar or None")
            if isinstance(self.target_value, float) and not math.isfinite(self.target_value):
                raise ValueError("target_value must be finite")
        object.__setattr__(self, "constraints", _json_mapping(self.constraints))

    def to_dict(self):
        return {
            "requirement_id": self.requirement_id,
            "title": self.title,
            "statement": self.statement,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "verification_method": self.verification_method,
            "target_value": self.target_value,
            "unit": self.unit,
            "constraints": self.constraints,
            "source_ref": self.source_ref,
            "owner_ref": self.owner_ref,
        }


__all__ = ["QuantumRequirement"]
