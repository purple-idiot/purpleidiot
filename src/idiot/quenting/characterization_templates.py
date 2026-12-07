"""Provider-neutral Q9.1 characterization experiment templates.

Templates produce the existing lab.ExperimentPlan/ExperimentSpec contracts.
They describe requested measurements only; execution and device selection stay
with the caller-supplied Q8 laboratory adapters and scheduler.
"""
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass

from .lab import ExperimentPlan, ExperimentSpec

CHARACTERIZATION_TEMPLATE_SCHEMA_VERSION = "1.0"
_CATEGORIES = ("coherence", "gate_fidelity", "readout_fidelity", "drift")
_VALUE_KINDS = ("positive_number", "non_negative_number", "positive_integer", "binary_state")
_RESERVED_CONTEXT_KEYS = {
    "template_id", "template_category", "sweep_parameter", "sweep_unit", "sweep_index",
}


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


def _json_mapping(value, name):
    if not isinstance(value, Mapping):
        raise TypeError("{} must be a mapping".format(name))
    try:
        normalized = json.loads(json.dumps(dict(value), allow_nan=False))
    except (TypeError, ValueError) as exc:
        raise ValueError("{} must contain finite JSON-compatible values".format(name)) from exc
    return normalized


@dataclass(frozen=True)
class CharacterizationTemplate:
    """Declarative description of one parameter-sweep experiment family."""

    template_id: str
    name: str
    category: str
    measurement: str
    unit: str
    sweep_parameter: str
    sweep_unit: str
    required_context: tuple
    value_kind: str
    description: str
    unit_context_key: str = ""

    def __post_init__(self):
        for field_name in (
            "template_id", "name", "measurement", "unit",
            "sweep_parameter", "sweep_unit", "description",
        ):
            _text(getattr(self, field_name), field_name)
        if self.category not in _CATEGORIES:
            raise ValueError("unsupported characterization category")
        if self.value_kind not in _VALUE_KINDS:
            raise ValueError("unsupported sweep value kind")
        if not isinstance(self.required_context, tuple):
            raise TypeError("required_context must be a tuple")
        for key in self.required_context:
            _text(key, "required_context item")
        if len(set(self.required_context)) != len(self.required_context):
            raise ValueError("required_context must not contain duplicates")
        if self.sweep_parameter in self.required_context:
            raise ValueError("sweep parameter cannot also be required context")
        if self.unit_context_key:
            _text(self.unit_context_key, "unit_context_key")
            if self.unit_context_key not in self.required_context:
                raise ValueError("unit_context_key must be a required context field")

    def as_dict(self):
        return {
            "schema_version": CHARACTERIZATION_TEMPLATE_SCHEMA_VERSION,
            "template_id": self.template_id,
            "name": self.name,
            "category": self.category,
            "measurement": self.measurement,
            "unit": self.unit,
            "sweep_parameter": self.sweep_parameter,
            "sweep_unit": self.sweep_unit,
            "required_context": list(self.required_context),
            "value_kind": self.value_kind,
            "description": self.description,
            "unit_context_key": self.unit_context_key,
        }


def standard_characterization_templates():
    """Return technology-neutral baseline templates; no device is selected."""
    return (
        CharacterizationTemplate(
            "coherence.t1", "T1 energy relaxation", "coherence",
            "excited_state_population", "probability", "delay_us", "us",
            ("qubit", "shots"), "positive_number",
            "Measure excited-state population over caller-selected delay points.",
        ),
        CharacterizationTemplate(
            "coherence.t2_ramsey", "T2 Ramsey coherence", "coherence",
            "excited_state_population", "probability", "delay_us", "us",
            ("qubit", "shots", "detuning_hz"), "positive_number",
            "Measure Ramsey response over caller-selected delay points and detuning.",
        ),
        CharacterizationTemplate(
            "gate.fidelity", "Gate sequence fidelity", "gate_fidelity",
            "sequence_success_probability", "probability", "sequence_length", "gates",
            ("qubit", "gate", "shots"), "positive_integer",
            "Measure sequence success over caller-selected gate-sequence lengths.",
        ),
        CharacterizationTemplate(
            "readout.assignment", "Readout assignment fidelity", "readout_fidelity",
            "correct_assignment_probability", "probability", "prepared_state", "basis_state",
            ("qubit", "shots"), "binary_state",
            "Measure correct assignment for each computational-basis preparation.",
        ),
        CharacterizationTemplate(
            "drift.parameter", "Calibration parameter drift", "drift",
            "calibration_value", "context", "elapsed_s", "s",
            ("parameter", "unit", "instrument_id", "operator"), "non_negative_number",
            "Track a caller-selected calibration parameter over elapsed time.",
            unit_context_key="unit",
        ),
    )


class CharacterizationTemplateCatalog:
    """Registry and plan builder for reusable characterization templates."""

    def __init__(self, templates=None):
        selected = standard_characterization_templates() if templates is None else tuple(templates)
        if any(not isinstance(item, CharacterizationTemplate) for item in selected):
            raise TypeError("templates must contain CharacterizationTemplate records")
        identifiers = [item.template_id for item in selected]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("template identifiers must be unique")
        self._templates = {item.template_id: item for item in selected}

    def templates(self):
        """Return templates in stable registration order."""
        return tuple(self._templates.values())

    def get(self, template_id):
        _text(template_id, "template_id")
        try:
            return self._templates[template_id]
        except KeyError:
            raise KeyError("unknown characterization template: {}".format(template_id))

    @staticmethod
    def _validate_sweep(template, values):
        try:
            selected = tuple(values)
        except TypeError as exc:
            raise TypeError("sweep_values must be iterable") from exc
        if not selected:
            raise ValueError("sweep_values must not be empty")
        if len(selected) > 10000:
            raise ValueError("sweep_values cannot contain more than 10000 points")
        for value in selected:
            if template.value_kind == "binary_state":
                if isinstance(value, bool) or value not in (0, 1):
                    raise ValueError("binary_state sweep values must be 0 or 1")
            elif template.value_kind == "positive_integer":
                if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                    raise ValueError("sweep values must be positive integers")
            else:
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value)):
                    raise ValueError("sweep values must be finite real numbers")
                if template.value_kind == "positive_number" and value <= 0:
                    raise ValueError("sweep values must be positive")
                if template.value_kind == "non_negative_number" and value < 0:
                    raise ValueError("sweep values must be non-negative")
        if len(set(selected)) != len(selected):
            raise ValueError("sweep_values must not contain duplicates")
        if template.value_kind == "binary_state":
            if set(selected) != {0, 1}:
                raise ValueError("readout assignment sweep must include both basis states 0 and 1")
        elif any(right <= left for left, right in zip(selected, selected[1:])):
            raise ValueError("numeric sweep_values must be strictly increasing")
        return selected

    def build_plan(self, template_id, experiment_id, sweep_values, context,
                   plan_name=None):
        """Build an existing lab plan without executing or selecting hardware."""
        template = self.get(template_id)
        _text(experiment_id, "experiment_id")
        normalized_context = _json_mapping(context, "context")
        missing = [key for key in template.required_context if key not in normalized_context]
        if missing:
            raise ValueError("missing required context fields: {}".format(", ".join(missing)))
        reserved = sorted(_RESERVED_CONTEXT_KEYS.intersection(normalized_context))
        if reserved:
            raise ValueError("context contains reserved fields: {}".format(", ".join(reserved)))
        unit = template.unit
        if template.unit_context_key:
            unit = _text(normalized_context[template.unit_context_key], template.unit_context_key)
        values = self._validate_sweep(template, sweep_values)
        specs = []
        for index, value in enumerate(values):
            parameters = dict(normalized_context)
            parameters.update({
                "template_id": template.template_id,
                "template_category": template.category,
                "sweep_parameter": template.sweep_parameter,
                "sweep_unit": template.sweep_unit,
                "sweep_index": index,
                template.sweep_parameter: value,
            })
            specs.append(ExperimentSpec(
                identifier="{}-{:04d}".format(experiment_id, index + 1),
                name="{} point {}".format(template.name, index + 1),
                measurement=template.measurement,
                unit=unit,
                parameters=parameters,
            ))
        return ExperimentPlan.create(
            plan_name or "{} ({})".format(template.name, experiment_id),
            specs,
        )
