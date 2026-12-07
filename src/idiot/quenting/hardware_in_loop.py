"""Provider-neutral hardware-in-the-loop contract testing for Quenting.

The suite exercises one explicitly selected, already-connected Q8.1 runner.
Simulator, provider-sandbox and live-hardware evidence are kept distinct.
No discovery, connection, provider selection or fallback is performed here.
"""
import asyncio
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from .instrument import InstrumentAdapterRunner, InstrumentExecutionResult, InstrumentRequest


HARDWARE_IN_LOOP_SCHEMA_VERSION = "1.0"
LIVE_HARDWARE_ACKNOWLEDGEMENT = "I_AUTHORIZE_LIVE_HARDWARE_TESTS"
_EXECUTION_CLASSIFICATION = {
    "simulator": "software_simulation",
    "provider_sandbox": "provider_sandbox",
    "live_hardware": "live_hardware",
}
_SUPPORTED_MODES = tuple(_EXECUTION_CLASSIFICATION)


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a non-empty string".format(name))
    return value


class _HILValidationError(ValueError):
    """A local expectation or evidence-contract failure."""


def _timestamp():
    return datetime.now(timezone.utc).isoformat()


def _finite_optional(value, name):
    if value is None:
        return
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError("{} must be a finite number or None".format(name))


@dataclass(frozen=True)
class HILMeasurementExpectation:
    """Required measurement name/unit and optional inclusive value bounds."""

    name: str
    unit: str
    minimum: float = None
    maximum: float = None

    def __post_init__(self):
        _text(self.name, "measurement expectation name")
        _text(self.unit, "measurement expectation unit")
        _finite_optional(self.minimum, "minimum")
        _finite_optional(self.maximum, "maximum")
        if (self.minimum is not None and self.maximum is not None
                and self.minimum > self.maximum):
            raise ValueError("minimum must not exceed maximum")


@dataclass(frozen=True)
class HardwareInLoopTestCase:
    """One explicit instrument request and its required measurement checks."""

    case_id: str
    request: InstrumentRequest
    expected_measurements: tuple

    def __post_init__(self):
        _text(self.case_id, "case_id")
        if not isinstance(self.request, InstrumentRequest):
            raise TypeError("request must be an InstrumentRequest")
        if not isinstance(self.expected_measurements, tuple):
            raise TypeError("expected_measurements must be a tuple")
        if not self.expected_measurements:
            raise ValueError("each test case must declare expected measurements")
        if any(not isinstance(item, HILMeasurementExpectation)
               for item in self.expected_measurements):
            raise TypeError("expected_measurements must contain HILMeasurementExpectation values")
        names = [item.name for item in self.expected_measurements]
        if len(set(names)) != len(names):
            raise ValueError("expected measurement names must be unique")


@dataclass(frozen=True)
class HardwareInLoopCaseResult:
    """Outcome for one HIL test case; provider exception text is not retained."""

    case_id: str
    status: str
    result: object = None
    error_type: str = ""
    error: str = ""

    def __post_init__(self):
        _text(self.case_id, "case_id")
        if self.status not in ("passed", "failed"):
            raise ValueError("case status must be passed or failed")
        if self.status == "passed" and not isinstance(self.result, InstrumentExecutionResult):
            raise TypeError("a passed case must retain its InstrumentExecutionResult")
        if self.status == "failed" and not self.error:
            raise ValueError("a failed case must include a diagnostic")


@dataclass(frozen=True)
class HardwareInLoopReport:
    """Immutable suite evidence with an explicit execution classification."""

    suite_id: str
    provider_id: str
    device_id: str
    mode: str
    status: str
    started_at_utc: str
    completed_at_utc: str
    cases: tuple

    def __post_init__(self):
        for name in ("suite_id", "provider_id", "device_id",
                     "started_at_utc", "completed_at_utc"):
            _text(getattr(self, name), name)
        if self.mode not in _SUPPORTED_MODES:
            raise ValueError("unsupported hardware-in-loop execution mode")
        if self.status not in ("passed", "failed"):
            raise ValueError("suite status must be passed or failed")
        if not isinstance(self.cases, tuple) or not self.cases:
            raise ValueError("report cases must be a non-empty tuple")
        if any(not isinstance(item, HardwareInLoopCaseResult) for item in self.cases):
            raise TypeError("report cases must contain HardwareInLoopCaseResult values")
        expected = "passed" if all(item.status == "passed" for item in self.cases) else "failed"
        if self.status != expected:
            raise ValueError("suite status does not match case outcomes")

    @property
    def passed_count(self):
        return sum(item.status == "passed" for item in self.cases)

    @property
    def failed_count(self):
        return sum(item.status == "failed" for item in self.cases)

    @property
    def evidence_classification(self):
        return _EXECUTION_CLASSIFICATION[self.mode]


class HardwareInLoopTestSuite:
    """Run measurement-contract cases on one explicit, connected Q8.1 runner.

    Provider sandbox and live modes are disabled unless the caller opts in.
    Live mode additionally requires a literal acknowledgement. These are
    host-side guardrails, not operator authentication or physical interlocks.
    """

    def __init__(self, suite_id, runner, provider_id, device_id, mode, cases):
        self.suite_id = _text(suite_id, "suite_id")
        if not isinstance(runner, InstrumentAdapterRunner):
            raise TypeError("runner must be an InstrumentAdapterRunner")
        self.runner = runner
        self.provider_id = _text(provider_id, "provider_id")
        self.device_id = _text(device_id, "device_id")
        if mode not in _SUPPORTED_MODES:
            raise ValueError("mode must be simulator, provider_sandbox or live_hardware")
        self.mode = mode
        if not isinstance(cases, tuple) or not cases:
            raise ValueError("cases must be a non-empty tuple")
        if any(not isinstance(item, HardwareInLoopTestCase) for item in cases):
            raise TypeError("cases must contain HardwareInLoopTestCase values")
        case_ids = [item.case_id for item in cases]
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("case IDs must be unique")
        request_ids = [item.request.request_id for item in cases]
        if len(set(request_ids)) != len(request_ids):
            raise ValueError("request IDs must be unique within a suite")
        self.cases = cases

    def _validate_selection(self):
        if not self.runner.connected:
            raise RuntimeError("the explicitly selected instrument runner must already be connected")
        capabilities = self.runner.capabilities
        identity = self.runner.identity
        if capabilities is None or identity is None:
            raise RuntimeError("connected runner is missing validated capabilities or identity")
        if capabilities.provider != self.provider_id:
            raise ValueError("selected provider_id does not match connected runner capabilities")
        if capabilities.instrument_id != self.device_id:
            raise ValueError("selected device_id does not match connected runner capabilities")
        if identity.instrument_id != self.device_id:
            raise ValueError("identified instrument does not match selected device_id")

    def _validate_execution_permission(self, allow_sandbox, allow_live_hardware,
                                        live_acknowledgement):
        if not isinstance(allow_sandbox, bool) or not isinstance(allow_live_hardware, bool):
            raise TypeError("execution opt-in flags must be booleans")
        if self.mode == "provider_sandbox" and not allow_sandbox:
            raise PermissionError("provider-sandbox execution requires allow_sandbox=True")
        if self.mode == "live_hardware":
            if not allow_live_hardware:
                raise PermissionError("live hardware execution requires allow_live_hardware=True")
            if live_acknowledgement != LIVE_HARDWARE_ACKNOWLEDGEMENT:
                raise PermissionError("live hardware execution requires the exact live acknowledgement")

    def _validate_result(self, case, result):
        if not isinstance(result, InstrumentExecutionResult):
            raise _HILValidationError("runner must return InstrumentExecutionResult")
        expected_classification = _EXECUTION_CLASSIFICATION[self.mode]
        if result.provenance.get("execution") != expected_classification:
            raise _HILValidationError(
                "result provenance does not declare the requested execution classification"
            )
        measurements = {}
        for measurement in result.measurements:
            if measurement.name in measurements:
                raise _HILValidationError("result contains duplicate measurement names")
            measurements[measurement.name] = measurement
        for expected in case.expected_measurements:
            actual = measurements.get(expected.name)
            if actual is None:
                raise _HILValidationError("required measurement '{}' is missing".format(expected.name))
            if actual.unit != expected.unit:
                raise _HILValidationError("measurement '{}' unit does not match".format(expected.name))
            if expected.minimum is not None and actual.value < expected.minimum:
                raise _HILValidationError("measurement '{}' is below its declared minimum".format(expected.name))
            if expected.maximum is not None and actual.value > expected.maximum:
                raise _HILValidationError("measurement '{}' exceeds its declared maximum".format(expected.name))

    async def run(self, allow_sandbox=False, allow_live_hardware=False,
                  live_acknowledgement=None):
        """Execute cases sequentially; no connect/discovery/retry is attempted."""
        self._validate_execution_permission(
            allow_sandbox, allow_live_hardware, live_acknowledgement
        )
        self._validate_selection()
        started = _timestamp()
        outcomes = []
        for case in self.cases:
            result = None
            try:
                result = await self.runner.execute(case.request)
                self._validate_result(case, result)
                outcomes.append(HardwareInLoopCaseResult(
                    case_id=case.case_id, status="passed", result=result
                ))
            except asyncio.CancelledError:
                raise
            except _HILValidationError as exc:
                outcomes.append(HardwareInLoopCaseResult(
                    case_id=case.case_id, status="failed", result=result,
                    error_type=type(exc).__name__, error=str(exc)
                ))
            except Exception as exc:
                outcomes.append(HardwareInLoopCaseResult(
                    case_id=case.case_id, status="failed", result=result,
                    error_type=type(exc).__name__,
                    error="adapter execution failed; provider diagnostics omitted"
                ))
        final_cases = tuple(outcomes)
        status = "passed" if all(item.status == "passed" for item in final_cases) else "failed"
        return HardwareInLoopReport(
            suite_id=self.suite_id,
            provider_id=self.provider_id,
            device_id=self.device_id,
            mode=self.mode,
            status=status,
            started_at_utc=started,
            completed_at_utc=_timestamp(),
            cases=final_cases,
        )
