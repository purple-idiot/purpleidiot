"""Unified EDA Integration Framework (UEIF) neutral contracts.

The package is opt-in and has no mandatory external dependencies. Domain-specific
models and provider execution are deliberately outside this initial contract layer.
"""
from .requirements import REQUIREMENT_INTAKE_SCHEMA_VERSION, RequirementRef
from .compatibility import (
    UEIF_API_VERSION, ApiVersion, ApiCompatibilityResult,
    negotiate_api_compatibility, DeprecationNotice, DeprecationState,
    evaluate_deprecation,
)
from .artifacts import (
    ARTIFACT_REGISTRY_SCHEMA_VERSION, ARTIFACT_CONVERSION_SCHEMA_VERSION,
    NativeArtifactRecord, ArtifactConversionRecord, ArtifactRegistry,
    MemoryArtifactRegistry, intake_artifact_bytes, export_artifact_bytes,
)
from .traceability import TRACEABILITY_SCHEMA_VERSION, DesignObjectRef, RequirementTraceLink
from .constraints import (
    CONSTRAINTS_SCHEMA_VERSION, ConstraintRecord, AssumptionRecord,
    ConstraintsAssumptionsRegistry,
)
from .revisions import (
    REVISION_GRAPH_SCHEMA_VERSION, RevisionNodeRef, RevisionImpactEdge,
    ImpactPath, RevisionImpactGraph,
)
from .reviews import (
    REVIEW_WORKFLOW_SCHEMA_VERSION, ReviewDecisionRecord,
    ReviewDecisionEvent, ReviewDecisionLedger,
)
from .review_gates import (
    VERIFICATION_REVIEW_GATE_SCHEMA_VERSION, VerificationReviewGate,
    VerificationReviewException, VerificationReviewGateReport,
    evaluate_verification_review_gate,
)
from .verification import (
    VERIFICATION_MAPPING_SCHEMA_VERSION, VerificationCheckRef,
    RequirementVerificationLink, VerificationExecutionRecord,
    VerificationMappingRegistry,
)
from .verification_plans import (
    VERIFICATION_PLAN_SCHEMA_VERSION, VerificationInputRequirement,
    VerificationTestProfile, VerificationPlan,
)
from .workflow_dag import (
    WORKFLOW_DAG_SCHEMA_VERSION, WorkflowStep,
    VerificationWorkflowDAG, WorkflowExecutionState,
)
from .results import (
    NORMALIZED_RESULTS_SCHEMA_VERSION, NormalizedFinding,
    VerificationMeasurement, VerificationResultSet,
)
from .regression import (
    REGRESSION_COMPARISON_SCHEMA_VERSION, VerificationBaseline,
    RegressionComparison, compare_verification_results,
)
from .evidence_bundle import (
    EVIDENCE_BUNDLE_SCHEMA_VERSION, EvidenceToolVersion,
    EvidenceBundleManifest, verify_evidence_artifact, build_evidence_bundle,
)
from .triage import (
    FAILURE_TRIAGE_SCHEMA_VERSION, FailureTriageLink,
    FailureTriageCase, FailureTriageWorkspace,
)
from .readiness import (
    READINESS_REPORT_SCHEMA_VERSION, ReadinessFinding,
    EngineeringReadinessReport, build_engineering_readiness_report,
)
from .invalidation import (
    EVIDENCE_INVALIDATION_SCHEMA_VERSION, EvidenceDependencyRef,
    EvidenceInvalidationCandidate, EvidenceInvalidationReport,
    assess_evidence_invalidation, EvidenceInvalidationDecision,
    EvidenceInvalidationLedger,
)
from .contracts import (
    EDA_CONTRACT_SCHEMA_VERSION,
    UEIF_PROJECT_FORMAT,
    DesignRef,
    PayloadRef,
    ArtifactRef,
    ProjectManifest,
    ToolCapabilities,
    EDARequest,
    EDAResult,
)
from .registry import EDAAdapter, AdapterRegistry
from .adapter_sdk import AdapterBase
from .adapter_wire import (
    ADAPTER_WIRE_PROTOCOL, ADAPTER_WIRE_MAX_MESSAGE_BYTES,
    encode_request, encode_response, encode_error, decode_message,
    AdapterWireHandshake, evaluate_handshake_compatibility,
)
from .release_gate import (
    AdapterReleaseCandidate, ReleaseGateCheck, AdapterReleaseGateReport,
    evaluate_adapter_release_gate,
)
from .adapter_distribution import (
    AdapterDistributionManifest, AdapterDistributionPlan,
    AdapterDistributionService, pip_install_adapter_wheel,
)
from .providers import (
    PROVIDER_MANIFEST_SCHEMA_VERSION, ProviderManifest,
    list_provider_manifests, get_provider_manifest, validate_provider_manifest,
)
from .install import InstallationPlan, create_install_plan, execute_install_plan
from .audit import JsonlInstallAuditStore, redact as redact_install_audit_value
from .lifecycle import ProviderLifecycleService
from .execution_profiles import (
    EXECUTION_PROFILE_SCHEMA_VERSION, LocalExecutable,
    LocalExecutionProfile, ExecutionProfileRecord,
    LocalExecutionProfileRegistry,
)
from .remote_runner import (
    REMOTE_RUNNER_SCHEMA_VERSION, RemoteRunnerDeployment,
    RemoteRunnerTrustPolicy, HostAuthenticatedRemoteRunnerIdentity,
    RemoteRunnerAuthorization, authorize_remote_runner,
)
from .secrets import (
    SECRET_PROVIDER_SCHEMA_VERSION, SecretReference, SecretLease,
    SecretProviderBoundary,
)
from .resource_quotas import (
    RESOURCE_QUOTA_SCHEMA_VERSION, ResourceQuota, ResourceUsage,
    ResourceQuotaDecision, evaluate_resource_quota,
)
from .telemetry import (
    TELEMETRY_SCHEMA_VERSION, TelemetryEvent, MetricDescriptor,
    MetricObservation, AdapterHealthSnapshot, HealthDiagnostic,
    DiagnosticsReport, MemoryTelemetrySink, build_diagnostics_report,
)
from .recovery import (
    RECOVERY_SCHEMA_VERSION, IdempotencyRecord, IdempotencyDecision,
    IdempotencyConflictError, IdempotencyCapacityError, IdempotencyStore, MemoryIdempotencyStore,
    RetryPolicy, RetryDecision, evaluate_retry, ProviderJobObservation,
    RecoveryDecision, reconcile_interrupted_job,
)
from .backup_retention import (
    BACKUP_RETENTION_SCHEMA_VERSION, BackupArtifact, WorkspaceBackupManifest,
    ArtifactRestoreCheck, BackupRestoreReport, verify_workspace_backup,
    EvidenceRetentionPolicy, RetentionDecision, evaluate_evidence_retention,
)
from .jobs import (
    JOB_STATES, TERMINAL_JOB_STATES, EDAJob, transition_job,
    normalize_adapter_error, JobStore, MemoryJobStore, EDAService,
)
from .conformance import (
    AdapterConformanceCheck, AdapterConformanceReport, check_adapter_conformance,
)
from .kicad import KiCadAdapterError, KiCadIPCAdapter
from .klayout import KLayoutAdapterError, KLayoutBatchAdapter
from .ngspice import NgspiceAdapterError, NgspiceBatchAdapter
from .openroad import OpenROADAdapterError, OpenROADFlowAdapter
from .provenance import (
    VERIFICATION_STATUSES, ArtifactVerification, verify_artifact_bytes,
    mark_artifact_unavailable, ProvenanceRecord, build_provenance_record,
    ProvenanceStore, MemoryProvenanceStore,
)

__all__ = [
    "UEIF_API_VERSION",
    "ApiVersion",
    "ApiCompatibilityResult",
    "negotiate_api_compatibility",
    "DeprecationNotice",
    "DeprecationState",
    "evaluate_deprecation",
    "ARTIFACT_REGISTRY_SCHEMA_VERSION",
    "ARTIFACT_CONVERSION_SCHEMA_VERSION",
    "NativeArtifactRecord",
    "ArtifactConversionRecord",
    "ArtifactRegistry",
    "MemoryArtifactRegistry",
    "intake_artifact_bytes",
    "export_artifact_bytes",
    "REQUIREMENT_INTAKE_SCHEMA_VERSION",
    "RequirementRef",
    "REVIEW_WORKFLOW_SCHEMA_VERSION",
    "ReviewDecisionRecord",
    "ReviewDecisionEvent",
    "ReviewDecisionLedger",
    "VERIFICATION_REVIEW_GATE_SCHEMA_VERSION",
    "VerificationReviewGate",
    "VerificationReviewException",
    "VerificationReviewGateReport",
    "evaluate_verification_review_gate",
    "VERIFICATION_MAPPING_SCHEMA_VERSION",
    "VerificationCheckRef",
    "RequirementVerificationLink",
    "VerificationExecutionRecord",
    "VerificationMappingRegistry",
    "VERIFICATION_PLAN_SCHEMA_VERSION",
    "VerificationInputRequirement",
    "VerificationTestProfile",
    "VerificationPlan",
    "WORKFLOW_DAG_SCHEMA_VERSION",
    "WorkflowStep",
    "VerificationWorkflowDAG",
    "WorkflowExecutionState",
    "NORMALIZED_RESULTS_SCHEMA_VERSION",
    "NormalizedFinding",
    "VerificationMeasurement",
    "VerificationResultSet",
    "REGRESSION_COMPARISON_SCHEMA_VERSION",
    "VerificationBaseline",
    "RegressionComparison",
    "compare_verification_results",
    "EVIDENCE_BUNDLE_SCHEMA_VERSION",
    "EvidenceToolVersion",
    "EvidenceBundleManifest",
    "verify_evidence_artifact",
    "build_evidence_bundle",
    "FAILURE_TRIAGE_SCHEMA_VERSION",
    "FailureTriageLink",
    "FailureTriageCase",
    "FailureTriageWorkspace",
    "READINESS_REPORT_SCHEMA_VERSION",
    "ReadinessFinding",
    "EngineeringReadinessReport",
    "build_engineering_readiness_report",
    "EVIDENCE_INVALIDATION_SCHEMA_VERSION",
    "EvidenceDependencyRef",
    "EvidenceInvalidationCandidate",
    "EvidenceInvalidationReport",
    "assess_evidence_invalidation",
    "EvidenceInvalidationDecision",
    "EvidenceInvalidationLedger",
    "REVISION_GRAPH_SCHEMA_VERSION",
    "RevisionNodeRef",
    "RevisionImpactEdge",
    "ImpactPath",
    "RevisionImpactGraph",
    "CONSTRAINTS_SCHEMA_VERSION",
    "ConstraintRecord",
    "AssumptionRecord",
    "ConstraintsAssumptionsRegistry",
    "TRACEABILITY_SCHEMA_VERSION",
    "DesignObjectRef",
    "RequirementTraceLink",
    "EDA_CONTRACT_SCHEMA_VERSION",
    "UEIF_PROJECT_FORMAT",
    "DesignRef",
    "PayloadRef",
    "ArtifactRef",
    "ProjectManifest",
    "ToolCapabilities",
    "EDARequest",
    "EDAResult",
    "EDAAdapter",
    "AdapterRegistry",
    "AdapterBase",
    "ADAPTER_WIRE_PROTOCOL",
    "ADAPTER_WIRE_MAX_MESSAGE_BYTES",
    "encode_request",
    "encode_response",
    "encode_error",
    "decode_message",
    "AdapterWireHandshake",
    "evaluate_handshake_compatibility",
    "AdapterReleaseCandidate",
    "ReleaseGateCheck",
    "AdapterReleaseGateReport",
    "evaluate_adapter_release_gate",
    "AdapterDistributionManifest",
    "AdapterDistributionPlan",
    "AdapterDistributionService",
    "pip_install_adapter_wheel",
    "PROVIDER_MANIFEST_SCHEMA_VERSION",
    "ProviderManifest",
    "list_provider_manifests",
    "get_provider_manifest",
    "validate_provider_manifest",
    "InstallationPlan",
    "create_install_plan",
    "execute_install_plan",
    "JsonlInstallAuditStore",
    "redact_install_audit_value",
    "ProviderLifecycleService",
    "EXECUTION_PROFILE_SCHEMA_VERSION",
    "LocalExecutable",
    "LocalExecutionProfile",
    "ExecutionProfileRecord",
    "LocalExecutionProfileRegistry",
    "REMOTE_RUNNER_SCHEMA_VERSION",
    "RemoteRunnerDeployment",
    "RemoteRunnerTrustPolicy",
    "HostAuthenticatedRemoteRunnerIdentity",
    "RemoteRunnerAuthorization",
    "authorize_remote_runner",
    "SECRET_PROVIDER_SCHEMA_VERSION",
    "SecretReference",
    "SecretLease",
    "SecretProviderBoundary",
    "RESOURCE_QUOTA_SCHEMA_VERSION",
    "ResourceQuota",
    "ResourceUsage",
    "ResourceQuotaDecision",
    "evaluate_resource_quota",
    "TELEMETRY_SCHEMA_VERSION",
    "TelemetryEvent",
    "MetricDescriptor",
    "MetricObservation",
    "AdapterHealthSnapshot",
    "HealthDiagnostic",
    "DiagnosticsReport",
    "MemoryTelemetrySink",
    "build_diagnostics_report",
    "RECOVERY_SCHEMA_VERSION",
    "IdempotencyRecord",
    "IdempotencyDecision",
    "IdempotencyConflictError",
    "IdempotencyCapacityError",
    "IdempotencyStore",
    "MemoryIdempotencyStore",
    "RetryPolicy",
    "RetryDecision",
    "evaluate_retry",
    "ProviderJobObservation",
    "RecoveryDecision",
    "reconcile_interrupted_job",
    "BACKUP_RETENTION_SCHEMA_VERSION",
    "BackupArtifact",
    "WorkspaceBackupManifest",
    "ArtifactRestoreCheck",
    "BackupRestoreReport",
    "verify_workspace_backup",
    "EvidenceRetentionPolicy",
    "RetentionDecision",
    "evaluate_evidence_retention",
    "JOB_STATES",
    "TERMINAL_JOB_STATES",
    "EDAJob",
    "transition_job",
    "normalize_adapter_error",
    "JobStore",
    "MemoryJobStore",
    "EDAService",
    "AdapterConformanceCheck",
    "AdapterConformanceReport",
    "check_adapter_conformance",
    "KiCadAdapterError",
    "KiCadIPCAdapter",
    "KLayoutAdapterError",
    "KLayoutBatchAdapter",
    "NgspiceAdapterError",
    "NgspiceBatchAdapter",
    "OpenROADAdapterError",
    "OpenROADFlowAdapter",
    "VERIFICATION_STATUSES",
    "ArtifactVerification",
    "verify_artifact_bytes",
    "mark_artifact_unavailable",
    "ProvenanceRecord",
    "build_provenance_record",
    "ProvenanceStore",
    "MemoryProvenanceStore",
]
