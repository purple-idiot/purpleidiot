"""Bridge a charge-basis transmon spectrum to existing rotating-frame pulses.

This adapter does not change the dimensionless Pauli Hamiltonian or pulse APIs.
It turns a declared device transition and caller-selected drive frequency into
the detuning units already consumed by PulseSimulator.
"""
from dataclasses import dataclass
import math

from .pulse import Pulse
from .transmon_contract import validate_transmon_spectrum


_GHZ_TO_RAD_PER_US = 2.0 * math.pi * 1000.0


def _finite(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError("{} must be a finite real number".format(name))
    return float(value)


def _spectrum_payload(spectrum):
    """Validate and return the canonical serialized spectrum mapping."""
    validate_transmon_spectrum(spectrum)
    if isinstance(spectrum, dict):
        return spectrum
    payload = spectrum.as_dict()
    if not isinstance(payload, dict):
        raise TypeError("spectrum as_dict() must return a mapping")
    return payload


@dataclass(frozen=True)
class TransmonDriveCalibration:
    """Unit-explicit calibration for one adjacent transmon transition.

    GHz to rad/us is an exact unit conversion; it does not infer a hardware
    drive calibration, pulse envelope, or physical response.
    """
    target: int
    lower_level: int
    transition_frequency_ghz: float
    drive_frequency_ghz: float
    detuning_rad_per_us: float
    spectrum_provenance: object
    source_schema_version: str

    def __post_init__(self):
        if isinstance(self.target, bool) or not isinstance(self.target, int) or self.target < 0:
            raise ValueError("target must be a non-negative integer")
        if isinstance(self.lower_level, bool) or not isinstance(self.lower_level, int) or self.lower_level < 0:
            raise ValueError("lower_level must be a non-negative integer")
        for name in ("transition_frequency_ghz", "drive_frequency_ghz", "detuning_rad_per_us"):
            object.__setattr__(self, name, _finite(getattr(self, name), name))
        if self.transition_frequency_ghz <= 0 or self.drive_frequency_ghz <= 0:
            raise ValueError("transition and drive frequencies must be positive")
        if not isinstance(self.source_schema_version, str) or not self.source_schema_version:
            raise ValueError("source_schema_version must be a non-empty string")

    def as_dict(self):
        return {
            "target": self.target,
            "lower_level": self.lower_level,
            "transition_frequency_ghz": self.transition_frequency_ghz,
            "drive_frequency_ghz": self.drive_frequency_ghz,
            "frequency_unit": "GHz",
            "detuning_rad_per_us": self.detuning_rad_per_us,
            "conversion": "(drive_frequency_ghz - transition_frequency_ghz) * 2*pi*1000",
            "spectrum_provenance": self.spectrum_provenance,
            "source_schema_version": self.source_schema_version,
        }

    def make_pulse(self, amplitude_rad_per_us, duration_us, phase_rad=0.0):
        """Create an existing Pulse using the converted angular detuning."""
        return Pulse(
            target=self.target,
            amplitude_rad_per_us=amplitude_rad_per_us,
            duration_us=duration_us,
            phase_rad=phase_rad,
            detuning_rad_per_us=self.detuning_rad_per_us,
        )


def calibrate_transmon_drive(
    spectrum, drive_frequency_ghz, target=0, lower_level=0
):
    """Validate a complete spectrum before binding an adjacent transition."""
    payload = _spectrum_payload(spectrum)
    transitions = payload["transition_frequencies_ghz"]
    if isinstance(lower_level, bool) or not isinstance(lower_level, int) or lower_level < 0:
        raise ValueError("lower_level must be a non-negative integer")
    if lower_level >= len(transitions):
        raise ValueError("spectrum does not contain the selected adjacent transition")
    if isinstance(target, bool) or not isinstance(target, int) or target < 0:
        raise ValueError("target must be a non-negative integer")
    transition = _finite(transitions[lower_level], "transition frequency")
    drive = _finite(drive_frequency_ghz, "drive_frequency_ghz")
    if transition <= 0 or drive <= 0:
        raise ValueError("transition and drive frequencies must be positive")
    detuning = (drive - transition) * _GHZ_TO_RAD_PER_US
    parameters = payload.get("parameters")
    provenance = (parameters.get("provenance") if isinstance(parameters, dict)
                  else payload.get("provenance"))
    return TransmonDriveCalibration(
        target, lower_level, transition, drive, detuning,
        provenance, payload["schema_version"],
    )
