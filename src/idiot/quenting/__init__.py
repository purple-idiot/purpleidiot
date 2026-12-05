"""Quenting quantum engineering toolkit.

The initial release provides a dependency-free state-vector simulator and
platform-neutral engineering records. Physical-device and foundry workflows
are explicit models/interfaces, not claims of hardware validation.
"""
from .circuit import Circuit, GateOperation
from .engineering import Chip, DesignReport, Project, SUPPORTED_PLATFORMS
from .models import DeviceModel, NoiseModel, SimulationResult
from .simulator import StateVectorSimulator

Quantum = Project

__all__ = [
    "Chip", "Circuit", "DesignReport", "DeviceModel", "GateOperation",
    "NoiseModel", "Project", "Quantum", "SUPPORTED_PLATFORMS",
    "SimulationResult", "StateVectorSimulator",
]
