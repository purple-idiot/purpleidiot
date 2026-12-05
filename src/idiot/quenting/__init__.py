"""Quenting quantum engineering toolkit.

The initial release provides a dependency-free state-vector simulator and
platform-neutral engineering records. Physical-device and foundry workflows
are explicit models/interfaces, not claims of hardware validation.
"""
from .circuit import Circuit, GateOperation
from .density import DensityMatrixSimulator
from .engineering import Chip, DesignReport, Project, SUPPORTED_PLATFORMS
from .models import (DensityMatrixResult, DensityNoiseModel, DeviceModel, NoiseModel, SimulationResult)
from .simulator import StateVectorSimulator
from .platforms import (NeutralAtomParameters, PhotonicParameters, SiliconSpinParameters, SuperconductingParameters, TrappedIonParameters, platform_parameters)

Quantum = Project

__all__ = [
    "Chip", "Circuit", "DesignReport", "DensityMatrixResult", "DensityMatrixSimulator",
    "DensityNoiseModel", "DeviceModel", "GateOperation",
    "NeutralAtomParameters", "NoiseModel", "PhotonicParameters", "Project", "Quantum", "SUPPORTED_PLATFORMS",
    "SiliconSpinParameters", "SuperconductingParameters", "TrappedIonParameters", "platform_parameters",
    "SimulationResult", "StateVectorSimulator",
]
