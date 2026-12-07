"""Provenance-aware design-rule metadata; no DRC engine is implemented here."""
import hashlib
import json
import math
import re
from dataclasses import dataclass, field

from .pdk import PDKManifest, validate_pdk_manifest


DESIGN_RULE_SCHEMA_VERSION = "1.0"
_RULE_SCOPES = frozenset({"global", "layer", "layer_pair"})
_RULE_SEVERITIES = frozenset({"error", "warning", "info"})
_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")


def _text(value, label, allow_empty=False):
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError("{} must be a non-empty string".format(label))
    return value.strip()


def _metadata(value, label):
    if not isinstance(value, dict):
        raise TypeError("{} must be a dictionary".format(label))
    try:
        return json.loads(json.dumps(value, sort_keys=True, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(label)) from exc


@dataclass(frozen=True)
class DesignRule:
    """One explicit numeric design-rule declaration with source reference."""

    rule_id: str
    rule_type: str
    value: float
    unit: str
    scope: str
    layers: tuple = ()
    severity: str = "error"
    description: str = ""
    source_reference: str = ""
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in ("rule_id", "rule_type", "unit", "scope"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(self, "description", _text(
            self.description, "description", allow_empty=True
        ))
        object.__setattr__(self, "source_reference", _text(
            self.source_reference, "source_reference"
        ))
        if (isinstance(self.value, bool) or not isinstance(self.value, (int, float))
                or self.value <= 0
                or (isinstance(self.value, float) and not math.isfinite(self.value))):
            raise ValueError("rule value must be finite and positive")
        if self.scope not in _RULE_SCOPES:
            raise ValueError("scope must be global, layer or layer_pair")
        if self.severity not in _RULE_SEVERITIES:
            raise ValueError("severity must be error, warning or info")
        if isinstance(self.layers, (str, bytes)):
            raise TypeError("rule layers must be a sequence of layer names")
        layers = tuple(_text(item, "layer name") for item in self.layers)
        if len(set(layers)) != len(layers):
            raise ValueError("rule layer names must be unique")
        required = {"global": 0, "layer": 1, "layer_pair": 2}[self.scope]
        if len(layers) != required:
            raise ValueError("{} scope requires exactly {} layer name(s)".format(
                self.scope, required
            ))
        object.__setattr__(self, "layers", layers)
        object.__setattr__(self, "metadata", _metadata(self.metadata, "rule metadata"))

    def as_dict(self):
        return {
            "rule_id": self.rule_id,
            "rule_type": self.rule_type,
            "value": self.value,
            "unit": self.unit,
            "scope": self.scope,
            "layers": list(self.layers),
            "severity": self.severity,
            "description": self.description,
            "source_reference": self.source_reference,
            "metadata": self.metadata,
        }


@dataclass(frozen=True)
class DesignRuleDeck:
    """Versioned design-rule declarations tied to one exact PDK manifest digest."""

    deck_id: str
    revision: str
    pdk_id: str
    pdk_revision: str
    pdk_manifest_digest: str
    source_provenance: str
    rules: tuple
    metadata: dict = field(default_factory=dict)
    schema_version: str = DESIGN_RULE_SCHEMA_VERSION

    def __post_init__(self):
        for name in ("deck_id", "revision", "pdk_id", "pdk_revision", "source_provenance"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if self.schema_version != DESIGN_RULE_SCHEMA_VERSION:
            raise ValueError("unsupported design-rule schema version")
        if (not isinstance(self.pdk_manifest_digest, str)
                or not _SHA256_PATTERN.fullmatch(self.pdk_manifest_digest)):
            raise ValueError("pdk_manifest_digest must be a lowercase SHA-256 hex digest")
        rules = tuple(self.rules)
        if any(not isinstance(rule, DesignRule) for rule in rules):
            raise TypeError("rules must contain DesignRule values")
        object.__setattr__(self, "rules", rules)
        object.__setattr__(self, "metadata", _metadata(self.metadata, "deck metadata"))

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "deck_id": self.deck_id,
            "revision": self.revision,
            "pdk_id": self.pdk_id,
            "pdk_revision": self.pdk_revision,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "source_provenance": self.source_provenance,
            "rules": [rule.as_dict() for rule in sorted(self.rules, key=lambda item: item.rule_id)],
            "metadata": self.metadata,
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise TypeError("design-rule deck document must be a mapping")
        expected = {
            "schema_version", "deck_id", "revision", "pdk_id", "pdk_revision",
            "pdk_manifest_digest", "source_provenance", "rules", "metadata",
        }
        if set(value) != expected:
            raise ValueError("design-rule deck fields do not match the schema")
        if not isinstance(value["rules"], list):
            raise TypeError("design rules must be a list")
        rule_fields = {
            "rule_id", "rule_type", "value", "unit", "scope", "layers",
            "severity", "description", "source_reference", "metadata",
        }
        rules = []
        for item in value["rules"]:
            if not isinstance(item, dict) or set(item) != rule_fields:
                raise ValueError("design-rule fields do not match the schema")
            if not isinstance(item["layers"], list):
                raise TypeError("rule layers must be a list")
            rules.append(DesignRule(
                item["rule_id"], item["rule_type"], item["value"], item["unit"],
                item["scope"], tuple(item["layers"]), item["severity"],
                item["description"], item["source_reference"], item["metadata"],
            ))
        return cls(
            value["deck_id"], value["revision"], value["pdk_id"],
            value["pdk_revision"], value["pdk_manifest_digest"],
            value["source_provenance"], tuple(rules), value["metadata"],
            value["schema_version"],
        )


@dataclass(frozen=True)
class DesignRuleIssue:
    code: str
    message: str
    objects: tuple = ()

    def as_dict(self):
        return {"code": self.code, "message": self.message, "objects": list(self.objects)}


@dataclass(frozen=True)
class DesignRuleValidationReport:
    passed: bool
    deck_id: str
    revision: str
    rule_count: int
    pdk_manifest_digest: str
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {
            "passed": self.passed,
            "deck_id": self.deck_id,
            "revision": self.revision,
            "rule_count": self.rule_count,
            "pdk_manifest_digest": self.pdk_manifest_digest,
            "errors": [item.as_dict() for item in self.errors],
            "warnings": list(self.warnings),
            "scope": "design_rule_declarations_and_provenance_only_no_drc_execution",
        }


def validate_design_rule_deck(deck, pdk_manifest=None):
    """Validate rule declarations and PDK binding; never evaluates geometry."""
    if not isinstance(deck, DesignRuleDeck):
        raise TypeError("deck must be a DesignRuleDeck")
    if pdk_manifest is not None and not isinstance(pdk_manifest, PDKManifest):
        raise TypeError("pdk_manifest must be a PDKManifest or None")

    errors = []
    if not deck.rules:
        errors.append(DesignRuleIssue(
            "empty_rule_deck", "design-rule deck must contain at least one rule"
        ))
    seen_ids = set()
    for rule in deck.rules:
        if rule.rule_id in seen_ids:
            errors.append(DesignRuleIssue(
                "duplicate_rule_id", "design-rule identifier is duplicated",
                (rule.rule_id,),
            ))
        seen_ids.add(rule.rule_id)

    if pdk_manifest is None:
        warnings = [
            "No PDK manifest supplied; layer references and manifest identity cannot be cross-checked."
        ]
    else:
        warnings = []
        pdk_report = validate_pdk_manifest(pdk_manifest)
        if not pdk_report.passed:
            errors.append(DesignRuleIssue(
                "invalid_pdk_manifest", "referenced PDK manifest failed its own validation",
                (pdk_manifest.pdk_id, pdk_manifest.revision),
            ))
        if pdk_manifest.digest() != deck.pdk_manifest_digest:
            errors.append(DesignRuleIssue(
                "pdk_digest_mismatch", "design-rule deck is bound to a different PDK manifest digest",
                (deck.pdk_id, deck.pdk_revision, pdk_manifest.pdk_id, pdk_manifest.revision),
            ))
        elif (deck.pdk_id != pdk_manifest.pdk_id
              or deck.pdk_revision != pdk_manifest.revision):
            errors.append(DesignRuleIssue(
                "pdk_identity_mismatch", "PDK identity/revision does not match the referenced manifest",
                (deck.pdk_id, deck.pdk_revision, pdk_manifest.pdk_id, pdk_manifest.revision),
            ))
        known_layers = {layer.name for layer in pdk_manifest.layers}
        for rule in deck.rules:
            for layer_name in rule.layers:
                if layer_name not in known_layers:
                    errors.append(DesignRuleIssue(
                        "unknown_layer", "design rule references a layer absent from the PDK manifest",
                        (rule.rule_id, layer_name),
                    ))

    errors.sort(key=lambda item: (item.code, item.objects, item.message))
    warnings.extend((
        "Rule values, units, severity and source references are caller-declared metadata.",
        "No geometry is evaluated and no DRC/LVS, electrical, mask or foundry sign-off is performed.",
    ))
    return DesignRuleValidationReport(
        not errors, deck.deck_id, deck.revision, len(deck.rules),
        deck.pdk_manifest_digest, tuple(errors), tuple(dict.fromkeys(warnings)),
    )
