"""Validated parameter schemas for supported quantum hardware families.

These schemas describe declared inputs. They do not solve platform Hamiltonians,
electromagnetic fields, optical propagation, or fabrication process physics.
"""
from dataclasses import asdict, dataclass
import math


def _positive(name, value, allow_zero=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("{} must be a finite number".format(name))
    if value < 0 or (not allow_zero and value == 0):
        raise ValueError("{} must be {}".format(name, "non-negative" if allow_zero else "positive"))
    return float(value)


def _fraction(name, value):
    number = _positive(name, value, allow_zero=True)
    if number > 1:
        raise ValueError("{} must not exceed 1".format(name))
    return number


@dataclass(frozen=True)
class SuperconductingParameters:
    ej_ghz: float
    ec_ghz: float
    resonator_frequency_ghz: float = None
    coupling_mhz: float = 0.0
    t1_us: float = None
    t2_us: float = None

    platform = "superconducting"

    def __post_init__(self):
        _positive("ej_ghz", self.ej_ghz)
        _positive("ec_ghz", self.ec_ghz)
        _positive("coupling_mhz", self.coupling_mhz, allow_zero=True)
        for name in ("resonator_frequency_ghz", "t1_us", "t2_us"):
            value = getattr(self, name)
            if value is not None:
                _positive(name, value)

    @property
    def approximate_transmon_frequency_ghz(self):
        return math.sqrt(8.0 * self.ej_ghz * self.ec_ghz) - self.ec_ghz

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class TrappedIonParameters:
    ion_species: str
    trap_frequency_mhz: float
    rabi_rate_khz: float
    heating_rate_quanta_per_s: float = 0.0
    coherence_time_ms: float = None

    platform = "trapped_ion"

    def __post_init__(self):
        if not isinstance(self.ion_species, str) or not self.ion_species.strip():
            raise ValueError("ion_species must be a non-empty string")
        _positive("trap_frequency_mhz", self.trap_frequency_mhz)
        _positive("rabi_rate_khz", self.rabi_rate_khz)
        _positive("heating_rate_quanta_per_s", self.heating_rate_quanta_per_s, allow_zero=True)
        if self.coherence_time_ms is not None:
            _positive("coherence_time_ms", self.coherence_time_ms)

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class NeutralAtomParameters:
    atom_species: str
    wavelength_nm: float
    rabi_frequency_mhz: float
    detuning_mhz: float = 0.0
    blockade_radius_um: float = None
    trap_temperature_uk: float = None

    platform = "neutral_atom"

    def __post_init__(self):
        if not isinstance(self.atom_species, str) or not self.atom_species.strip():
            raise ValueError("atom_species must be a non-empty string")
        _positive("wavelength_nm", self.wavelength_nm)
        _positive("rabi_frequency_mhz", self.rabi_frequency_mhz)
        if isinstance(self.detuning_mhz, bool) or not isinstance(self.detuning_mhz, (int, float)) or not math.isfinite(self.detuning_mhz):
            raise ValueError("detuning_mhz must be finite")
        for name in ("blockade_radius_um", "trap_temperature_uk"):
            value = getattr(self, name)
            if value is not None:
                _positive(name, value)

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class SiliconSpinParameters:
    material: str
    valley_splitting_uev: float
    exchange_coupling_mhz: float
    magnetic_field_t: float
    t2_us: float = None

    platform = "silicon_spin"

    def __post_init__(self):
        if not isinstance(self.material, str) or not self.material.strip():
            raise ValueError("material must be a non-empty string")
        _positive("valley_splitting_uev", self.valley_splitting_uev)
        _positive("exchange_coupling_mhz", self.exchange_coupling_mhz, allow_zero=True)
        _positive("magnetic_field_t", self.magnetic_field_t)
        if self.t2_us is not None:
            _positive("t2_us", self.t2_us)

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class PhotonicParameters:
    wavelength_nm: float
    transmission: float
    indistinguishability: float
    detector_efficiency: float
    propagation_loss_db: float = 0.0

    platform = "photonic"

    def __post_init__(self):
        _positive("wavelength_nm", self.wavelength_nm)
        _fraction("transmission", self.transmission)
        _fraction("indistinguishability", self.indistinguishability)
        _fraction("detector_efficiency", self.detector_efficiency)
        _positive("propagation_loss_db", self.propagation_loss_db, allow_zero=True)

    def as_dict(self):
        return asdict(self)


PLATFORM_PARAMETER_TYPES = {
    "superconducting": SuperconductingParameters,
    "trapped_ion": TrappedIonParameters,
    "neutral_atom": NeutralAtomParameters,
    "silicon_spin": SiliconSpinParameters,
    "photonic": PhotonicParameters,
}


def platform_parameters(platform, **values):
    """Construct a validated parameter object for a supported platform."""
    try:
        model_type = PLATFORM_PARAMETER_TYPES[platform]
    except KeyError as exc:
        raise ValueError("unsupported platform: {}".format(platform)) from exc
    return model_type(**values)
