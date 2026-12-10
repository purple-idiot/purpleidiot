"""FastAPI host for the local Purple Idiot Studio UI."""

from __future__ import annotations

import logging
import socket
import threading
import webbrowser
from pathlib import Path

try:
    from fastapi import FastAPI
    from fastapi.responses import FileResponse, JSONResponse, Response
    from fastapi.staticfiles import StaticFiles
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "Purple Idiot Studio requires the optional dependencies. "
        "Install them with: pip install purple-idiot[studio]"
    ) from exc

from ..eda.audit import JsonlInstallAuditStore
from ..eda.lifecycle import ProviderLifecycleService
from .workspace import StudioWorkspace
from .tacto import TactoStudioWorkspace
from .eda import (
    EDAStudioAdapterNotFoundError, EDAStudioJobNotFoundError,
    EDAStudioEngineeringLoopNotFoundError, EDAStudioProjectNotFoundError,
    EDAStudioWorkspace,
)
from ..quenting.studio_projects import QuentingProjectNotFoundError, QuentingProjectStore
from ..quenting.studio_results import QuentingResultNotFoundError, QuentingResultStore
from ..quenting.studio_intake import QuentingIntakeStore, available_reference_design_profiles
from ..quenting.studio_jobs import QuentingJobNotFoundError, QuentingJobStore
from ..quenting.studio_adapters import QuentingAdapterNotFoundError, QuentingAdapterStore
from ..creative import CharacterNotFoundError, CharacterRuntimeError

logger = logging.getLogger("idiot.studio")
_STATIC_DIR = Path(__file__).with_name("static")


def _error_payload(exc: Exception) -> dict:
    """Keep the concrete exception identity and its original message."""
    return {
        "detail": {
            "error": type(exc).__name__,
            "message": str(exc),
        }
    }


def create_app(
    data_dir=None, *, ai_service=None,
    visual_candidate_retention_seconds=7 * 24 * 60 * 60,
    eda_adapters=(), eda_engineering_policies=(),
    engineering_approval_authorizer=None,
    eda_provider_lifecycle=None,
    eda_provider_authorizer=None,
    eda_provider_is_admin=None,
    eda_provider_audit_store=None,
    eda_provider_audit_actor=None,
) -> FastAPI:
    """Create the local Studio API and UI without starting a server."""
    root = Path(data_dir).expanduser() if data_dir is not None else (
        Path.home() / ".purpleidiot" / "studio" / "default"
    )
    try:
        workspace = StudioWorkspace(
            root, ai_service=ai_service,
            visual_candidate_retention_seconds=visual_candidate_retention_seconds,
        )
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            "Could not open the local Purple Idiot Studio workspace: {}".format(exc)
        ) from exc

    app = FastAPI(title="Purple Idiot Studio", version="0.2.0", docs_url=None, redoc_url=None)
    app.state.studio_workspace = workspace
    provider_lifecycle = eda_provider_lifecycle or ProviderLifecycleService(
        authorize_install=eda_provider_authorizer,
        is_admin=eda_provider_is_admin,
        audit_store=eda_provider_audit_store or JsonlInstallAuditStore(
            str(root / "ueif-install-audit.jsonl")
        ),
        audit_actor=eda_provider_audit_actor,
    )
    app.state.eda_provider_lifecycle = provider_lifecycle
    quenting_projects = QuentingProjectStore(root / "quenting-projects")
    app.state.quenting_projects = quenting_projects
    quenting_results = QuentingResultStore(root / "quenting-results", quenting_projects)
    app.state.quenting_results = quenting_results
    quenting_intake = QuentingIntakeStore(quenting_results)
    app.state.quenting_intake = quenting_intake
    quenting_jobs = QuentingJobStore(root / "quenting-jobs", quenting_projects)
    app.state.quenting_jobs = quenting_jobs
    quenting_adapters = QuentingAdapterStore(root / "quenting-adapters")
    app.state.quenting_adapters = quenting_adapters
    tacto_workspace = TactoStudioWorkspace(root / "tacto")
    eda_workspace = EDAStudioWorkspace(
        root / "eda", tacto_workspace, adapters=eda_adapters,
        engineering_policies=eda_engineering_policies,
        approval_authorizer=engineering_approval_authorizer,
    )
    app.state.eda_workspace = eda_workspace
    app.state.eda_engineering_loop_store = eda_workspace.engineering_loop_store
    app.state.tacto_workspace = tacto_workspace
    if callable(getattr(app, "add_event_handler", None)):
        app.add_event_handler("shutdown", eda_workspace.close)

    # HTTP status is transport metadata. The response always preserves the
    # concrete Python exception type and message for the Studio developer UI.
    @app.exception_handler(CharacterNotFoundError)
    async def character_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(CharacterRuntimeError)
    async def character_runtime_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=409, content=_error_payload(exc))

    async def input_error_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=400, content=_error_payload(exc))

    app.add_exception_handler(TypeError, input_error_handler)
    app.add_exception_handler(ValueError, input_error_handler)

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request, exc):
        logger.exception("Unhandled Studio exception", exc_info=(type(exc), exc, exc.__traceback__))
        return JSONResponse(status_code=500, content=_error_payload(exc))

    @app.exception_handler(EDAStudioAdapterNotFoundError)
    async def eda_adapter_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(EDAStudioJobNotFoundError)
    async def eda_job_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(EDAStudioEngineeringLoopNotFoundError)
    async def eda_engineering_loop_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(PermissionError)
    async def permission_error_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=403, content=_error_payload(exc))

    @app.exception_handler(EDAStudioProjectNotFoundError)
    async def eda_project_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(QuentingProjectNotFoundError)
    async def quenting_project_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(QuentingResultNotFoundError)
    async def quenting_result_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(QuentingAdapterNotFoundError)
    async def quenting_adapter_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(QuentingJobNotFoundError)
    async def quenting_job_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.get("/api/eda/providers")
    async def list_eda_providers():
        return provider_lifecycle.list_providers()

    @app.get("/api/eda/providers/{provider_id}")
    async def inspect_eda_provider(provider_id: str):
        return provider_lifecycle.inspect_provider(provider_id)

    @app.post("/api/eda/providers/{provider_id}/install-plan")
    async def plan_eda_provider_install(provider_id: str, payload: dict):
        if not isinstance(payload, dict) or set(payload) - {"version"}:
            raise ValueError("provider install planning accepts only an optional version")
        return provider_lifecycle.plan_install(provider_id, version=payload.get("version"))

    @app.post("/api/eda/providers/install/{plan_id}")
    async def request_eda_provider_install(plan_id: str):
        if not provider_lifecycle.installation_authorized_by_host:
            return JSONResponse(
                status_code=403,
                content={"status": "blocked", "reason": "trusted_host_authorizer_required"},
            )
        result = provider_lifecycle.request_install(plan_id)
        if result.get("status") == "blocked":
            return JSONResponse(status_code=403, content=result)
        return result

    @app.get("/api/eda/install-audit")
    async def read_eda_install_audit():
        return provider_lifecycle.read_install_audit()

    @app.get("/api/eda/diagnostics")
    async def get_eda_configuration_diagnostics():
        return eda_workspace.diagnostics()

    @app.get("/api/eda/engineering/policies")
    async def list_eda_engineering_policies():
        return eda_workspace.list_engineering_policies()

    @app.get("/api/eda/engineering-loops")
    async def list_eda_engineering_loops(project_id: str = None):
        return eda_workspace.list_engineering_loops(project_id)

    @app.post("/api/eda/projects/{project_id}/engineering-loops")
    async def start_eda_engineering_loop(project_id: str, payload: dict):
        return eda_workspace.start_engineering_loop(project_id, payload)

    @app.get("/api/eda/engineering-loops/{run_id}")
    async def get_eda_engineering_loop(run_id: str):
        return eda_workspace.get_engineering_loop(run_id)

    @app.post("/api/eda/engineering-loops/{run_id}/approve")
    async def approve_eda_engineering_loop(run_id: str, payload: dict):
        return eda_workspace.approve_engineering_loop(run_id, payload)

    @app.post("/api/eda/engineering-loops/{run_id}/reject")
    async def reject_eda_engineering_loop(run_id: str, payload: dict):
        return eda_workspace.reject_engineering_loop(run_id, payload)

    @app.post("/api/eda/engineering-loops/{run_id}/execute")
    async def execute_eda_engineering_loop(run_id: str):
        return eda_workspace.execute_engineering_loop(run_id)

    @app.post("/api/eda/engineering-loops/{run_id}/refresh")
    async def refresh_eda_engineering_loop(run_id: str):
        return eda_workspace.refresh_engineering_loop(run_id)

    @app.post("/api/eda/engineering-loops/{run_id}/assess")
    async def assess_eda_engineering_loop(run_id: str, payload: dict):
        return eda_workspace.assess_engineering_loop(run_id, payload)

    @app.post("/api/eda/engineering-loops/{run_id}/corrections")
    async def propose_eda_engineering_correction(run_id: str, payload: dict):
        return eda_workspace.propose_engineering_loop_correction(run_id, payload)

    @app.get("/api/eda/engineering-loops/{run_id}/review-package")
    async def get_eda_engineering_review_package(run_id: str):
        return eda_workspace.engineering_loop_review_package(run_id)

    @app.get("/api/eda/engineering-loops/{run_id}/events")
    async def get_eda_engineering_loop_events(run_id: str):
        return eda_workspace.engineering_loop_events(run_id)

    @app.get("/api/eda/tools")
    async def list_eda_tools():
        return eda_workspace.list_tools()

    @app.post("/api/eda/projects/{project_id}/validate")
    async def validate_eda_adapter_selection(project_id: str, payload: dict):
        return eda_workspace.validate_selection(project_id, payload)

    @app.get("/api/eda/jobs")
    async def list_eda_jobs():
        return eda_workspace.list_jobs()

    @app.post("/api/eda/projects/{project_id}/jobs")
    async def submit_eda_job(project_id: str, payload: dict):
        return eda_workspace.submit_selection(project_id, payload)

    @app.get("/api/eda/jobs/{job_id}")
    async def get_eda_job(job_id: str):
        return eda_workspace.get_job(job_id)

    @app.post("/api/eda/jobs/{job_id}/refresh")
    async def refresh_eda_job(job_id: str):
        return eda_workspace.refresh_job(job_id)

    @app.post("/api/eda/jobs/{job_id}/cancel")
    async def cancel_eda_job(job_id: str):
        return eda_workspace.cancel_job(job_id)

    @app.get("/api/eda/jobs/{job_id}/evidence")
    async def get_eda_job_evidence(job_id: str):
        return eda_workspace.get_job_evidence(job_id)

    @app.get("/api/eda/products/tacto")
    async def list_eda_tacto_products():
        return eda_workspace.list_tacto_products()

    @app.get("/api/eda/projects")
    async def list_eda_projects():
        return eda_workspace.list_projects()

    @app.post("/api/eda/projects/tacto")
    async def onboard_eda_tacto_product(payload: dict):
        if set(payload) - {"product_id", "metadata"}:
            raise ValueError("TACTO onboarding accepts only product_id and metadata")
        if "product_id" not in payload:
            raise ValueError("product_id is required")
        return eda_workspace.onboard_tacto_product(
            payload["product_id"], payload.get("metadata")
        )

    @app.post("/api/eda/projects/quenting")
    async def onboard_eda_quenting_netlist(payload: dict):
        return eda_workspace.onboard_quenting_netlist(payload)

    @app.get("/api/eda/projects/{project_id}")
    async def get_eda_project(project_id: str):
        return eda_workspace.get_project(project_id)

    @app.get("/health")
    async def health():
        return {"status": "ok", "application": "purple-idiot-studio"}

    @app.get("/api/quenting/projects")
    async def list_quenting_projects():
        return quenting_projects.list_projects()

    @app.post("/api/quenting/projects")
    async def create_quenting_project(payload: dict):
        return quenting_projects.create_project(payload)

    @app.get("/api/quenting/projects/{project_id}")
    async def get_quenting_project(project_id: str):
        return quenting_projects.get_project(project_id)

    @app.patch("/api/quenting/projects/{project_id}")
    async def update_quenting_project(project_id: str, payload: dict):
        return quenting_projects.update_project(project_id, payload)

    @app.get("/api/quenting/projects/{project_id}/revisions")
    async def quenting_project_revisions(project_id: str):
        return quenting_projects.get_revisions(project_id)

    @app.post("/api/quenting/projects/{project_id}/activate")
    async def activate_quenting_project(project_id: str):
        return quenting_projects.activate_project(project_id)

    @app.post("/api/quenting/projects/{project_id}/archive")
    async def archive_quenting_project(project_id: str):
        return quenting_projects.archive_project(project_id)

    @app.post("/api/quenting/projects/{project_id}/restore")
    async def restore_quenting_project(project_id: str):
        return quenting_projects.restore_project(project_id)

    @app.post("/api/quenting/projects/{project_id}/results")
    async def create_quenting_result(project_id: str, payload: dict):
        return quenting_results.create_artifact(project_id, payload)

    @app.get("/api/quenting/projects/{project_id}/results")
    async def list_quenting_results(project_id: str):
        return quenting_results.list_artifacts(project_id)

    @app.get("/api/quenting/results/{artifact_id}")
    async def get_quenting_result(artifact_id: str):
        return quenting_results.get_artifact(artifact_id)

    @app.get("/api/quenting/projects/{project_id}/results/export")
    async def export_quenting_results(project_id: str):
        bundle = quenting_results.export_project(project_id)
        filename = "quenting-results-{}.json".format(project_id)
        return JSONResponse(
            content=bundle,
            headers={"Content-Disposition": 'attachment; filename="{}"'.format(filename)},
        )

    @app.post("/api/quenting/projects/{project_id}/jobs")
    async def create_quenting_job(project_id: str, payload: dict):
        return quenting_jobs.create_job(project_id, payload)

    @app.get("/api/quenting/projects/{project_id}/jobs")
    async def list_quenting_jobs(project_id: str):
        return quenting_jobs.list_jobs(project_id)

    @app.get("/api/quenting/jobs/{job_id}")
    async def get_quenting_job(job_id: str):
        return quenting_jobs.get_job(job_id)

    @app.post("/api/quenting/jobs/{job_id}/claim")
    async def claim_quenting_job(job_id: str, payload: dict):
        if set(payload) != {"worker_id"}:
            raise ValueError("claim requires worker_id")
        return quenting_jobs.claim_job(job_id, payload["worker_id"])

    @app.patch("/api/quenting/jobs/{job_id}/progress")
    async def update_quenting_job_progress(job_id: str, payload: dict):
        return quenting_jobs.update_progress(job_id, payload)

    @app.post("/api/quenting/jobs/{job_id}/cancel")
    async def cancel_quenting_job(job_id: str):
        return quenting_jobs.request_cancel(job_id)

    @app.post("/api/quenting/jobs/{job_id}/cancel/acknowledge")
    async def acknowledge_quenting_job_cancel(job_id: str, payload: dict):
        if set(payload) != {"worker_id"}:
            raise ValueError("cancellation acknowledgement requires worker_id")
        return quenting_jobs.acknowledge_cancel(job_id, payload["worker_id"])

    @app.post("/api/quenting/jobs/{job_id}/finish")
    async def finish_quenting_job(job_id: str, payload: dict):
        return quenting_jobs.finish_job(job_id, payload)

    @app.post("/api/quenting/jobs/{job_id}/recovery")
    async def resolve_quenting_job_recovery(job_id: str, payload: dict):
        return quenting_jobs.resolve_interrupted(job_id, payload)

    @app.get("/api/quenting/adapters")
    async def list_quenting_adapters():
        return quenting_adapters.list_adapters()

    @app.post("/api/quenting/adapters")
    async def register_quenting_adapter(payload: dict):
        return quenting_adapters.register_adapter(payload)

    @app.get("/api/quenting/adapters/{adapter_id}")
    async def get_quenting_adapter(adapter_id: str):
        return quenting_adapters.get_adapter(adapter_id)

    @app.patch("/api/quenting/adapters/{adapter_id}")
    async def update_quenting_adapter(adapter_id: str, payload: dict):
        return quenting_adapters.update_adapter(adapter_id, payload)

    @app.post("/api/quenting/adapters/{adapter_id}/select")
    async def select_quenting_adapter(adapter_id: str):
        return quenting_adapters.select_adapter(adapter_id)

    @app.delete("/api/quenting/adapters/selection")
    async def clear_quenting_adapter_selection():
        return quenting_adapters.clear_selection()

    @app.get("/api/quenting/release-gate")
    async def quenting_release_gate():
        return quenting_adapters.release_gate()

    @app.get("/quenting/design-intake", include_in_schema=False)
    async def quenting_design_intake_index():
        return FileResponse(_STATIC_DIR / "quenting-design-intake.html")

    @app.get("/quenting/adapters", include_in_schema=False)
    async def quenting_adapters_index():
        return FileResponse(_STATIC_DIR / "quenting-adapters.html")

    @app.get("/quenting/results", include_in_schema=False)
    async def quenting_results_index():
        return FileResponse(_STATIC_DIR / "quenting-results.html")

    @app.get("/quenting/jobs", include_in_schema=False)
    async def quenting_jobs_index():
        return FileResponse(_STATIC_DIR / "quenting-jobs.html")

    @app.get("/quenting/studio", include_in_schema=False)
    async def quenting_studio_index():
        return FileResponse(_STATIC_DIR / "quenting-studio.html")

    @app.get("/quenting", include_in_schema=False)
    async def quenting_index():
        return FileResponse(_STATIC_DIR / "quenting.html")

    @app.get("/api/quenting/reference-design-profiles")
    async def quenting_reference_design_profiles():
        return {"profiles": list(available_reference_design_profiles())}

    @app.get("/api/quenting/projects/{project_id}/engineering-cases")
    async def list_quenting_engineering_cases(project_id: str):
        return quenting_intake.list_cases(project_id)

    @app.post("/api/quenting/projects/{project_id}/engineering-cases")
    async def create_quenting_engineering_case(project_id: str, payload: dict):
        return quenting_intake.create_case(project_id, payload.get("objective", ""))

    @app.post("/api/quenting/projects/{project_id}/engineering-cases/{artifact_id}/answers")
    async def answer_quenting_engineering_case(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.answer_case(
            project_id, artifact_id, payload.get("question_id"),
            payload.get("answer"), actor=payload.get("actor", "user"),
        )

    @app.post("/api/quenting/projects/{project_id}/engineering-cases/{artifact_id}/proposals")
    async def create_quenting_design_proposal(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.create_proposal(
            project_id, artifact_id, payload.get("profile_id"),
        )

    @app.get("/api/quenting/projects/{project_id}/physics-optimizations")
    async def list_quenting_physics_optimizations(project_id: str):
        return quenting_intake.list_physics_optimizations(project_id)

    @app.post("/api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-optimization")
    async def optimize_quenting_ideal_transmon_parameters(project_id: str, artifact_id: str):
        return quenting_intake.optimize_ideal_transmon_parameters(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/physics-analyses")
    async def list_quenting_physics_analyses(project_id: str):
        return quenting_intake.list_physics_analyses(project_id)

    @app.post("/api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/ideal-transmon-analysis")
    async def run_quenting_ideal_transmon_analysis(project_id: str, artifact_id: str):
        return quenting_intake.run_ideal_transmon_analysis(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/pdk-manifests")
    async def list_quenting_pdk_manifests(project_id: str):
        return quenting_intake.list_pdk_manifests(project_id)

    @app.post("/api/quenting/projects/{project_id}/pdk-manifests")
    async def import_quenting_pdk_manifest(project_id: str, payload: dict):
        return quenting_intake.import_project_pdk_manifest(
            project_id, payload.get("manifest", payload),
        )

    @app.post("/api/quenting/projects/{project_id}/pdk-manifests/synthetic-reference")
    async def create_quenting_synthetic_pdk_manifest(project_id: str):
        return quenting_intake.create_synthetic_reference_pdk_manifest(project_id)

    @app.get("/api/quenting/projects/{project_id}/gdsii-exports")
    async def list_quenting_gdsii_exports(project_id: str):
        return quenting_intake.list_gdsii_exports(project_id)

    @app.post("/api/quenting/projects/{project_id}/physical-layouts/{artifact_id}/gdsii-exports")
    async def generate_quenting_gdsii_export(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.generate_gdsii_export(
            project_id, artifact_id, payload.get("pdk_manifest_artifact_id"),
            payload.get("layer_bindings"), payload.get("cell_name", "QUENTING_CHIP"),
        )

    @app.get("/api/quenting/projects/{project_id}/pre-foundry-packages")
    async def list_quenting_pre_foundry_packages(project_id: str):
        return quenting_intake.list_pre_foundry_packages(project_id)

    @app.get("/api/quenting/projects/{project_id}/pre-foundry-packages/{artifact_id}")
    async def get_quenting_pre_foundry_package(project_id: str, artifact_id: str):
        return quenting_intake.get_pre_foundry_package(project_id, artifact_id)

    @app.post("/api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/pre-foundry-package")
    async def build_quenting_pre_foundry_package(project_id: str, artifact_id: str):
        return quenting_intake.build_pre_foundry_package(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/drc-runs")
    async def list_quenting_drc_runs(project_id: str):
        return quenting_intake.list_drc_runs(project_id)

    @app.get("/api/quenting/projects/{project_id}/drc-runs/{artifact_id}")
    async def get_quenting_drc_run(project_id: str, artifact_id: str):
        return quenting_intake.get_drc_run(project_id, artifact_id)

    @app.post("/api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/drc")
    async def run_quenting_drc(project_id: str, artifact_id: str):
        return quenting_intake.run_project_klayout_drc(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/klayout-readbacks")
    async def list_quenting_klayout_readbacks(project_id: str):
        return quenting_intake.list_klayout_readbacks(project_id)

    @app.post("/api/quenting/projects/{project_id}/gdsii-exports/{artifact_id}/klayout-readback")
    async def inspect_quenting_gdsii_with_klayout(project_id: str, artifact_id: str):
        return quenting_intake.inspect_gdsii_export_with_klayout(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/physical-layouts")
    async def list_quenting_physical_layouts(project_id: str):
        return quenting_intake.list_physical_layouts(project_id)

    @app.post("/api/quenting/projects/{project_id}/chip-specifications/{artifact_id}/physical-layout")
    async def generate_quenting_physical_layout(project_id: str, artifact_id: str):
        return quenting_intake.generate_physical_layout(project_id, artifact_id)

    @app.get("/api/quenting/projects/{project_id}/chip-specifications")
    async def list_quenting_chip_specifications(project_id: str):
        return quenting_intake.list_chip_specifications(project_id)

    @app.post("/api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/chip-specification")
    async def generate_quenting_chip_specification(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.generate_chip_specification(
            project_id, artifact_id, payload.get("parameter_source"),
        )

    @app.get("/api/quenting/projects/{project_id}/engineering-proposals")
    async def list_quenting_design_proposals(project_id: str):
        return quenting_intake.list_proposals(project_id)

    @app.patch("/api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/name")
    async def name_quenting_design_proposal(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.set_design_name(
            project_id, artifact_id, payload.get("name"),
        )

    @app.post("/api/quenting/projects/{project_id}/engineering-proposals/{artifact_id}/decisions")
    async def decide_quenting_design_requirement(project_id: str, artifact_id: str, payload: dict):
        return quenting_intake.decide_requirement(
            project_id, artifact_id, payload.get("requirement_id"),
            payload.get("decision"), actor=payload.get("actor", "user"),
            rationale=payload.get("rationale", ""),
        )

    @app.get("/api/quenting/platforms")
    async def quenting_platforms():
        from ..quenting import SUPPORTED_PLATFORMS
        return {"platforms": list(SUPPORTED_PLATFORMS)}

    @app.get("/api/quenting/studio/workspaces")
    async def quenting_studio_workspaces():
        return {
            "workspaces": [
                {
                    "id": "design_intake",
                    "name": "Design intake & requirements",
                    "status": "interactive",
                    "execution": "local_project_records",
                    "module": "idiot.quenting.case",
                    "summary": "Capture the engineering objective, answer discovery prompts, name a design and explicitly accept or reject proposed reference requirements.",
                    "href": "/quenting/design-intake",
                },
                {
                    "id": "circuit",
                    "name": "Circuit & simulation",
                    "status": "interactive",
                    "execution": "local_simulation",
                    "module": "idiot.quenting.circuit",
                    "summary": "Build circuits and run explicit local state-vector or density-matrix simulations.",
                    "href": "/quenting",
                },
                {
                    "id": "algorithm",
                    "name": "Algorithms",
                    "status": "python_api",
                    "execution": "library",
                    "module": "idiot.quenting.algorithms",
                    "summary": "Algorithm primitives and workflows are available through the Python API; a dedicated Studio editor is not exposed yet.",
                },
                {
                    "id": "physics",
                    "name": "Physics & device models",
                    "status": "python_api",
                    "execution": "library",
                    "module": "idiot.quenting.physics",
                    "summary": "Device and physics models remain explicit, provider-neutral Python APIs.",
                },
                {
                    "id": "pulse",
                    "name": "Pulse engineering",
                    "status": "python_api",
                    "execution": "library",
                    "module": "idiot.quenting.pulse",
                    "summary": "Pulse schedules, constraints and control models are available through the Python API.",
                },
                {
                    "id": "layout",
                    "name": "Chip layout",
                    "status": "interactive",
                    "execution": "geometry_planning",
                    "module": "idiot.quenting.layout",
                    "summary": "Plan qubit/coupler geometry and run generic layout checks; this is not foundry DRC.",
                    "href": "/quenting#layout-workspace",
                },
                {
                    "id": "lab",
                    "name": "Laboratory",
                    "status": "python_api",
                    "execution": "adapter_contract",
                    "module": "idiot.quenting.lab",
                    "summary": "Lab plans and instrument contracts require explicit host-supplied adapters.",
                },
                {
                    "id": "characterization",
                    "name": "Characterization",
                    "status": "python_api",
                    "execution": "analysis",
                    "module": "idiot.quenting.characterization",
                    "summary": "Characterization templates and statistical analysis are available through the Python API.",
                },
                {
                    "id": "manufacturing",
                    "name": "Manufacturing & quality",
                    "status": "python_api",
                    "execution": "records",
                    "module": "idiot.quenting.manufacturing_genealogy",
                    "summary": "Manufacturing genealogy, process, defect, yield and qualification records are available through Python APIs.",
                },
                {
                    "id": "results",
                    "name": "Results & evidence",
                    "status": "interactive",
                    "execution": "project_artifact_store",
                    "module": "idiot.quenting.studio_results",
                    "summary": "Archive project-scoped result snapshots, diagnostics, benchmark comparisons, provenance and digest-checked exports.",
                    "href": "/quenting/results",
                },
            ]
        }

    @app.post("/api/quenting/layout")
    async def quenting_layout(payload: dict):
        from ..quenting import Chip, SUPPORTED_PLATFORMS
        platform = payload.get("platform")
        if not isinstance(platform, str) or platform not in SUPPORTED_PLATFORMS:
            raise ValueError("platform must be explicitly selected from the supported platforms")
        placements = payload.get("qubits", payload.get("placements", []))
        couplers = payload.get("couplers", [])
        if not isinstance(placements, list) or not isinstance(couplers, list):
            raise ValueError("qubits and couplers must be lists")
        qubit_count = payload.get("qubit_count", len(placements))
        chip = Chip("Studio Layout", platform=platform, qubits=qubit_count)
        layout = chip.layout(payload.get("width_um"), payload.get("height_um"),
                             payload.get("min_spacing_um", 5.0))
        for item in placements:
            if not isinstance(item, dict):
                raise ValueError("each qubit placement must be an object")
            layout.place_qubit(
                item.get("id"), item.get("x_um"), item.get("y_um"),
                item.get("diameter_um", 20.0), item.get("kind", "qubit"),
            )
        for item in couplers:
            if not isinstance(item, dict):
                raise ValueError("each coupler must be an object")
            layout.connect(
                item.get("id"), item.get("source"), item.get("target"),
                item.get("width_um", 2.0),
            )
        return {
            "layout_report": layout.check().as_dict(),
            "design_report": chip.verify().as_dict(),
            "manifest": chip.export_design(),
            "svg": layout.export_svg(),
        }

    @app.post("/api/quenting/simulate")
    async def quenting_simulate(payload: dict):
        from ..quenting import Chip, DensityNoiseModel, NoiseModel, SUPPORTED_PLATFORMS
        platform = payload.get("platform")
        if not isinstance(platform, str) or platform not in SUPPORTED_PLATFORMS:
            raise ValueError("platform must be explicitly selected from the supported platforms")
        qubits = payload.get("qubits", 2)
        shots = payload.get("shots", 1024)
        backend = payload.get("backend", "statevector")
        if not isinstance(payload.get("gates", []), list):
            raise ValueError("gates must be a list")
        chip = Chip("Studio Quantum Circuit", platform=platform, qubits=qubits)
        circuit = chip.circuit()
        allowed_single = {"x", "y", "z", "h", "s", "t"}
        allowed_rotation = {"rx", "ry", "rz"}
        allowed_controlled = {"cx", "cnot", "cz", "swap"}
        for index, gate in enumerate(payload.get("gates", [])):
            if not isinstance(gate, dict):
                raise ValueError("gate {} must be an object".format(index))
            name = gate.get("gate")
            targets = gate.get("targets", [])
            if not isinstance(targets, list):
                raise ValueError("gate targets must be a list")
            if name in allowed_single:
                if len(targets) != 1:
                    raise ValueError("{} requires one qubit".format(name))
                getattr(circuit, name)(targets[0])
            elif name in allowed_rotation:
                if len(targets) != 2:
                    raise ValueError("{} requires a qubit and angle".format(name))
                getattr(circuit, name)(targets[0], targets[1])
            elif name in allowed_controlled:
                if len(targets) != 2:
                    raise ValueError("{} requires control and target qubits".format(name))
                getattr(circuit, "cnot" if name == "cnot" else name)(targets[0], targets[1])
            else:
                raise ValueError("unsupported gate: {}".format(name))
        if backend == "statevector":
            noise_payload = payload.get("noise", {})
            if not isinstance(noise_payload, dict):
                raise ValueError("noise must be an object")
            noise = NoiseModel(**noise_payload)
            result = chip.simulate(circuit, shots=shots, noise=noise, seed=payload.get("seed"))
            summary = "\n".join(
                "{}: amplitude={:.6f}{:+.6f}j, probability={:.6f}".format(
                    format(index, "0{}b".format(qubits)), amplitude.real,
                    amplitude.imag, abs(amplitude) ** 2
                )
                for index, amplitude in enumerate(result.statevector)
                if abs(amplitude) > 1e-10
            )
        elif backend == "density_matrix":
            noise_payload = payload.get("density_noise", {})
            if not isinstance(noise_payload, dict):
                raise ValueError("density_noise must be an object")
            noise = DensityNoiseModel(**noise_payload)
            result = chip.simulate_density(circuit, shots=shots, noise=noise, seed=payload.get("seed"))
            summary = "Density matrix purity: {:.6f}\nNon-zero basis populations:\n{}".format(
                result.purity,
                "\n".join(
                    "{}: {:.6f}".format(format(index, "0{}b".format(qubits)), result.density_matrix[index][index].real)
                    for index in range(len(result.density_matrix))
                    if abs(result.density_matrix[index][index]) > 1e-10
                ),
            )
        else:
            raise ValueError("backend must be 'statevector' or 'density_matrix'")
        return {
            "platform": platform, "qubits": qubits, "shots": shots,
            "backend": backend, "depth": circuit.depth, "diagram": circuit.draw(),
            "counts": result.counts, "probabilities": result.probabilities,
            "state_summary": summary,
        }

    @app.get("/api/project")
    async def get_project():
        return workspace.project_payload()

    @app.post("/api/characters")
    async def create_character(payload: dict):
        return workspace.create_character(payload)

    @app.post("/api/characters/{character_id}/open")
    async def open_character(character_id: str):
        return workspace.open_character(character_id)

    @app.post("/api/characters/{character_id}/proposals")
    async def create_proposal(character_id: str, payload: dict):
        return workspace.propose(character_id, payload)

    @app.post("/api/characters/{character_id}/visual-proposals")
    def create_visual_proposal(character_id: str, payload: dict):
        return workspace.create_visual_proposal(character_id, payload)

    @app.get("/api/characters/{character_id}/visual-proposals")
    async def list_visual_proposals(character_id: str):
        return workspace.list_visual_proposals(character_id)

    @app.get("/api/visual-candidates/{candidate_id}/preview")
    async def preview_visual_candidate(candidate_id: str):
        content, mime_type = workspace.visual_preview(candidate_id)
        return Response(
            content=content, media_type=mime_type,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    @app.post("/api/visual-proposals/{proposal_id}/candidates/{candidate_id}/approve")
    def approve_visual_candidate(proposal_id: str, candidate_id: str):
        return workspace.approve_visual_candidate(proposal_id, candidate_id)

    @app.post("/api/visual-proposals/{proposal_id}/candidates/{candidate_id}/reject")
    def reject_visual_candidate(proposal_id: str, candidate_id: str):
        return workspace.reject_visual_candidate(proposal_id, candidate_id)

    @app.post("/api/visual-proposals/{proposal_id}/reject")
    def reject_visual_proposal(proposal_id: str):
        return workspace.reject_visual_candidate(proposal_id)

    @app.post("/api/visual-proposals/cleanup")
    def cleanup_visual_proposals():
        return {"expired_candidate_ids": workspace.cleanup_visual_proposals()}

    @app.get("/api/proposals/{proposal_id}/preview")
    async def preview_proposal(proposal_id: str):
        return workspace.preview(proposal_id)

    @app.post("/api/proposals/{proposal_id}/accept")
    async def accept_proposal(proposal_id: str):
        return workspace.accept(proposal_id)

    @app.post("/api/proposals/{proposal_id}/reject")
    async def reject_proposal(proposal_id: str):
        return workspace.reject(proposal_id)

    @app.post("/api/characters/{character_id}/restore")
    async def restore_version(character_id: str, payload: dict):
        return workspace.restore(character_id, payload.get("version"))

    @app.get("/api/tacto/products")
    async def tacto_products():
        return tacto_workspace.products()

    @app.post("/api/tacto/products")
    async def tacto_create_product(payload: dict):
        return tacto_workspace.create_product(payload)

    @app.get("/api/tacto/products/{product_id}")
    async def tacto_get_product(product_id: str):
        return tacto_workspace.get_product(product_id)

    @app.post("/api/tacto/products/{product_id}/requirements")
    async def tacto_add_requirement(product_id: str, payload: dict):
        return tacto_workspace.add_requirement(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/specifications")
    async def tacto_add_specification(product_id: str, payload: dict):
        return tacto_workspace.add_specification(product_id, payload)

    @app.put("/api/tacto/products/{product_id}")
    async def tacto_update_product_details(product_id: str, payload: dict):
        return tacto_workspace.update_product_details(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/subsystems")
    async def tacto_add_subsystem(product_id: str, payload: dict):
        return tacto_workspace.add_subsystem(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/architecture-components")
    async def tacto_add_architecture_component(product_id: str, payload: dict):
        return tacto_workspace.add_architecture_component(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/bom-items")
    async def tacto_add_bom_item(product_id: str, payload: dict):
        return tacto_workspace.add_bom_item(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/ncr")
    async def tacto_add_ncr(product_id: str, payload: dict):
        return tacto_workspace.add_ncr(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/capa")
    async def tacto_add_capa(product_id: str, payload: dict):
        return tacto_workspace.add_capa(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-requests")
    async def tacto_add_change_request(product_id: str, payload: dict):
        return tacto_workspace.add_change_request(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-requests/{request_id}/decision")
    async def tacto_decide_change_request(product_id: str, request_id: str, payload: dict):
        return tacto_workspace.decide_change_request(product_id, request_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-orders")
    async def tacto_add_change_order(product_id: str, payload: dict):
        return tacto_workspace.add_change_order(product_id, payload)


    @app.post("/api/tacto/products/{product_id}/verification-cases")
    async def tacto_add_verification_case(product_id: str, payload: dict):
        return tacto_workspace.add_verification_case(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/verification-runs")
    async def tacto_add_verification_run(product_id: str, payload: dict):
        return tacto_workspace.add_verification_run(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/lifecycle-gates")
    async def tacto_add_lifecycle_gate(product_id: str, payload: dict):
        return tacto_workspace.add_lifecycle_gate(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/lifecycle-gate-reviews")
    async def tacto_review_lifecycle_gate(product_id: str, payload: dict):
        return tacto_workspace.review_lifecycle_gate(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/manufacturing-assessments")
    async def tacto_add_manufacturing_assessment(product_id: str, payload: dict):
        return tacto_workspace.add_manufacturing_assessment(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/manufacturing-operations")
    async def tacto_add_manufacturing_operation(product_id: str, payload: dict):
        return tacto_workspace.add_manufacturing_operation(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/work-instructions")
    async def tacto_add_work_instruction(product_id: str, payload: dict):
        return tacto_workspace.add_work_instruction(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/tooling")
    async def tacto_add_tooling_record(product_id: str, payload: dict):
        return tacto_workspace.add_tooling_record(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/pilot-lots")
    async def tacto_add_pilot_lot(product_id: str, payload: dict):
        return tacto_workspace.add_pilot_lot(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/production-readiness-reviews")
    async def tacto_add_production_readiness_review(product_id: str, payload: dict):
        return tacto_workspace.add_production_readiness_review(product_id, payload)

    @app.get("/eda", include_in_schema=False)
    async def eda_index():
        return FileResponse(_STATIC_DIR / "eda.html")

    @app.get("/tacto", include_in_schema=False)
    async def tacto_index():
        return FileResponse(_STATIC_DIR / "tacto.html")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(_STATIC_DIR / "index.html")

    @app.get("/canvas", include_in_schema=False)
    async def canvas():
        return FileResponse(_STATIC_DIR / "canvas.html")


    @app.get("/api/tacto/contacts")
    async def tacto_contacts():
        return tacto_workspace.contacts()

    @app.post("/api/tacto/contacts")
    async def tacto_add_contact(payload: dict):
        return tacto_workspace.add_contact(payload)

    @app.get("/api/tacto/products/{product_id}/supply-chain/suppliers")
    async def tacto_supplier_links(product_id: str):
        return tacto_workspace.supplier_links(product_id)

    @app.post("/api/tacto/products/{product_id}/supply-chain/suppliers")
    async def tacto_add_supplier_link(product_id: str, payload: dict):
        return tacto_workspace.add_supplier_link(product_id, payload)

    @app.get("/api/tacto/products/{product_id}/supply-chain/stock")
    async def tacto_stock_report(product_id: str):
        return tacto_workspace.stock_report(product_id)

    @app.get("/api/tacto/products/{product_id}/supply-chain/movements")
    async def tacto_stock_movements(product_id: str):
        return tacto_workspace.stock_movements(product_id)

    @app.post("/api/tacto/products/{product_id}/supply-chain/movements")
    async def tacto_add_stock_movement(product_id: str, payload: dict):
        return tacto_workspace.add_stock_movement(product_id, payload)


    @app.get("/api/tacto/products/{product_id}/procurement/quotes")
    async def tacto_supplier_quotes(product_id: str, bom_item_id: str = None):
        return tacto_workspace.supplier_quotes(product_id, bom_item_id)

    @app.post("/api/tacto/products/{product_id}/procurement/quotes")
    async def tacto_add_supplier_quote(product_id: str, payload: dict):
        return tacto_workspace.add_supplier_quote(product_id, payload)

    @app.get("/api/tacto/products/{product_id}/procurement/quote-comparison/{bom_item_id}")
    async def tacto_compare_supplier_quotes(product_id: str, bom_item_id: str):
        return tacto_workspace.compare_supplier_quotes(product_id, bom_item_id)

    @app.get("/api/tacto/products/{product_id}/procurement/purchase-orders")
    async def tacto_purchase_orders(product_id: str):
        return tacto_workspace.purchase_orders(product_id)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders")
    async def tacto_create_purchase_order(product_id: str, payload: dict):
        return tacto_workspace.create_purchase_order(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/action")
    async def tacto_update_purchase_order(product_id: str, order_id: str, payload: dict):
        return tacto_workspace.update_purchase_order(product_id, order_id, payload)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/receipts")
    async def tacto_receive_goods(product_id: str, order_id: str, payload: dict):
        return tacto_workspace.receive_goods(product_id, order_id, payload)

    @app.get("/api/tacto/products/{product_id}/procurement/goods-receipts")
    async def tacto_goods_receipts(product_id: str):
        return tacto_workspace.goods_receipts(product_id)

    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")
    return app


def _available_port(host: str = "127.0.0.1") -> int:
    """Ask the OS for an available local TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main() -> None:
    """Run Studio on loopback and open it in the default browser."""
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "Purple Idiot Studio requires Uvicorn. "
            "Install them with: pip install purple-idiot[studio]"
        ) from exc
    host = "127.0.0.1"
    port = _available_port(host)
    url = "http://{}:{}".format(host, port)
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    print("Purple Idiot Studio is starting at {}".format(url))
    print("This server is only accessible from this computer. Press Ctrl+C to stop.")
    uvicorn.run(create_app(), host=host, port=port, log_level="info")


if __name__ == "__main__":  # pragma: no cover
    main()
