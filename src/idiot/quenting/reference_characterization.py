"""Q12.4 reference characterization and analysis workflow.

This module binds caller-supplied characterization observations to the exact
Q12.1 baseline, Q12.2 workflow and an explicitly approved Q9.3 calibration
revision. It analyzes supplied records only; it never acquires instrument data
or upgrades evidence classifications.
"""
import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime

from .calibration_lifecycle import CalibrationLifecycle
from .characterization import CalibrationSet
from .characterization import DecaySample
from .characterization_templates import CharacterizationTemplateCatalog
from .reference_design_baseline import ReferenceDesignBaseline, validate_reference_design_baseline
from .reference_workflow import ReferenceDesignWorkflowResult
from .statistical_analysis import StatisticalCharacterizationAnalyzer

REFERENCE_CHARACTERIZATION_SCHEMA_VERSION = "1.0"
_EVIDENCE_CLASSIFICATIONS = frozenset(("synthetic", "measured", "published", "software_simulation"))


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value.strip()


def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    return float(value)


def _timestamp(value, name):
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("{} must be ISO 8601".format(name)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("{} must include a timezone".format(name))
    return parsed


class _FrozenDict(dict):
    """JSON-compatible dictionary that rejects mutation."""
    def __init__(self, value):
        dict.__init__(self, ((key, _freeze(item)) for key, item in value.items()))

    def _immutable(self, *args, **kwargs):
        raise TypeError("characterization dataset snapshots are immutable")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _immutable


def _freeze(value):
    if isinstance(value, dict):
        return _FrozenDict(value)
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _mapping(value, name):
    if not isinstance(value, dict) or not value:
        raise ValueError("{} must be a non-empty dictionary".format(name))
    try:
        normalized = json.loads(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False))
        return _freeze(normalized)
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible data".format(name)) from exc


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class CharacterizationObservation:
    """One caller-supplied sweep/value point and optional standard uncertainty."""
    sweep_value: float
    value: float
    uncertainty: object = None

    def __post_init__(self):
        object.__setattr__(self, "sweep_value", _finite(self.sweep_value, "sweep_value"))
        object.__setattr__(self, "value", _finite(self.value, "value"))
        if self.uncertainty is not None:
            uncertainty = _finite(self.uncertainty, "uncertainty")
            if uncertainty <= 0:
                raise ValueError("uncertainty must be positive when supplied")
            object.__setattr__(self, "uncertainty", uncertainty)

    def as_dict(self):
        return {"sweep_value": self.sweep_value, "value": self.value, "uncertainty": self.uncertainty}


@dataclass(frozen=True)
class ReferenceCharacterizationDataset:
    """Immutable dataset declaration with exact design, calibration and provenance bindings."""
    dataset_id: str
    design_id: str
    design_revision: str
    baseline_digest: str
    workflow_digest: str
    template_id: str
    measurement: str
    sweep_parameter: str
    sweep_unit: str
    measurement_unit: str
    calibration_parameter: str
    calibration_unit: str
    calibration_revision_id: str
    acquired_at_utc: str
    acquisition_conditions: dict
    provenance: dict
    evidence_classification: str
    observations: tuple

    def __post_init__(self):
        for name in ("dataset_id", "design_id", "design_revision", "baseline_digest", "workflow_digest",
                     "template_id", "measurement", "sweep_parameter", "sweep_unit", "measurement_unit",
                     "calibration_parameter", "calibration_unit", "calibration_revision_id"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        for name in ("baseline_digest", "workflow_digest"):
            value = getattr(self, name)
            if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
                raise ValueError("{} must be a lowercase SHA-256 digest".format(name))
        _timestamp(self.acquired_at_utc, "acquired_at_utc")
        if self.evidence_classification not in _EVIDENCE_CLASSIFICATIONS:
            raise ValueError("unsupported evidence_classification")
        object.__setattr__(self, "acquisition_conditions", _mapping(self.acquisition_conditions, "acquisition_conditions"))
        object.__setattr__(self, "provenance", _mapping(self.provenance, "provenance"))
        for key in ("source", "source_reference"):
            _text(self.provenance.get(key), "provenance.{}".format(key))
        conditions = self.acquisition_conditions
        if self.evidence_classification == "measured":
            for key in ("instrument_id", "operator"):
                _text(conditions.get(key), "acquisition_conditions.{}".format(key))
            shots = conditions.get("shots")
            if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
                raise ValueError("measured evidence requires positive integer shots")
        elif self.evidence_classification == "software_simulation":
            _text(conditions.get("simulator"), "acquisition_conditions.simulator")
        elif self.evidence_classification == "synthetic":
            _text(conditions.get("generator"), "acquisition_conditions.generator")
        elif self.evidence_classification == "published":
            _text(self.provenance.get("publication"), "provenance.publication")
        try:
            observations = tuple(self.observations)
        except TypeError as exc:
            raise TypeError("observations must be iterable") from exc
        minimum = 2 if self.template_id == "readout.assignment" else 3
        if len(observations) < minimum:
            raise ValueError("{} observations are required for Q12.4 analysis".format(minimum))
        if len(observations) > 10000:
            raise ValueError("observations cannot exceed 10000 points")
        if any(not isinstance(item, CharacterizationObservation) for item in observations):
            raise TypeError("observations must contain CharacterizationObservation records")
        sweep = [item.sweep_value for item in observations]
        if len(set(sweep)) != len(sweep):
            raise ValueError("observation sweep values must be unique")
        if any(right <= left for left, right in zip(sweep, sweep[1:])):
            raise ValueError("observation sweep values must be strictly increasing")
        flags = [item.uncertainty is not None for item in observations]
        if any(flags) and not all(flags):
            raise ValueError("uncertainty must be supplied for every observation or none")
        object.__setattr__(self, "observations", observations)

    def as_dict(self):
        return {
            "schema_version": REFERENCE_CHARACTERIZATION_SCHEMA_VERSION,
            "dataset_id": self.dataset_id, "design_id": self.design_id,
            "design_revision": self.design_revision, "baseline_digest": self.baseline_digest,
            "workflow_digest": self.workflow_digest, "template_id": self.template_id,
            "measurement": self.measurement, "sweep_parameter": self.sweep_parameter,
            "sweep_unit": self.sweep_unit, "measurement_unit": self.measurement_unit,
            "calibration_parameter": self.calibration_parameter,
            "calibration_unit": self.calibration_unit,
            "calibration_revision_id": self.calibration_revision_id,
            "acquired_at_utc": self.acquired_at_utc,
            "acquisition_conditions": self.acquisition_conditions, "provenance": self.provenance,
            "evidence_classification": self.evidence_classification,
            "observations": [item.as_dict() for item in self.observations],
        }

    def digest(self):
        return _digest(self.as_dict())


@dataclass(frozen=True)
class ReferenceCharacterizationStage:
    name: str
    status: str
    evidence_classification: str
    input_digest: str
    output_digest: str
    details: dict

    def as_dict(self):
        return {"name": self.name, "status": self.status,
                "evidence_classification": self.evidence_classification,
                "input_digest": self.input_digest, "output_digest": self.output_digest,
                "details": dict(self.details)}


@dataclass(frozen=True)
class ReferenceCharacterizationWorkflowResult:
    design_id: str
    design_revision: str
    baseline_digest: str
    reference_workflow_digest: str
    dataset_id: str
    dataset_digest: str
    template_id: str
    calibration_revision_id: str
    calibration_parameter: str
    calibration_unit: str
    calibration_revision_digest: str
    analysis_method: str
    analysis_result: dict
    evidence_classification: str
    stages: tuple
    scope: str
    workflow_digest: str

    def as_dict(self):
        return {
            "schema_version": REFERENCE_CHARACTERIZATION_SCHEMA_VERSION,
            "design_id": self.design_id, "design_revision": self.design_revision,
            "baseline_digest": self.baseline_digest,
            "reference_workflow_digest": self.reference_workflow_digest,
            "dataset_id": self.dataset_id, "dataset_digest": self.dataset_digest,
            "template_id": self.template_id,
            "calibration_revision_id": self.calibration_revision_id,
            "calibration_parameter": self.calibration_parameter,
            "calibration_unit": self.calibration_unit,
            "calibration_revision_digest": self.calibration_revision_digest,
            "analysis_method": self.analysis_method, "analysis_result": self.analysis_result,
            "evidence_classification": self.evidence_classification,
            "stages": [stage.as_dict() for stage in self.stages],
            "scope": self.scope, "workflow_digest": self.workflow_digest,
        }


def run_reference_characterization_workflow(
    baseline, reference_workflow, calibration_lifecycle, dataset,
    analysis_method="weighted_linear", confidence_level=0.95,
):
    """Validate provenance/calibration bindings and analyze supplied observations.

    Exponential decay is the zero-offset log-linear model and is only enabled
    for the T1 template. Other templates may use the explicitly selected
    descriptive weighted-linear model. No acquisition or evidence relabeling occurs.
    """
    if not isinstance(baseline, ReferenceDesignBaseline):
        raise TypeError("baseline must be a ReferenceDesignBaseline")
    if not isinstance(reference_workflow, ReferenceDesignWorkflowResult):
        raise TypeError("reference_workflow must be a ReferenceDesignWorkflowResult")
    if not isinstance(calibration_lifecycle, CalibrationLifecycle):
        raise TypeError("calibration_lifecycle must be a CalibrationLifecycle")
    if not isinstance(dataset, ReferenceCharacterizationDataset):
        raise TypeError("dataset must be a ReferenceCharacterizationDataset")
    if analysis_method not in ("weighted_linear", "exponential_decay", "readout_assignment"):
        raise ValueError("analysis_method must be weighted_linear, exponential_decay or readout_assignment")

    baseline_report = validate_reference_design_baseline(baseline)
    if not baseline_report.passed:
        raise ValueError("reference baseline validation failed: {}".format("; ".join(baseline_report.errors)))
    if reference_workflow.baseline_digest != baseline.digest():
        raise ValueError("reference workflow does not match the supplied baseline")
    workflow_document = reference_workflow.as_dict()
    workflow_document.pop("workflow_digest", None)
    if reference_workflow.workflow_digest != _digest(workflow_document):
        raise ValueError("reference workflow digest does not match its content")
    if reference_workflow.evidence_classification != "synthetic":
        raise ValueError("Q12 reference workflow evidence classification is not synthetic")
    if (dataset.design_id != baseline.design_id or dataset.design_revision != baseline.revision
            or dataset.baseline_digest != baseline.digest()
            or dataset.workflow_digest != reference_workflow.workflow_digest):
        raise ValueError("characterization dataset does not match the exact reference workflow")

    template = CharacterizationTemplateCatalog().get(dataset.template_id)
    if dataset.measurement != template.measurement:
        raise ValueError("dataset measurement does not match its characterization template")
    if dataset.sweep_parameter != template.sweep_parameter:
        raise ValueError("dataset sweep_parameter does not match its characterization template")
    if dataset.sweep_unit != template.sweep_unit:
        raise ValueError("dataset sweep_unit does not match its characterization template")
    expected_unit = dataset.acquisition_conditions.get("unit") if template.unit_context_key else template.unit
    if dataset.measurement_unit != expected_unit:
        raise ValueError("dataset measurement_unit does not match its characterization template")
    sweep_values = [item.sweep_value for item in dataset.observations]
    if template.value_kind == "positive_integer":
        if any(not value.is_integer() for value in sweep_values):
            raise ValueError("positive_integer template sweep values must be integers")
        sweep_values = [int(value) for value in sweep_values]
    CharacterizationTemplateCatalog._validate_sweep(template, sweep_values)

    calibration = calibration_lifecycle.get_revision(dataset.calibration_revision_id)
    if _timestamp(calibration.created_at_utc, "calibration creation timestamp") > _timestamp(
            dataset.acquired_at_utc, "acquired_at_utc"):

        raise ValueError("calibration revision was created after dataset acquisition")
    decisions = [item for item in calibration_lifecycle.approvals()
                 if item.revision_id == calibration.revision_id]
    if not decisions or decisions[-1].decision != "approved":
        raise ValueError("dataset calibration revision requires a latest approved decision")
    if _timestamp(decisions[-1].timestamp_utc, "calibration approval timestamp") > _timestamp(
            dataset.acquired_at_utc, "acquired_at_utc"):
        raise ValueError("calibration approval occurred after dataset acquisition")
    calibration_document = calibration.as_dict()
    calibration_records = CalibrationSet.from_dict(calibration_document["calibration_set"]).records()
    matching_calibrations = [item for item in calibration_records
                             if item.parameter == dataset.calibration_parameter]
    if not matching_calibrations:
        raise ValueError("calibration revision does not contain the declared calibration_parameter")
    matching_calibration = max(
        matching_calibrations,
        key=lambda item: _timestamp(item.timestamp_utc, "calibration record timestamp"),
    )
    if matching_calibration.unit != dataset.calibration_unit:
        raise ValueError("calibration_unit does not match the selected calibration record")
    if _timestamp(matching_calibration.timestamp_utc, "calibration record timestamp") > _timestamp(
            dataset.acquired_at_utc, "acquired_at_utc"):
        raise ValueError("calibration record was created after dataset acquisition")

    if dataset.template_id == "readout.assignment" and analysis_method != "readout_assignment":
        raise ValueError("readout.assignment requires the readout_assignment analysis method")
    if analysis_method == "readout_assignment" and dataset.template_id != "readout.assignment":
        raise ValueError("readout_assignment is only supported for readout.assignment")

    dataset_digest = dataset.digest()
    calibration_digest = _digest(calibration_document)
    stages = [
        ReferenceCharacterizationStage(
            "reference_and_dataset_validation", "passed", dataset.evidence_classification,
            dataset.baseline_digest, dataset_digest,
            {"template_id": template.template_id, "observation_count": len(dataset.observations),
             "unit_conversion": "not_performed"},
        ),
        ReferenceCharacterizationStage(
            "calibration_revision_binding", "completed", dataset.evidence_classification,
            dataset_digest, calibration_digest,
            {"calibration_revision_id": calibration.revision_id,
             "calibration_parameter": dataset.calibration_parameter,
             "calibration_unit": dataset.calibration_unit,
             "approval_required": True, "calibration_execution": "not_run"},
        ),
    ]

    xs = [item.sweep_value for item in dataset.observations]
    ys = [item.value for item in dataset.observations]
    uncertainties = [item.uncertainty for item in dataset.observations]
    analyzer = StatisticalCharacterizationAnalyzer()
    if analysis_method == "exponential_decay":
        if dataset.template_id != "coherence.t1":
            raise ValueError("exponential_decay is currently supported only for coherence.t1")
        samples = tuple(DecaySample(item.sweep_value, item.value) for item in dataset.observations)
        fit = analyzer.fit_exponential_decay(
            samples, signal_uncertainties=uncertainties if uncertainties[0] is not None else None,
            confidence_level=confidence_level,
        )
        analysis_document = fit.as_dict()
    elif analysis_method == "readout_assignment":
        if any(value < 0.0 or value > 1.0 for value in ys):
            raise ValueError("readout assignment probabilities must be between zero and one")
        by_state = {int(item.sweep_value): item for item in dataset.observations}
        if set(by_state) != {0, 1}:
            raise ValueError("readout assignment requires exactly prepared states 0 and 1")
        state_zero, state_one = by_state[0], by_state[1]
        analysis_document = {
            "model": "two_state_readout_assignment_summary",
            "state_0_correct_assignment_probability": state_zero.value,
            "state_1_correct_assignment_probability": state_one.value,
            "mean_correct_assignment_probability": (state_zero.value + state_one.value) / 2.0,
            "assignment_asymmetry": abs(state_zero.value - state_one.value),
            "state_0_uncertainty": state_zero.uncertainty,
            "state_1_uncertainty": state_one.uncertainty,
            "sample_count": 2,
        }
    else:
        fit = analyzer.fit_weighted_linear(
            xs, ys, sigma_y=uncertainties if uncertainties[0] is not None else None,
            confidence_level=confidence_level,
        )
        analysis_document = fit.as_dict()
    analysis_digest = _digest(analysis_document)
    stages.append(ReferenceCharacterizationStage(
        "statistical_analysis", "completed", dataset.evidence_classification,
        dataset_digest, analysis_digest,
        {"analyzer": "StatisticalCharacterizationAnalyzer", "method": analysis_method,
         "model_assumptions": (
             "single_exponential_zero_offset_log_linear" if analysis_method == "exponential_decay"
             else "two_state_assignment_summary" if analysis_method == "readout_assignment"
             else "weighted_linear_descriptive_fit")},
    ))
    body = {
        "schema_version": REFERENCE_CHARACTERIZATION_SCHEMA_VERSION,
        "design_id": baseline.design_id, "design_revision": baseline.revision,
        "baseline_digest": baseline.digest(),
        "reference_workflow_digest": reference_workflow.workflow_digest,
        "dataset_id": dataset.dataset_id, "dataset_digest": dataset_digest,
        "template_id": dataset.template_id,
        "calibration_revision_id": calibration.revision_id,
        "calibration_parameter": dataset.calibration_parameter,
        "calibration_unit": dataset.calibration_unit,
        "calibration_revision_digest": calibration_digest,
        "analysis_method": analysis_method, "analysis_result": analysis_document,
        "evidence_classification": dataset.evidence_classification,
        "stages": [item.as_dict() for item in stages],
        "scope": "analysis_of_caller_supplied_characterization_data_only",
    }
    result_digest = _digest(body)
    return ReferenceCharacterizationWorkflowResult(
        baseline.design_id, baseline.revision, baseline.digest(),
        reference_workflow.workflow_digest, dataset.dataset_id, dataset_digest,
        dataset.template_id, calibration.revision_id, dataset.calibration_parameter,
        dataset.calibration_unit, calibration_digest, analysis_method, analysis_document,
        dataset.evidence_classification,
        tuple(stages), "analysis_of_caller_supplied_characterization_data_only",
        result_digest,
    )
