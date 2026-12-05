"""Fabrication process planning records and non-executing foundry handoff."""
import json
from collections.abc import Mapping
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class ProcessStep:
    identifier: str
    name: str
    operation: str
    materials: tuple = ()
    parameters: dict = field(default_factory=dict)
    duration_minutes: float = None

    def __post_init__(self):
        for name in ("identifier", "name", "operation"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if isinstance(self.materials, (str, bytes)):
            raise TypeError("materials must be a sequence of material names")
        normalized = tuple(self.materials)
        if any(not isinstance(item, str) or not item.strip() for item in normalized):
            raise ValueError("material names must be non-empty strings")
        object.__setattr__(self, "materials", normalized)
        if not isinstance(self.parameters, Mapping):
            raise TypeError("parameters must be a mapping")
        parameters = dict(self.parameters)
        if any(not isinstance(key, str) or not key.strip() for key in parameters):
            raise ValueError("parameter names must be non-empty strings")
        try:
            json.dumps(parameters, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("process parameters must be JSON serializable") from exc
        object.__setattr__(self, "parameters", parameters)
        if self.duration_minutes is not None:
            value = self.duration_minutes
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value) or value <= 0):
                raise ValueError("duration_minutes must be finite and positive")


@dataclass(frozen=True)
class FabricationPlanReport:
    passed: bool
    step_count: int
    errors: tuple
    warnings: tuple

    def as_dict(self):
        return {"passed": self.passed, "step_count": self.step_count,
                "errors": list(self.errors), "warnings": list(self.warnings)}


class FabricationPlan:
    """Versionable process traveler definition; it never controls fab equipment."""
    def __init__(self, chip_name, process_name="custom-process"):
        if not isinstance(chip_name, str) or not chip_name.strip():
            raise ValueError("chip_name must not be empty")
        if not isinstance(process_name, str) or not process_name.strip():
            raise ValueError("process_name must not be empty")
        self.chip_name = chip_name.strip()
        self.process_name = process_name.strip()
        self.steps = []

    def add_step(self, step):
        if not isinstance(step, ProcessStep):
            raise TypeError("step must be a ProcessStep")
        if any(existing.identifier == step.identifier for existing in self.steps):
            raise ValueError("duplicate fabrication step identifier")
        self.steps.append(step)
        return self

    def validate(self):
        errors = []
        if not self.steps:
            errors.append("fabrication plan contains no process steps")
        warnings = (
            "No foundry PDK, process window, mask set, equipment recipe or operator qualification is loaded.",
            "This plan is a human-reviewed process traveler draft; it does not execute fabrication.",
        )
        return FabricationPlanReport(not errors, len(self.steps), tuple(errors), warnings)

    def as_dict(self):
        return {
            "schema_version": 1,
            "chip_name": self.chip_name,
            "process_name": self.process_name,
            "steps": [asdict(step) for step in self.steps],
            "scope": "process_traveler_draft_not_fabrication_execution",
        }

    def export(self, path=None):
        payload = self.as_dict()
        if path is not None:
            Path(path).write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
        return payload
