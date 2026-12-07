"""Q10.5 reliability, qualification and manufacturing integration evidence.

Provider-neutral, append-only records for reliability exposures, qualification
plans and externally produced adapter results. This module does not run tests,
operate equipment, contact MES/foundry systems, infer acceleration factors,
certify products or authorize production.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime


RELIABILITY_QUALIFICATION_SCHEMA_VERSION = "1.0"
_EVIDENCE_CLASSES = frozenset((
    "measured", "user_measurement", "hardware_observation",
    "published_reference", "synthetic", "simulated", "unspecified",
))
_EXPOSURE_UNITS = frozenset(("hours", "cycles", "thermal_cycles", "power_cycles"))
_EVIDENCE_STATUSES = frozenset(("passed", "failed", "not_run", "informational"))
_ADAPTER_SYSTEMS = frozenset(("mes", "foundry", "qms", "other"))
_ADAPTER_RESULT_STATUSES = frozenset(("accepted", "rejected", "pending", "not_submitted", "error"))


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(field))
    return value.strip()


def _finite(value, field, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(field))
    value = float(value)
    if positive and value <= 0:
        raise ValueError("{} must be positive".format(field))
    return value


def _utc(value, field):
    value = _text(value, field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("{} must be an ISO-8601 timestamp".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(field))
    return value


def _metadata(value, field="metadata"):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(field))
    try:
        return json.loads(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(field)) from exc


def _classification(value):
    value = _text(value, "evidence_classification")
    if value not in _EVIDENCE_CLASSES:
        raise ValueError("unsupported evidence classification: {}".format(value))
    return value


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ReliabilityTestPlan:
    """A declared reliability plan; stress and acceptance inputs are caller-owned."""

    plan_id: str
    revision: int
    product_id: str
    product_revision: str
    test_method: str
    exposure_unit: str
    sample_ids: tuple
    stress_conditions: dict
    acceptance_criteria: dict
    source_reference: str
    evidence_classification: str
    created_at_utc: str
    created_by: str
    metadata: dict = None

    @classmethod
    def create(cls, plan_id, revision, product_id, product_revision, test_method,
               exposure_unit, sample_ids, stress_conditions, acceptance_criteria,
               source_reference, evidence_classification, created_at_utc,
               created_by, metadata=None):
        plan_id = _text(plan_id, "plan_id")
        if isinstance(revision, bool) or not isinstance(revision, int) or revision < 1:
            raise ValueError("revision must be a positive integer")
        product_id = _text(product_id, "product_id")
        product_revision = _text(product_revision, "product_revision")
        test_method = _text(test_method, "test_method")
        if exposure_unit not in _EXPOSURE_UNITS:
            raise ValueError("unsupported exposure_unit")
        if not isinstance(sample_ids, (list, tuple)) or not sample_ids:
            raise ValueError("sample_ids must be a non-empty array")
        samples = tuple(_text(item, "sample_id") for item in sample_ids)
        if len(samples) != len(set(samples)):
            raise ValueError("sample_ids must be unique")
        stress = _metadata(stress_conditions, "stress_conditions")
        if not stress:
            raise ValueError("stress_conditions must not be empty")
        criteria = _metadata(acceptance_criteria, "acceptance_criteria")
        if not criteria:
            raise ValueError("acceptance_criteria must not be empty")
        return cls(plan_id, revision, product_id, product_revision, test_method,
                   exposure_unit, samples, stress, criteria,
                   _text(source_reference, "source_reference"),
                   _classification(evidence_classification),
                   _utc(created_at_utc, "created_at_utc"),
                   _text(created_by, "created_by"), _metadata(metadata))

    def as_dict(self):
        return {
            "plan_id": self.plan_id, "revision": self.revision,
            "product_id": self.product_id, "product_revision": self.product_revision,
            "test_method": self.test_method, "exposure_unit": self.exposure_unit,
            "sample_ids": list(self.sample_ids), "stress_conditions": self.stress_conditions,
            "acceptance_criteria": self.acceptance_criteria,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "created_at_utc": self.created_at_utc, "created_by": self.created_by,
            "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class ReliabilityExposure:
    """One sample's observed exposure, including right-censored non-failure runs."""

    exposure_id: str
    plan_id: str
    sample_id: str
    exposure: float
    exposure_unit: str
    failed: bool
    failure_mode: str
    observed_at_utc: str
    source_reference: str
    evidence_classification: str
    evidence_references: tuple = ()
    metadata: dict = None

    @classmethod
    def create(cls, exposure_id, plan_id, sample_id, exposure, exposure_unit,
               failed, observed_at_utc, source_reference, evidence_classification,
               failure_mode=None, evidence_references=(), metadata=None):
        if not isinstance(failed, bool):
            raise TypeError("failed must be boolean")
        if exposure_unit not in _EXPOSURE_UNITS:
            raise ValueError("unsupported exposure_unit")
        if not isinstance(evidence_references, (list, tuple)):
            raise ValueError("evidence_references must be an array")
        refs = tuple(_text(item, "evidence_reference") for item in evidence_references)
        if len(refs) != len(set(refs)):
            raise ValueError("evidence_references must be unique")
        mode = "" if failure_mode is None else _text(failure_mode, "failure_mode")
        if failed and not mode:
            raise ValueError("failed exposures require a failure_mode")
        if not failed and mode:
            raise ValueError("non-failure exposure cannot declare a failure_mode")
        return cls(
            _text(exposure_id, "exposure_id"), _text(plan_id, "plan_id"),
            _text(sample_id, "sample_id"), _finite(exposure, "exposure", positive=True),
            exposure_unit, failed, mode, _utc(observed_at_utc, "observed_at_utc"),
            _text(source_reference, "source_reference"),
            _classification(evidence_classification), refs, _metadata(metadata),
        )

    def as_dict(self):
        return {
            "exposure_id": self.exposure_id, "plan_id": self.plan_id,
            "sample_id": self.sample_id, "exposure": self.exposure,
            "exposure_unit": self.exposure_unit, "failed": self.failed,
            "failure_mode": self.failure_mode or None, "observed_at_utc": self.observed_at_utc,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "evidence_references": list(self.evidence_references),
            "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class ReliabilitySummary:
    plan_id: str
    sample_count: int
    total_exposure: float
    exposure_unit: str
    failures: int
    censored_samples: int
    observed_failure_rate: float
    observed_mtbf: object
    failure_modes: dict
    evidence_classifications: tuple
    scope: str = "descriptive_exposure_summary_not_accelerated_life_model_or_qualification"

    def as_dict(self):
        return {
            "plan_id": self.plan_id, "sample_count": self.sample_count,
            "total_exposure": self.total_exposure, "exposure_unit": self.exposure_unit,
            "failures": self.failures, "censored_samples": self.censored_samples,
            "observed_failure_rate": self.observed_failure_rate,
            "observed_mtbf": self.observed_mtbf,
            "failure_modes": dict(self.failure_modes),
            "evidence_classifications": list(self.evidence_classifications),
            "scope": self.scope,
        }


@dataclass(frozen=True)
class QualificationRequirement:
    requirement_id: str
    description: str
    required_evidence_kinds: tuple
    requires_independent_review: bool = False

    @classmethod
    def create(cls, requirement_id, description, required_evidence_kinds,
               requires_independent_review=False):
        if not isinstance(required_evidence_kinds, (list, tuple)) or not required_evidence_kinds:
            raise ValueError("required_evidence_kinds must be a non-empty array")
        kinds = tuple(_text(item, "evidence_kind") for item in required_evidence_kinds)
        if len(kinds) != len(set(kinds)):
            raise ValueError("required_evidence_kinds must be unique")
        if not isinstance(requires_independent_review, bool):
            raise TypeError("requires_independent_review must be boolean")
        return cls(_text(requirement_id, "requirement_id"),
                   _text(description, "description"), kinds,
                   requires_independent_review)

    def as_dict(self):
        return {
            "requirement_id": self.requirement_id, "description": self.description,
            "required_evidence_kinds": list(self.required_evidence_kinds),
            "requires_independent_review": self.requires_independent_review,
        }


@dataclass(frozen=True)
class QualificationPlan:
    qualification_id: str
    product_id: str
    product_revision: str
    standard_references: tuple
    requirements: tuple
    source_reference: str
    created_at_utc: str
    created_by: str
    metadata: dict = None

    @classmethod
    def create(cls, qualification_id, product_id, product_revision,
               standard_references, requirements, source_reference,
               created_at_utc, created_by, metadata=None):
        if not isinstance(standard_references, (list, tuple)):
            raise ValueError("standard_references must be an array")
        standards = tuple(_text(item, "standard_reference") for item in standard_references)
        if not standards or len(standards) != len(set(standards)):
            raise ValueError("standard_references must be non-empty and unique")
        if not isinstance(requirements, (list, tuple)) or not requirements:
            raise ValueError("requirements must be a non-empty array")
        reqs = tuple(item if isinstance(item, QualificationRequirement)
                     else QualificationRequirement.create(**item) if isinstance(item, dict)
                     else (_ for _ in ()).throw(TypeError("requirements must be requirement records"))
                     for item in requirements)
        ids = [item.requirement_id for item in reqs]
        if len(ids) != len(set(ids)):
            raise ValueError("requirement IDs must be unique")
        return cls(
            _text(qualification_id, "qualification_id"),
            _text(product_id, "product_id"), _text(product_revision, "product_revision"),
            standards, reqs, _text(source_reference, "source_reference"),
            _utc(created_at_utc, "created_at_utc"), _text(created_by, "created_by"),
            _metadata(metadata),
        )

    def as_dict(self):
        return {
            "qualification_id": self.qualification_id, "product_id": self.product_id,
            "product_revision": self.product_revision,
            "standard_references": list(self.standard_references),
            "requirements": [item.as_dict() for item in self.requirements],
            "source_reference": self.source_reference,
            "created_at_utc": self.created_at_utc, "created_by": self.created_by,
            "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class QualificationEvidence:
    evidence_id: str
    qualification_id: str
    requirement_id: str
    evidence_kind: str
    status: str
    product_id: str
    product_revision: str
    source_reference: str
    observed_at_utc: str
    evidence_classification: str
    independent_review: bool = False
    artifact_sha256: str = None
    metadata: dict = None

    @classmethod
    def create(cls, evidence_id, qualification_id, requirement_id, evidence_kind,
               status, product_id, product_revision, source_reference,
               observed_at_utc, evidence_classification, independent_review=False,
               artifact_sha256=None, metadata=None):
        if status not in _EVIDENCE_STATUSES:
            raise ValueError("unsupported qualification evidence status")
        if not isinstance(independent_review, bool):
            raise TypeError("independent_review must be boolean")
        if artifact_sha256 is not None:
            digest = _text(artifact_sha256, "artifact_sha256").lower()
            if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
                raise ValueError("artifact_sha256 must be a SHA-256 digest")
            artifact_sha256 = digest
        return cls(
            _text(evidence_id, "evidence_id"), _text(qualification_id, "qualification_id"),
            _text(requirement_id, "requirement_id"), _text(evidence_kind, "evidence_kind"),
            status, _text(product_id, "product_id"),
            _text(product_revision, "product_revision"),
            _text(source_reference, "source_reference"),
            _utc(observed_at_utc, "observed_at_utc"),
            _classification(evidence_classification), independent_review,
            artifact_sha256, _metadata(metadata),
        )

    def as_dict(self):
        return {
            "evidence_id": self.evidence_id, "qualification_id": self.qualification_id,
            "requirement_id": self.requirement_id, "evidence_kind": self.evidence_kind,
            "status": self.status, "product_id": self.product_id,
            "product_revision": self.product_revision,
            "source_reference": self.source_reference,
            "observed_at_utc": self.observed_at_utc,
            "evidence_classification": self.evidence_classification,
            "independent_review": self.independent_review,
            "artifact_sha256": self.artifact_sha256, "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class QualificationReport:
    qualification_id: str
    accepted: bool
    passed: bool
    missing_requirements: tuple
    failed_evidence_ids: tuple
    identity_mismatch_ids: tuple
    review_missing_requirement_ids: tuple
    evidence_count: int
    evidence_bundle_digest: str
    warnings: tuple

    def as_dict(self):
        return {
            "qualification_id": self.qualification_id, "accepted": self.accepted,
            "passed": self.passed, "missing_requirements": list(self.missing_requirements),
            "failed_evidence_ids": list(self.failed_evidence_ids),
            "identity_mismatch_ids": list(self.identity_mismatch_ids),
            "review_missing_requirement_ids": list(self.review_missing_requirement_ids),
            "evidence_count": self.evidence_count,
            "evidence_bundle_digest": self.evidence_bundle_digest,
            "warnings": list(self.warnings),
            "scope": "evidence_completeness_gate_not_product_certification_or_production_release",
        }


@dataclass(frozen=True)
class AdapterCapabilities:
    """Declarative, provider-neutral adapter capabilities; no discovery is performed."""

    adapter_id: str
    system_type: str
    adapter_version: str
    supported_operations: tuple
    supported_schema_versions: tuple
    external_io: bool = True

    @classmethod
    def create(cls, adapter_id, system_type, adapter_version,
               supported_operations, supported_schema_versions, external_io=True):
        if system_type not in _ADAPTER_SYSTEMS:
            raise ValueError("unsupported adapter system_type")
        if not isinstance(external_io, bool):
            raise TypeError("external_io must be boolean")
        operations = tuple(_text(x, "operation") for x in supported_operations)
        schemas = tuple(_text(x, "schema_version") for x in supported_schema_versions)
        if not operations or len(operations) != len(set(operations)):
            raise ValueError("supported_operations must be non-empty and unique")
        if not schemas or len(schemas) != len(set(schemas)):
            raise ValueError("supported_schema_versions must be non-empty and unique")
        return cls(_text(adapter_id, "adapter_id"), system_type,
                   _text(adapter_version, "adapter_version"), operations, schemas, external_io)

    def as_dict(self):
        return {
            "adapter_id": self.adapter_id, "system_type": self.system_type,
            "adapter_version": self.adapter_version,
            "supported_operations": list(self.supported_operations),
            "supported_schema_versions": list(self.supported_schema_versions),
            "external_io": self.external_io,
        }


@dataclass(frozen=True)
class AdapterRequest:
    request_id: str
    adapter_id: str
    operation: str
    schema_version: str
    idempotency_key: str
    authorization_reference: str
    payload_digest: str
    created_at_utc: str

    @classmethod
    def create(cls, request_id, adapter_id, operation, schema_version,
               idempotency_key, authorization_reference, payload_digest,
               created_at_utc):
        digest = _text(payload_digest, "payload_digest").lower()
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("payload_digest must be a SHA-256 digest")
        return cls(
            _text(request_id, "request_id"), _text(adapter_id, "adapter_id"),
            _text(operation, "operation"), _text(schema_version, "schema_version"),
            _text(idempotency_key, "idempotency_key"),
            _text(authorization_reference, "authorization_reference"), digest,
            _utc(created_at_utc, "created_at_utc"),
        )

    def as_dict(self):
        return {
            "request_id": self.request_id, "adapter_id": self.adapter_id,
            "operation": self.operation, "schema_version": self.schema_version,
            "idempotency_key": self.idempotency_key,
            "authorization_reference": self.authorization_reference,
            "payload_digest": self.payload_digest, "created_at_utc": self.created_at_utc,
        }


@dataclass(frozen=True)
class AdapterResult:
    request_id: str
    adapter_id: str
    operation: str
    status: str
    external_reference: str
    response_digest: str
    received_at_utc: str
    source_reference: str
    evidence_classification: str
    metadata: dict = None

    @classmethod
    def create(cls, request_id, adapter_id, operation, status,
               external_reference, response_digest, received_at_utc,
               source_reference, evidence_classification, metadata=None):
        if status not in _ADAPTER_RESULT_STATUSES:
            raise ValueError("unsupported adapter result status")
        digest = _text(response_digest, "response_digest").lower()
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("response_digest must be a SHA-256 digest")
        return cls(
            _text(request_id, "request_id"), _text(adapter_id, "adapter_id"),
            _text(operation, "operation"), status,
            _text(external_reference, "external_reference"), digest,
            _utc(received_at_utc, "received_at_utc"),
            _text(source_reference, "source_reference"),
            _classification(evidence_classification), _metadata(metadata),
        )

    def as_dict(self):
        return {
            "request_id": self.request_id, "adapter_id": self.adapter_id,
            "operation": self.operation, "status": self.status,
            "external_reference": self.external_reference,
            "response_digest": self.response_digest,
            "received_at_utc": self.received_at_utc,
            "source_reference": self.source_reference,
            "evidence_classification": self.evidence_classification,
            "metadata": self.metadata or {},
        }


@dataclass(frozen=True)
class AdapterValidationReport:
    valid: bool
    issues: tuple

    def as_dict(self):
        return {"valid": self.valid, "issues": list(self.issues),
                "scope": "adapter_contract_validation_only_no_external_io"}


def validate_adapter_exchange(capabilities, request, result):
    """Validate a caller-supplied exchange; this function never contacts a system."""
    if not isinstance(capabilities, AdapterCapabilities):
        raise TypeError("capabilities must be AdapterCapabilities")
    if not isinstance(request, AdapterRequest):
        raise TypeError("request must be AdapterRequest")
    issues = []
    if request.adapter_id != capabilities.adapter_id:
        issues.append("request_adapter_mismatch")
    if request.operation not in capabilities.supported_operations:
        issues.append("unsupported_operation")
    if request.schema_version not in capabilities.supported_schema_versions:
        issues.append("unsupported_schema_version")
    if not request.authorization_reference:
        issues.append("missing_authorization_reference")
    if result is not None:
        if not isinstance(result, AdapterResult):
            raise TypeError("result must be AdapterResult or None")
        if result.request_id != request.request_id:
            issues.append("result_request_mismatch")
        if result.adapter_id != capabilities.adapter_id:
            issues.append("result_adapter_mismatch")
        if result.operation != request.operation:
            issues.append("result_operation_mismatch")
    return AdapterValidationReport(not issues, tuple(issues))


class ReliabilityQualificationLedger:
    """Append-only reliability and qualification evidence with integrity-checked export."""

    def __init__(self):
        self._reliability_plans = {}
        self._exposures = {}
        self._qualification_plans = {}
        self._qualification_evidence = {}

    def add_reliability_plan(self, plan):
        if not isinstance(plan, ReliabilityTestPlan):
            raise TypeError("plan must be a ReliabilityTestPlan")
        key = (plan.plan_id, plan.revision)
        if key in self._reliability_plans:
            raise ValueError("reliability plan revisions are append-only and unique")
        revisions = [rev for pid, rev in self._reliability_plans if pid == plan.plan_id]
        if plan.revision != (max(revisions) + 1 if revisions else 1):
            raise ValueError("reliability plan revisions must be sequential from 1")
        self._reliability_plans[key] = plan
        return plan

    def add_exposure(self, exposure):
        if not isinstance(exposure, ReliabilityExposure):
            raise TypeError("exposure must be a ReliabilityExposure")
        if exposure.exposure_id in self._exposures:
            raise ValueError("reliability exposure IDs are append-only and unique")
        plans = [plan for (pid, _), plan in self._reliability_plans.items()
                 if pid == exposure.plan_id]
        if not plans:
            raise ValueError("exposure references an unknown reliability plan")
        plan = max(plans, key=lambda item: item.revision)
        if exposure.sample_id not in plan.sample_ids:
            raise ValueError("exposure sample is not declared by the reliability plan")
        if exposure.exposure_unit != plan.exposure_unit:
            raise ValueError("exposure unit does not match the reliability plan")
        if any(item.plan_id == exposure.plan_id and item.sample_id == exposure.sample_id
               for item in self._exposures.values()):
            raise ValueError("one final exposure record is allowed per plan sample")
        self._exposures[exposure.exposure_id] = exposure
        return exposure

    def reliability_summary(self, plan_id):
        plan_id = _text(plan_id, "plan_id")
        if not any(pid == plan_id for pid, _ in self._reliability_plans):
            raise KeyError("unknown reliability plan: {}".format(plan_id))
        records = tuple(item for item in self._exposures.values() if item.plan_id == plan_id)
        if not records:
            raise ValueError("no exposure records exist for the reliability plan")
        units = {item.exposure_unit for item in records}
        if len(units) != 1:
            raise ValueError("reliability exposures must use one exact unit")
        total = sum(item.exposure for item in records)
        failures = sum(1 for item in records if item.failed)
        modes = {}
        for item in records:
            if item.failed:
                modes[item.failure_mode] = modes.get(item.failure_mode, 0) + 1
        return ReliabilitySummary(
            plan_id, len(records), total, next(iter(units)), failures,
            sum(1 for item in records if not item.failed),
            failures / total, total / failures if failures else None,
            modes, tuple(sorted({item.evidence_classification for item in records})),
        )

    def add_qualification_plan(self, plan):
        if not isinstance(plan, QualificationPlan):
            raise TypeError("plan must be a QualificationPlan")
        if plan.qualification_id in self._qualification_plans:
            raise ValueError("qualification plans are append-only and unique")
        self._qualification_plans[plan.qualification_id] = plan
        return plan

    def add_qualification_evidence(self, evidence):
        if not isinstance(evidence, QualificationEvidence):
            raise TypeError("evidence must be QualificationEvidence")
        if evidence.evidence_id in self._qualification_evidence:
            raise ValueError("qualification evidence IDs are append-only and unique")
        plan = self._qualification_plans.get(evidence.qualification_id)
        if plan is None:
            raise ValueError("evidence references an unknown qualification plan")
        requirements = {item.requirement_id: item for item in plan.requirements}
        if evidence.requirement_id not in requirements:
            raise ValueError("evidence references an unknown qualification requirement")
        if evidence.evidence_kind not in requirements[evidence.requirement_id].required_evidence_kinds:
            raise ValueError("evidence kind is not required by the referenced requirement")
        self._qualification_evidence[evidence.evidence_id] = evidence
        return evidence

    def evaluate_qualification(self, qualification_id):
        plan = self._qualification_plans.get(_text(qualification_id, "qualification_id"))
        if plan is None:
            raise KeyError("unknown qualification plan")
        records = tuple(item for item in self._qualification_evidence.values()
                        if item.qualification_id == plan.qualification_id)
        missing, failed, mismatch, review_missing = [], [], [], []
        for requirement in plan.requirements:
            matches = [item for item in records if item.requirement_id == requirement.requirement_id]
            for kind in requirement.required_evidence_kinds:
                kind_records = [item for item in matches if item.evidence_kind == kind]
                if not kind_records:
                    missing.append("{}:{}".format(requirement.requirement_id, kind))
                    continue
                valid = [item for item in kind_records
                         if item.product_id == plan.product_id
                         and item.product_revision == plan.product_revision]
                if not valid:
                    mismatch.extend(item.evidence_id for item in kind_records)
                    continue
                passed = [item for item in valid if item.status == "passed"]
                failed.extend(item.evidence_id for item in valid if item.status == "failed")
                if not passed:
                    missing.append("{}:{}:passing_evidence".format(requirement.requirement_id, kind))
            if requirement.requires_independent_review and not any(
                item.status == "passed" and item.independent_review
                and item.product_id == plan.product_id
                and item.product_revision == plan.product_revision
                for item in matches
            ):
                review_missing.append(requirement.requirement_id)
        bundle = {
            "plan": plan.as_dict(),
            "evidence": [item.as_dict() for item in sorted(records, key=lambda x: x.evidence_id)],
        }
        accepted = not (missing or failed or mismatch or review_missing)
        return QualificationReport(
            plan.qualification_id, accepted, accepted, tuple(sorted(set(missing))),
            tuple(sorted(set(failed))), tuple(sorted(set(mismatch))),
            tuple(sorted(set(review_missing))), len(records), _digest(bundle),
            ("Evidence status and provenance are caller-supplied and are not authenticated.",
             "A passing evidence-completeness gate is not product certification or production release."),
        )

    def export_json(self):
        payload = {
            "schema_version": RELIABILITY_QUALIFICATION_SCHEMA_VERSION,
            "reliability_plans": [self._reliability_plans[key].as_dict()
                                  for key in sorted(self._reliability_plans)],
            "exposures": [self._exposures[key].as_dict() for key in sorted(self._exposures)],
            "qualification_plans": [self._qualification_plans[key].as_dict()
                                    for key in sorted(self._qualification_plans)],
            "qualification_evidence": [self._qualification_evidence[key].as_dict()
                                       for key in sorted(self._qualification_evidence)],
        }
        return _canonical({"payload": payload, "sha256": _digest(payload)})

    def validate(self):
        issues = []
        for exposure in self._exposures.values():
            plans = [p for (pid, _), p in self._reliability_plans.items()
                     if pid == exposure.plan_id]
            if not plans or exposure.sample_id not in max(plans, key=lambda x: x.revision).sample_ids:
                issues.append("invalid_exposure_reference:{}".format(exposure.exposure_id))
        for evidence in self._qualification_evidence.values():
            plan = self._qualification_plans.get(evidence.qualification_id)
            if plan is None or evidence.requirement_id not in {
                item.requirement_id for item in plan.requirements
            }:
                issues.append("invalid_qualification_reference:{}".format(evidence.evidence_id))
        return {"valid": not issues, "issues": issues,
                "reliability_plan_count": len(self._reliability_plans),
                "exposure_count": len(self._exposures),
                "qualification_plan_count": len(self._qualification_plans),
                "qualification_evidence_count": len(self._qualification_evidence)}

    @classmethod
    def restore_json(cls, serialized):
        try:
            envelope = json.loads(serialized)
        except (TypeError, ValueError) as exc:
            raise ValueError("serialized ledger must be valid JSON") from exc
        if not isinstance(envelope, dict) or set(envelope) != {"payload", "sha256"}:
            raise ValueError("ledger envelope fields do not match schema")
        payload = envelope["payload"]
        if not isinstance(payload, dict) or payload.get("schema_version") != RELIABILITY_QUALIFICATION_SCHEMA_VERSION:
            raise ValueError("unsupported reliability/qualification schema version")
        if envelope["sha256"] != _digest(payload):
            raise ValueError("ledger SHA-256 integrity check failed")
        ledger = cls()
        for item in payload.get("reliability_plans", []):
            ledger.add_reliability_plan(ReliabilityTestPlan.create(**item))
        for item in payload.get("exposures", []):
            item["evidence_references"] = item.get("evidence_references", [])
            ledger.add_exposure(ReliabilityExposure.create(**item))
        for item in payload.get("qualification_plans", []):
            ledger.add_qualification_plan(QualificationPlan.create(**item))
        for item in payload.get("qualification_evidence", []):
            ledger.add_qualification_evidence(QualificationEvidence.create(**item))
        if not ledger.validate()["valid"]:
            raise ValueError("restored ledger contains invalid references")
        return ledger
