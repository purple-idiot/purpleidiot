"""Explicit design-to-compile workflow for a validated Quenting reference baseline.

This orchestration binds existing contracts; it does not infer a target, connect
hardware, run a physical device model, or claim hardware execution.
"""
import hashlib
import json
import math
from dataclasses import dataclass

from .compiler_ir import CircuitIR
from .models import DeviceModel
from .reference_design_baseline import ReferenceDesignBaseline, validate_reference_design_baseline
from .simulator import StateVectorSimulator
from .target import TargetProfile
from .transpiler import compile_circuit_for_target
from .circuit import Circuit

REFERENCE_WORKFLOW_SCHEMA_VERSION = "1.0"


def _canonical_digest(value):
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _statevector_digest(statevector):
    return _canonical_digest([[float(value.real), float(value.imag)]
                              for value in statevector])


@dataclass(frozen=True)
class ReferenceWorkflowStage:
    name: str
    status: str
    evidence_classification: str
    input_digest: str
    output_digest: str
    details: dict

    def as_dict(self):
        return {
            "name": self.name, "status": self.status,
            "evidence_classification": self.evidence_classification,
            "input_digest": self.input_digest, "output_digest": self.output_digest,
            "details": dict(self.details),
        }


@dataclass(frozen=True)
class ReferenceDesignWorkflowResult:
    design_id: str
    design_revision: str
    baseline_digest: str
    target: dict
    target_digest: str
    source_ir: dict
    source_ir_digest: str
    compiled_ir: dict
    compiled_ir_digest: str
    model: dict
    compilation_report: dict
    simulation_report: dict
    statevector_digest: str
    stages: tuple
    evidence_classification: str
    scope: str
    workflow_digest: str

    def as_dict(self):
        return {
            "schema_version": REFERENCE_WORKFLOW_SCHEMA_VERSION,
            "design_id": self.design_id, "design_revision": self.design_revision,
            "baseline_digest": self.baseline_digest,
            "target": self.target, "target_digest": self.target_digest,
            "source_ir": self.source_ir, "source_ir_digest": self.source_ir_digest,
            "compiled_ir": self.compiled_ir, "compiled_ir_digest": self.compiled_ir_digest,
            "model": self.model, "compilation_report": self.compilation_report,
            "simulation_report": self.simulation_report,
            "statevector_digest": self.statevector_digest,
            "stages": [stage.as_dict() for stage in self.stages],
            "evidence_classification": self.evidence_classification,
            "scope": self.scope, "workflow_digest": self.workflow_digest,
        }


def run_reference_design_workflow(baseline, circuit, target, shots=1024, seed=0,
                                  max_qubits=20):
    """Validate, bind, compile and simulate one explicit reference design.

    The target profile is caller-supplied and must exactly match the reference
    design's declared qubit count and connectivity. DeviceModel is a metadata
    binding only; simulation is ideal state-vector software simulation. T1/T2
    values are retained as synthetic model metadata and are not converted into
    noise without an explicit calibrated gate-time/noise model.
    """
    if not isinstance(baseline, ReferenceDesignBaseline):
        raise TypeError("baseline must be a ReferenceDesignBaseline")
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be a Circuit")
    if not isinstance(target, TargetProfile):
        raise TypeError("target must be an explicitly supplied TargetProfile")
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError("seed must be an integer")
    if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < 1:
        raise ValueError("max_qubits must be a positive integer")

    baseline_report = validate_reference_design_baseline(baseline)
    if not baseline_report.passed:
        raise ValueError("reference baseline validation failed: {}".format(
            "; ".join(baseline_report.errors)
        ))
    if circuit.qubits != baseline.qubit_count:
        raise ValueError("circuit width must exactly match the reference design")
    if target.qubit_count != baseline.qubit_count:
        raise ValueError("target qubit_count must exactly match the reference design")
    normalized_connectivity = tuple(sorted(tuple(sorted(edge)) for edge in target.connectivity))
    if normalized_connectivity != baseline.connectivity:
        raise ValueError("target connectivity must exactly match the reference design")
    if target.directed_connectivity:
        raise ValueError("directed target connectivity is not declared by this reference baseline")

    source_ir = CircuitIR.from_circuit(circuit)
    source_digest = source_ir.digest()
    target_document = target.as_dict()
    target_digest = _canonical_digest(target_document)
    stages = [ReferenceWorkflowStage(
        "baseline_validation", "passed", baseline.evidence_classification,
        baseline.digest(), baseline_report.baseline_digest,
        {"errors": [], "warnings": list(baseline_report.warnings)},
    )]

    model = DeviceModel(
        platform=baseline.platform_id,
        qubits=baseline.qubit_count,
        connectivity=baseline.connectivity,
        t1_us=baseline.platform_parameters.get("t1_us"),
        t2_us=baseline.platform_parameters.get("t2_us"),
        metadata={
            "design_id": baseline.design_id,
            "design_revision": baseline.revision,
            "baseline_digest": baseline.digest(),
            "evidence_classification": baseline.evidence_classification,
            "binding_scope": "metadata_only_no_device_physics_solver",
        },
    )
    model_document = {
        "platform": model.platform, "qubits": model.qubits,
        "connectivity": [list(edge) for edge in model.connectivity],
        "t1_us": model.t1_us, "t2_us": model.t2_us,
        "metadata": dict(model.metadata),
    }
    model_digest = _canonical_digest(model_document)
    stages.append(ReferenceWorkflowStage(
        "device_model_binding", "completed", baseline.evidence_classification,
        baseline.digest(), model_digest,
        {"scope": "metadata_binding_only", "physics_solver": "not_run"},
    ))
    stages.append(ReferenceWorkflowStage(
        "target_binding", "completed", "software_configuration",
        baseline.digest(), target_digest,
        {"target_id": target.target_id, "provider": "unselected",
         "native_gates": list(target.native_gates)},
    ))

    compilation = compile_circuit_for_target(circuit, target)
    compiled_ir = CircuitIR.from_circuit(compilation.circuit)
    compiled_digest = compiled_ir.digest()
    compilation_document = compilation.report.as_dict()
    stages.append(ReferenceWorkflowStage(
        "compilation", "completed", "software_compilation",
        source_digest, compiled_digest,
        {"compiler": "quenting.compile_circuit_for_target",
         "report_digest": _canonical_digest(compilation_document)},
    ))

    simulator = StateVectorSimulator(max_qubits=max_qubits)
    simulation = simulator.run(compilation.circuit, shots=shots, seed=seed)
    simulation_document = simulation.report()
    state_digest = _statevector_digest(simulation.statevector)
    simulation_digest = _canonical_digest({
        "report": simulation_document, "statevector_digest": state_digest,
    })
    stages.append(ReferenceWorkflowStage(
        "simulation", "completed", "software_simulation",
        compiled_digest, simulation_digest,
        {"simulator": "ideal_state_vector", "shots": shots, "seed": seed,
         "noise_model": "none", "hardware_execution": False},
    ))
    stages.extend((
        ReferenceWorkflowStage(
            "physical_drc_lvs", "blocked", "not_available",
            baseline.digest(), "", {"reason": "PDK and DRC/LVS engine are unselected"},
        ),
        ReferenceWorkflowStage(
            "lab_characterization", "blocked", "not_available",
            baseline.digest(), "", {"reason": "instrument is unselected"},
        ),
    ))

    document = {
        "schema_version": REFERENCE_WORKFLOW_SCHEMA_VERSION,
        "design_id": baseline.design_id, "design_revision": baseline.revision,
        "baseline_digest": baseline.digest(), "target": target_document,
        "target_digest": target_digest, "source_ir": source_ir.as_dict(),
        "source_ir_digest": source_digest, "compiled_ir": compiled_ir.as_dict(),
        "compiled_ir_digest": compiled_digest, "model": model_document,
        "compilation_report": compilation_document,
        "simulation_report": simulation_document, "statevector_digest": state_digest,
        "stages": [stage.as_dict() for stage in stages],
        "evidence_classification": "synthetic",
        "scope": "software_design_compile_and_ideal_simulation_only",
    }
    workflow_digest = _canonical_digest(document)
    return ReferenceDesignWorkflowResult(
        baseline.design_id, baseline.revision, baseline.digest(),
        target_document, target_digest, source_ir.as_dict(), source_digest,
        compiled_ir.as_dict(), compiled_digest, model_document,
        compilation_document, simulation_document, state_digest,
        tuple(stages), "synthetic",
        "software_design_compile_and_ideal_simulation_only", workflow_digest,
    )
