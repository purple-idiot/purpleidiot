"""Sequential rotating-frame pulse simulation with sampled envelopes."""
import json
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class PulseEnvelope:
    """Piecewise-constant amplitude multipliers over equal-duration segments."""
    samples: tuple

    def __post_init__(self):
        try:
            samples = tuple(self.samples)
        except TypeError:
            raise TypeError("envelope samples must be an iterable of finite numbers")
        if not samples:
            raise ValueError("envelope must contain at least one sample")
        if len(samples) > 65536:
            raise ValueError("envelope cannot contain more than 65536 samples")
        for value in samples:
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("envelope samples must be finite real numbers")
        object.__setattr__(self, "samples", samples)


@dataclass(frozen=True)
class PulseDistortionModel:
    """Caller-supplied causal FIR filter for sampled amplitude envelopes."""
    fir_coefficients: tuple

    def __post_init__(self):
        try:
            coefficients = tuple(self.fir_coefficients)
        except TypeError:
            raise TypeError("FIR coefficients must be an iterable of finite numbers")
        if not coefficients:
            raise ValueError("FIR coefficients cannot be empty")
        for value in coefficients:
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("FIR coefficients must be finite real numbers")
        object.__setattr__(self, "fir_coefficients", coefficients)

    def apply(self, envelope):
        """Filter an envelope causally with zero initial history.

        The output has the same sample count as the input. The supplied
        coefficients are used as-is; no gain normalization is inferred.
        """
        if not isinstance(envelope, PulseEnvelope):
            raise TypeError("envelope must be a PulseEnvelope")
        output = []
        for index in range(len(envelope.samples)):
            value = 0.0
            for tap, coefficient in enumerate(self.fir_coefficients):
                source_index = index - tap
                if source_index < 0:
                    break
                value += coefficient * envelope.samples[source_index]
            output.append(value)
        return PulseEnvelope(tuple(output))


@dataclass(frozen=True)
class Pulse:
    target: int
    amplitude_rad_per_us: float
    duration_us: float
    phase_rad: float = 0.0
    detuning_rad_per_us: float = 0.0
    envelope: PulseEnvelope = None

    def __post_init__(self):
        if isinstance(self.target, bool) or not isinstance(self.target, int) or self.target < 0:
            raise ValueError("pulse target must be a non-negative qubit index")
        for name in ("amplitude_rad_per_us", "duration_us", "phase_rad", "detuning_rad_per_us"):
            value = getattr(self, name)
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not math.isfinite(value)):
                raise ValueError("{} must be finite".format(name))
        if self.duration_us <= 0:
            raise ValueError("pulse duration must be positive")
        if self.envelope is not None and not isinstance(self.envelope, PulseEnvelope):
            raise TypeError("envelope must be a PulseEnvelope or None")


class PulseSequence:
    def __init__(self, qubits):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("pulse sequence qubits must be a positive integer")
        self.qubits = qubits
        self.pulses = []

    def add(self, pulse):
        if not isinstance(pulse, Pulse):
            raise TypeError("pulse must be a Pulse")
        if pulse.target >= self.qubits:
            raise ValueError("pulse target is outside the sequence")
        self.pulses.append(pulse)
        return self


@dataclass(frozen=True)
class ScheduledPulse:
    pulse: Pulse
    start_time_us: float

    def __post_init__(self):
        if not isinstance(self.pulse, Pulse):
            raise TypeError("scheduled pulse requires a Pulse")
        value = self.start_time_us
        if (isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value < 0):
            raise ValueError("pulse start_time_us must be finite and non-negative")


PULSE_SCHEDULE_SCHEMA_VERSION = 2


class PulseSchedule:
    """Absolute-time schedule for independent, potentially simultaneous drives.

    Overlapping pulses on the same qubit are rejected because this model does
    not yet combine multiple control Hamiltonians on one target.
    """
    def __init__(self, qubits, combine_same_qubit_drives=False):
        if isinstance(qubits, bool) or not isinstance(qubits, int) or qubits < 1:
            raise ValueError("pulse schedule qubits must be a positive integer")
        if not isinstance(combine_same_qubit_drives, bool):
            raise TypeError("combine_same_qubit_drives must be a boolean")
        self.qubits = qubits
        self.combine_same_qubit_drives = combine_same_qubit_drives
        self.events = []

    def to_dict(self):
        """Return a deterministic, JSON-compatible schedule representation."""
        events = []
        for event in self.events:
            pulse = event.pulse
            events.append({
                "start_time_us": event.start_time_us,
                "pulse": {
                    "target": pulse.target,
                    "amplitude_rad_per_us": pulse.amplitude_rad_per_us,
                    "duration_us": pulse.duration_us,
                    "phase_rad": pulse.phase_rad,
                    "detuning_rad_per_us": pulse.detuning_rad_per_us,
                    "envelope": (
                        None if pulse.envelope is None
                        else {"samples": list(pulse.envelope.samples)}
                    ),
                },
            })
        return {
            "schema_version": PULSE_SCHEDULE_SCHEMA_VERSION,
            "qubits": self.qubits,
            "combine_same_qubit_drives": self.combine_same_qubit_drives,
            "events": events,
        }

    def to_json(self):
        return json.dumps(
            self.to_dict(), sort_keys=True, separators=(",", ":"), allow_nan=False
        )

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise TypeError("pulse schedule data must be a mapping")
        version = data.get("schema_version")
        if isinstance(version, bool) or not isinstance(version, int) or version not in (1, 2):
            raise ValueError("unsupported pulse schedule schema_version")
        expected_keys = (
            {"schema_version", "qubits", "events"}
            if version == 1
            else {"schema_version", "qubits", "events", "combine_same_qubit_drives"}
        )
        if set(data) != expected_keys:
            raise ValueError("pulse schedule data has missing or unknown fields")
        if not isinstance(data["events"], list):
            raise TypeError("pulse schedule events must be a list")
        combine = data.get("combine_same_qubit_drives", False)
        schedule = cls(data["qubits"], combine_same_qubit_drives=combine)
        required = {
            "target", "amplitude_rad_per_us", "duration_us",
            "phase_rad", "detuning_rad_per_us", "envelope",
        }
        for item in data["events"]:
            if not isinstance(item, dict) or set(item) != {"start_time_us", "pulse"}:
                raise ValueError("scheduled event has missing or unknown fields")
            fields = item["pulse"]
            if not isinstance(fields, dict) or set(fields) != required:
                raise ValueError("pulse data has missing or unknown fields")
            envelope_data = fields["envelope"]
            if envelope_data is None:
                envelope = None
            else:
                if (not isinstance(envelope_data, dict)
                        or set(envelope_data) != {"samples"}
                        or not isinstance(envelope_data["samples"], list)):
                    raise ValueError("pulse envelope data is invalid")
                envelope = PulseEnvelope(tuple(envelope_data["samples"]))
            pulse = Pulse(
                target=fields["target"],
                amplitude_rad_per_us=fields["amplitude_rad_per_us"],
                duration_us=fields["duration_us"],
                phase_rad=fields["phase_rad"],
                detuning_rad_per_us=fields["detuning_rad_per_us"],
                envelope=envelope,
            )
            schedule.add(pulse, start_time_us=item["start_time_us"])
        return schedule

    @classmethod
    def from_json(cls, value):
        if not isinstance(value, str):
            raise TypeError("pulse schedule JSON must be text")
        return cls.from_dict(json.loads(value))

    def add(self, pulse, start_time_us=0.0):
        event = ScheduledPulse(pulse, start_time_us)
        if pulse.target >= self.qubits:
            raise ValueError("pulse target is outside the schedule")
        end = start_time_us + pulse.duration_us
        for existing in self.events:
            if existing.pulse.target != pulse.target:
                continue
            existing_end = existing.start_time_us + existing.pulse.duration_us
            if (start_time_us < existing_end and existing.start_time_us < end
                    and not self.combine_same_qubit_drives):
                raise ValueError("overlapping pulses on the same qubit require combine_same_qubit_drives=True")
        self.events.append(event)
        return self



@dataclass(frozen=True)
class PulseResult:
    statevector: tuple
    pulse_count: int
    duration_us: float
    norm: float


@dataclass(frozen=True)
class PulseCrosstalkModel:
    """Explicit real-valued source-to-spectator drive-amplitude transfer matrix."""
    coefficients: tuple

    def __post_init__(self):
        try:
            matrix = tuple(tuple(row) for row in self.coefficients)
        except TypeError:
            raise TypeError("crosstalk coefficients must be a square matrix")
        if not matrix or any(len(row) != len(matrix) for row in matrix):
            raise ValueError("crosstalk coefficients must form a non-empty square matrix")
        for i, row in enumerate(matrix):
            for j, value in enumerate(row):
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value)):
                    raise ValueError("crosstalk coefficients must be finite real numbers")
                if i == j and value != 0:
                    raise ValueError("crosstalk matrix diagonal must be zero")
        object.__setattr__(self, "coefficients", matrix)

    @property
    def qubits(self):
        return len(self.coefficients)


class PulseSimulator:
    """Sequential single-qubit rotating-frame evolution.

    Rectangular pulses retain their exact constant-Hamiltonian solution.
    Sampled envelopes are applied as piecewise-constant segments. Simultaneous
    drives, leakage levels, crosstalk, distortion, calibration uncertainty
    and instrument execution are outside this model.
    """
    def __init__(self, max_qubits=20):
        if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
            raise ValueError("max_qubits must be a positive integer")
        self.max_qubits = max_qubits

    @staticmethod
    def _apply(state, qubit, matrix):
        mask = 1 << qubit
        for base in range(len(state)):
            if base & mask:
                continue
            other = base | mask
            a, b = state[base], state[other]
            state[base] = matrix[0][0] * a + matrix[0][1] * b
            state[other] = matrix[1][0] * a + matrix[1][1] * b

    @staticmethod
    def _unitary(pulse, amplitude, duration):
        detuning = pulse.detuning_rad_per_us
        magnitude = math.sqrt(amplitude * amplitude + detuning * detuning)
        if magnitude == 0:
            return ((1 + 0j, 0j), (0j, 1 + 0j))
        nx = amplitude * math.cos(pulse.phase_rad) / magnitude
        ny = amplitude * math.sin(pulse.phase_rad) / magnitude
        nz = detuning / magnitude
        half_angle = magnitude * duration / 2.0
        cosine = math.cos(half_angle)
        sine = -1j * math.sin(half_angle)
        return (
            (cosine + sine * nz, sine * complex(nx, -ny)),
            (sine * complex(nx, ny), cosine - sine * nz),
        )

    def run(self, sequence, initial_state=None):
        if not isinstance(sequence, PulseSequence):
            raise TypeError("sequence must be a PulseSequence")
        if sequence.qubits > self.max_qubits:
            raise ValueError("pulse sequence exceeds simulator max_qubits={}".format(self.max_qubits))
        dimension = 1 << sequence.qubits
        if initial_state is None:
            state = [0j] * dimension
            state[0] = 1 + 0j
        else:
            state = [complex(value) for value in initial_state]
            if len(state) != dimension:
                raise ValueError("initial statevector length does not match pulse sequence")
            norm = sum(abs(value) ** 2 for value in state)
            if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
                raise ValueError("initial statevector must be normalized")
        for pulse in sequence.pulses:
            samples = pulse.envelope.samples if pulse.envelope is not None else (1.0,)
            segment_duration = pulse.duration_us / len(samples)
            for scale in samples:
                matrix = self._unitary(
                    pulse, pulse.amplitude_rad_per_us * scale, segment_duration
                )
                self._apply(state, pulse.target, matrix)
        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ArithmeticError("pulse simulation lost state normalization")
        return PulseResult(tuple(state), len(sequence.pulses),
                           sum(pulse.duration_us for pulse in sequence.pulses), norm)

    def run_schedule(self, schedule, initial_state=None, crosstalk_model=None, idle_detunings_rad_per_us=None):
        """Run an absolute-time schedule; distinct-qubit drives may overlap."""
        if not isinstance(schedule, PulseSchedule):
            raise TypeError("schedule must be a PulseSchedule")
        if schedule.qubits > self.max_qubits:
            raise ValueError("pulse schedule exceeds simulator max_qubits={}".format(self.max_qubits))
        if crosstalk_model is not None:
            if not isinstance(crosstalk_model, PulseCrosstalkModel):
                raise TypeError("crosstalk_model must be a PulseCrosstalkModel or None")
            if crosstalk_model.qubits != schedule.qubits:
                raise ValueError("crosstalk model qubit count must match pulse schedule")
        if idle_detunings_rad_per_us is None:
            idle_detunings = (0.0,) * schedule.qubits
        else:
            try:
                idle_detunings = tuple(idle_detunings_rad_per_us)
            except TypeError:
                raise TypeError("idle detunings must be an iterable of finite numbers")
            if len(idle_detunings) != schedule.qubits:
                raise ValueError("idle detuning count must match schedule qubit count")
            for value in idle_detunings:
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value)):
                    raise ValueError("idle detunings must contain finite real numbers")
        dimension = 1 << schedule.qubits
        if initial_state is None:
            state = [0j] * dimension
            state[0] = 1 + 0j
        else:
            state = [complex(value) for value in initial_state]
            if len(state) != dimension:
                raise ValueError("initial statevector length does not match pulse schedule")
            norm = sum(abs(value) ** 2 for value in state)
            if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
                raise ValueError("initial statevector must be normalized")

        boundaries = set()
        for event in schedule.events:
            pulse = event.pulse
            samples = pulse.envelope.samples if pulse.envelope is not None else (1.0,)
            segment_duration = pulse.duration_us / len(samples)
            for index in range(len(samples) + 1):
                boundaries.add(event.start_time_us + index * segment_duration)
        ordered = sorted(boundaries)
        for left, right in zip(ordered, ordered[1:]):
            if right <= left:
                continue
            midpoint = (left + right) / 2.0
            controls = {}
            directly_active = set()
            for event in schedule.events:
                pulse = event.pulse
                relative = midpoint - event.start_time_us
                if relative < 0 or relative >= pulse.duration_us:
                    continue
                directly_active.add(pulse.target)
                samples = pulse.envelope.samples if pulse.envelope is not None else (1.0,)
                segment_duration = pulse.duration_us / len(samples)
                index = min(int(relative / segment_duration), len(samples) - 1)
                amplitude = pulse.amplitude_rad_per_us * samples[index]
                drive_x = amplitude * math.cos(pulse.phase_rad)
                drive_y = amplitude * math.sin(pulse.phase_rad)
                control = controls.setdefault(pulse.target, [0.0, 0.0, 0.0])
                control[0] += drive_x
                control[1] += drive_y
                control[2] += pulse.detuning_rad_per_us
                if crosstalk_model is not None:
                    for spectator, coefficient in enumerate(
                        crosstalk_model.coefficients[pulse.target]
                    ):
                        if coefficient == 0:
                            continue
                        leaked = controls.setdefault(spectator, [0.0, 0.0, 0.0])
                        leaked[0] += coefficient * drive_x
                        leaked[1] += coefficient * drive_y
            for target, idle_detuning in enumerate(idle_detunings):
                if target not in directly_active and idle_detuning != 0:
                    control = controls.setdefault(target, [0.0, 0.0, 0.0])
                    control[2] += idle_detuning
            for target, (drive_x, drive_y, detuning) in controls.items():
                amplitude = math.hypot(drive_x, drive_y)
                phase = math.atan2(drive_y, drive_x) if amplitude else 0.0
                combined = Pulse(
                    target, amplitude, right - left,
                    phase_rad=phase, detuning_rad_per_us=detuning,
                )
                self._apply(state, target, self._unitary(
                    combined, amplitude, right - left
                ))

        norm = sum(abs(value) ** 2 for value in state)
        if not math.isclose(norm, 1.0, rel_tol=1e-7, abs_tol=1e-7):
            raise ArithmeticError("pulse simulation lost state normalization")
        duration = max(
            (event.start_time_us + event.pulse.duration_us for event in schedule.events),
            default=0.0,
        )
        return PulseResult(tuple(state), len(schedule.events), duration, norm)

@dataclass(frozen=True)
class PulseConstraints:
    """Caller-supplied, platform-neutral pulse schedule limits."""
    max_abs_amplitude_rad_per_us: float = None
    min_duration_us: float = None
    max_duration_us: float = None
    max_schedule_duration_us: float = None
    max_concurrent_drives: int = None
    allowed_targets: tuple = None

    def __post_init__(self):
        for name in (
            "max_abs_amplitude_rad_per_us", "min_duration_us",
            "max_duration_us", "max_schedule_duration_us",
        ):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or value <= 0
            ):
                raise ValueError("{} must be a positive finite number".format(name))
        if (self.min_duration_us is not None and self.max_duration_us is not None
                and self.min_duration_us > self.max_duration_us):
            raise ValueError("min_duration_us cannot exceed max_duration_us")
        if self.max_concurrent_drives is not None and (
            isinstance(self.max_concurrent_drives, bool)
            or not isinstance(self.max_concurrent_drives, int)
            or self.max_concurrent_drives < 1
        ):
            raise ValueError("max_concurrent_drives must be a positive integer")
        if self.allowed_targets is not None:
            try:
                targets = tuple(self.allowed_targets)
            except TypeError:
                raise TypeError("allowed_targets must be an iterable of non-negative integers")
            if not targets or any(
                isinstance(target, bool) or not isinstance(target, int) or target < 0
                for target in targets
            ):
                raise ValueError("allowed_targets must contain non-negative integers")
            if len(set(targets)) != len(targets):
                raise ValueError("allowed_targets cannot contain duplicates")
            object.__setattr__(self, "allowed_targets", targets)


@dataclass(frozen=True)
class PulseConstraintIssue:
    event_index: int
    code: str
    message: str


@dataclass(frozen=True)
class PulseConstraintReport:
    valid: bool
    issues: tuple
    pulse_count: int
    duration_us: float
    peak_concurrent_drives: int


def validate_pulse_schedule(schedule, constraints):
    """Validate a schedule against explicit caller-supplied limits."""
    if not isinstance(schedule, PulseSchedule):
        raise TypeError("schedule must be a PulseSchedule")
    if not isinstance(constraints, PulseConstraints):
        raise TypeError("constraints must be PulseConstraints")
    issues = []
    for index, event in enumerate(schedule.events):
        pulse = event.pulse
        peak_scale = max(
            (abs(value) for value in (
                pulse.envelope.samples if pulse.envelope is not None else (1.0,)
            )),
            default=0.0,
        )
        peak_amplitude = abs(pulse.amplitude_rad_per_us) * peak_scale
        if (constraints.max_abs_amplitude_rad_per_us is not None
                and peak_amplitude > constraints.max_abs_amplitude_rad_per_us):
            issues.append(PulseConstraintIssue(
                index, "max_amplitude_exceeded",
                "pulse peak amplitude exceeds the caller-supplied maximum",
            ))
        if constraints.min_duration_us is not None and pulse.duration_us < constraints.min_duration_us:
            issues.append(PulseConstraintIssue(
                index, "duration_below_minimum",
                "pulse duration is below the caller-supplied minimum",
            ))
        if constraints.max_duration_us is not None and pulse.duration_us > constraints.max_duration_us:
            issues.append(PulseConstraintIssue(
                index, "duration_above_maximum",
                "pulse duration exceeds the caller-supplied maximum",
            ))
        if (constraints.allowed_targets is not None
                and pulse.target not in constraints.allowed_targets):
            issues.append(PulseConstraintIssue(
                index, "target_not_allowed",
                "pulse target is not in the caller-supplied allowed target set",
            ))

    duration = max(
        (event.start_time_us + event.pulse.duration_us for event in schedule.events),
        default=0.0,
    )
    if (constraints.max_schedule_duration_us is not None
            and duration > constraints.max_schedule_duration_us):
        issues.append(PulseConstraintIssue(
            -1, "schedule_duration_exceeded",
            "schedule duration exceeds the caller-supplied maximum",
        ))

    boundaries = sorted({
        value
        for event in schedule.events
        for value in (
            event.start_time_us,
            event.start_time_us + event.pulse.duration_us,
        )
    })
    peak_concurrent = 0
    for left, right in zip(boundaries, boundaries[1:]):
        midpoint = (left + right) / 2.0
        active = sum(
            1 for event in schedule.events
            if event.start_time_us <= midpoint
            < event.start_time_us + event.pulse.duration_us
        )
        peak_concurrent = max(peak_concurrent, active)
    if (constraints.max_concurrent_drives is not None
            and peak_concurrent > constraints.max_concurrent_drives):
        issues.append(PulseConstraintIssue(
            -1, "concurrency_exceeded",
            "simultaneous drive count exceeds the caller-supplied maximum",
        ))
    return PulseConstraintReport(
        not issues, tuple(issues), len(schedule.events), duration, peak_concurrent
    )

@dataclass(frozen=True)
class PulseOptimizationResult:
    sequence: PulseSequence
    original_pulse_count: int
    optimized_pulse_count: int
    merged_pulse_count: int


def optimize_pulse_sequence(sequence):
    """Merge adjacent identical rectangular controls without changing evolution.

    Only adjacent pulses on the same target with exactly equal amplitude,
    phase and detuning and with no sampled envelopes are fused. All other
    pulses are preserved in order.
    """
    if not isinstance(sequence, PulseSequence):
        raise TypeError("sequence must be a PulseSequence")
    optimized = PulseSequence(sequence.qubits)
    for pulse in sequence.pulses:
        if optimized.pulses:
            previous = optimized.pulses[-1]
            mergeable = (
                previous.envelope is None
                and pulse.envelope is None
                and previous.target == pulse.target
                and previous.amplitude_rad_per_us == pulse.amplitude_rad_per_us
                and previous.phase_rad == pulse.phase_rad
                and previous.detuning_rad_per_us == pulse.detuning_rad_per_us
            )
            if mergeable:
                optimized.pulses[-1] = Pulse(
                    target=previous.target,
                    amplitude_rad_per_us=previous.amplitude_rad_per_us,
                    duration_us=previous.duration_us + pulse.duration_us,
                    phase_rad=previous.phase_rad,
                    detuning_rad_per_us=previous.detuning_rad_per_us,
                )
                continue
        optimized.add(pulse)
    original_count = len(sequence.pulses)
    optimized_count = len(optimized.pulses)
    return PulseOptimizationResult(
        optimized, original_count, optimized_count,
        original_count - optimized_count,
    )

@dataclass(frozen=True)
class PulseCalibrationScenario:
    """One explicit deterministic control-parameter variation scenario."""
    name: str
    amplitude_scales: tuple
    detuning_offsets_rad_per_us: tuple

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("scenario name must be a non-empty string")
        for field_name in ("amplitude_scales", "detuning_offsets_rad_per_us"):
            try:
                values = tuple(getattr(self, field_name))
            except TypeError:
                raise TypeError("{} must be an iterable of finite numbers".format(field_name))
            for value in values:
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value)):
                    raise ValueError("{} must contain only finite real numbers".format(field_name))
            object.__setattr__(self, field_name, values)
        if len(self.amplitude_scales) != len(self.detuning_offsets_rad_per_us):
            raise ValueError("scenario amplitude and detuning arrays must have equal lengths")


@dataclass(frozen=True)
class PulseCalibrationScenarioResult:
    name: str
    pulse_result: PulseResult
    fidelity_to_nominal: float


@dataclass(frozen=True)
class PulseCalibrationAnalysis:
    nominal_result: PulseResult
    scenarios: tuple


def analyze_pulse_calibration_scenarios(
    sequence, scenarios, initial_state=None, simulator=None
):
    """Evaluate caller-defined amplitude/detuning scenarios against nominal.

    Scenario values are explicit deterministic perturbations. This function
    assigns no probability distribution, confidence interval or statistical
    meaning to the supplied scenarios.
    """
    if not isinstance(sequence, PulseSequence):
        raise TypeError("sequence must be a PulseSequence")
    try:
        scenarios = tuple(scenarios)
    except TypeError:
        raise TypeError("scenarios must be an iterable of PulseCalibrationScenario")
    if any(not isinstance(item, PulseCalibrationScenario) for item in scenarios):
        raise TypeError("every scenario must be a PulseCalibrationScenario")
    names = [item.name for item in scenarios]
    if len(set(names)) != len(names):
        raise ValueError("scenario names must be unique")
    if simulator is None:
        simulator = PulseSimulator()
    if not isinstance(simulator, PulseSimulator):
        raise TypeError("simulator must be a PulseSimulator")
    nominal = simulator.run(sequence, initial_state=initial_state)
    from .analysis import state_fidelity
    results = []
    for scenario in scenarios:
        if len(scenario.amplitude_scales) != len(sequence.pulses):
            raise ValueError("scenario parameter count must match sequence pulse count")
        varied = PulseSequence(sequence.qubits)
        for pulse, amplitude_scale, detuning_offset in zip(
            sequence.pulses,
            scenario.amplitude_scales,
            scenario.detuning_offsets_rad_per_us,
        ):
            varied.add(Pulse(
                target=pulse.target,
                amplitude_rad_per_us=pulse.amplitude_rad_per_us * amplitude_scale,
                duration_us=pulse.duration_us,
                phase_rad=pulse.phase_rad,
                detuning_rad_per_us=(
                    pulse.detuning_rad_per_us + detuning_offset
                ),
                envelope=pulse.envelope,
            ))
        result = simulator.run(varied, initial_state=initial_state)
        results.append(PulseCalibrationScenarioResult(
            scenario.name, result,
            state_fidelity(nominal.statevector, result.statevector),
        ))
    return PulseCalibrationAnalysis(nominal, tuple(results))

@dataclass(frozen=True)
class PulseTimingScenario:
    """Explicit deterministic per-event timing perturbation for a pulse schedule."""
    name: str
    start_time_offsets_us: tuple
    duration_scales: tuple

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("scenario name must be a non-empty string")
        for field_name in ("start_time_offsets_us", "duration_scales"):
            try:
                values = tuple(getattr(self, field_name))
            except TypeError:
                raise TypeError("{} must be an iterable of finite numbers".format(field_name))
            for value in values:
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value)):
                    raise ValueError("{} must contain only finite real numbers".format(field_name))
            object.__setattr__(self, field_name, values)
        if len(self.start_time_offsets_us) != len(self.duration_scales):
            raise ValueError("scenario timing arrays must have equal lengths")
        if any(value <= 0 for value in self.duration_scales):
            raise ValueError("duration scales must be positive")


@dataclass(frozen=True)
class PulseTimingScenarioResult:
    name: str
    pulse_result: PulseResult
    fidelity_to_nominal: float


@dataclass(frozen=True)
class PulseTimingAnalysis:
    nominal_result: PulseResult
    scenarios: tuple


def analyze_pulse_timing_scenarios(
    schedule, scenarios, initial_state=None, simulator=None
):
    """Compare explicit schedule timing variations against nominal evolution.

    Offsets and duration scales are deterministic caller inputs. They are not
    probability distributions, measured jitter, confidence intervals or
    hardware timing specifications.
    """
    if not isinstance(schedule, PulseSchedule):
        raise TypeError("schedule must be a PulseSchedule")
    try:
        scenarios = tuple(scenarios)
    except TypeError:
        raise TypeError("scenarios must be an iterable of PulseTimingScenario")
    if any(not isinstance(item, PulseTimingScenario) for item in scenarios):
        raise TypeError("every scenario must be a PulseTimingScenario")
    names = [item.name for item in scenarios]
    if len(set(names)) != len(names):
        raise ValueError("scenario names must be unique")
    if simulator is None:
        simulator = PulseSimulator()
    if not isinstance(simulator, PulseSimulator):
        raise TypeError("simulator must be a PulseSimulator")

    nominal = simulator.run_schedule(schedule, initial_state=initial_state)
    from .analysis import state_fidelity
    results = []
    for scenario in scenarios:
        if len(scenario.start_time_offsets_us) != len(schedule.events):
            raise ValueError("scenario parameter count must match schedule event count")
        varied = PulseSchedule(
            schedule.qubits,
            combine_same_qubit_drives=schedule.combine_same_qubit_drives,
        )
        for event, offset, duration_scale in zip(
            schedule.events,
            scenario.start_time_offsets_us,
            scenario.duration_scales,
        ):
            start = event.start_time_us + offset
            if start < 0:
                raise ValueError("scenario produces a negative pulse start time")
            pulse = event.pulse
            varied_pulse = Pulse(
                target=pulse.target,
                amplitude_rad_per_us=pulse.amplitude_rad_per_us,
                duration_us=pulse.duration_us * duration_scale,
                phase_rad=pulse.phase_rad,
                detuning_rad_per_us=pulse.detuning_rad_per_us,
                envelope=pulse.envelope,
            )
            varied.add(varied_pulse, start_time_us=start)
        result = simulator.run_schedule(varied, initial_state=initial_state)
        results.append(PulseTimingScenarioResult(
            scenario.name, result,
            state_fidelity(nominal.statevector, result.statevector),
        ))
    return PulseTimingAnalysis(nominal, tuple(results))

