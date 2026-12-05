"""Virtual and hardware-backed quantum experiment interfaces."""
import math
import json
from datetime import datetime
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol, Sequence


@dataclass(frozen=True)
class ExperimentSpec:
    identifier: str
    name: str
    measurement: str
    unit: str
    parameters: dict = field(default_factory=dict)

    def __post_init__(self):
        for name in ("identifier", "name", "measurement", "unit"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        if not isinstance(self.parameters, Mapping):
            raise TypeError("experiment parameters must be a mapping")
        try:
            json.dumps(dict(self.parameters), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise ValueError("experiment parameters must be JSON serializable") from exc


@dataclass(frozen=True)
class ExperimentPlan:
    name: str
    experiments: tuple

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("experiment plan name must not be empty")
        if any(not isinstance(item, ExperimentSpec) for item in self.experiments):
            raise TypeError("experiments must contain ExperimentSpec records")
        if len({item.identifier for item in self.experiments}) != len(self.experiments):
            raise ValueError("experiment identifiers must be unique")

    @classmethod
    def create(cls, name, experiments=()):
        return cls(name, tuple(experiments))


@dataclass(frozen=True)
class MeasurementRecord:
    identifier: str
    experiment_id: str
    value: float
    unit: str
    instrument_id: str
    operator: str
    timestamp_utc: str
    uncertainty: float = 0.0

    def __post_init__(self):
        for name in ("identifier", "experiment_id", "unit", "instrument_id", "operator", "timestamp_utc"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        try:
            datetime.fromisoformat(self.timestamp_utc.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("timestamp_utc must be ISO 8601") from exc
        for name in ("value", "uncertainty"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.uncertainty < 0:
            raise ValueError("uncertainty must be non-negative")


class LabBackend(Protocol):
    """Host adapter contract for an explicitly configured instrument system."""
    def execute(self, experiment: ExperimentSpec) -> MeasurementRecord:
        ...


class ExperimentRunner:
    def __init__(self, backend=None):
        self.backend = backend

    def run(self, plan):
        if not isinstance(plan, ExperimentPlan):
            raise TypeError("plan must be an ExperimentPlan")
        if self.backend is None:
            raise RuntimeError("no laboratory backend is configured; no physical measurement was run")
        records = []
        for experiment in plan.experiments:
            record = self.backend.execute(experiment)
            if not isinstance(record, MeasurementRecord):
                raise TypeError("laboratory backend must return MeasurementRecord instances")
            if record.experiment_id != experiment.identifier:
                raise ValueError("measurement record references the wrong experiment")
            if record.unit != experiment.unit:
                raise ValueError("measurement unit does not match experiment plan")
            records.append(record)
        return tuple(records)


class VirtualLab:
    """Runs circuit experiments in software; never claims physical measurement."""
    def __init__(self, chip):
        self.chip = chip

    def run_circuit(self, circuit, shots=1024, seed=None, noise=None, density_matrix=False):
        if density_matrix:
            return self.chip.simulate_density(circuit, shots=shots, seed=seed, noise=noise)
        return self.chip.simulate(circuit, shots=shots, seed=seed, noise=noise)
