"""Shared host-side lifecycle service for UEIF provider entry points.

The SDK, CLI and Studio API delegate to this service. It never installs during
provider listing, inspection, job submission or module import.
"""
import re
import shutil
import subprocess

from .install import create_install_plan, execute_install_plan
from .providers import get_provider_manifest, list_provider_manifests


class ProviderLifecycleService:
    """One policy boundary for provider discovery, planning and installation.

    `authorize_install` and `is_admin` are trusted host callbacks. They are
    deliberately constructor-only: request payloads cannot supply or replace
    either callback.
    """

    def __init__(
        self,
        authorize_install=None,
        is_admin=None,
        which=None,
        run=None,
        planner=None,
        installer=None,
        audit_store=None,
        audit_actor=None,
    ):
        self._authorize_install = authorize_install
        self._is_admin = is_admin
        self._which = shutil.which if which is None else which
        self._run = subprocess.run if run is None else run
        self._planner = create_install_plan if planner is None else planner
        self._installer = execute_install_plan if installer is None else installer
        self._audit_store = audit_store
        self._audit_actor = audit_actor
        self._plans = {}

    @property
    def installation_authorized_by_host(self):
        return (
            callable(self._authorize_install)
            and callable(self._is_admin)
        )

    def inspect_provider(self, provider_id):
        try:
            manifest = get_provider_manifest(provider_id)
        except KeyError as exc:
            raise ValueError("unknown UEIF provider: {}".format(provider_id)) from exc
        executable = self._which(manifest.executable)
        result = {
            "provider_id": manifest.provider_id,
            "display_name": manifest.display_name,
            "manifest_schema_version": manifest.schema_version,
            "executable": manifest.executable,
            "status": "not_installed",
            "resolved": False,
            "version": None,
            "probe_status": "not_run",
            "reason": "provider_executable_not_found",
            "supported_platforms": list(manifest.supported_platforms),
            "supported_operations": list(manifest.supported_operations),
            "adapter_ids": list(manifest.adapter_ids),
            "install_backend": manifest.install_backend,
            "source_policy_id": manifest.source_policy_id,
        }
        if not executable:
            return result
        result["resolved"] = True
        try:
            probe = self._run(
                [executable] + list(manifest.version_arguments),
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            result.update(
                status="installed_unverified",
                probe_status="failed",
                reason="provider_version_probe_failed",
            )
            return result
        output = " ".join(
            part.strip() for part in (probe.stdout or "", probe.stderr or "") if part.strip()
        )
        result["version"] = output[:512] if output else None
        if probe.returncode == 0 and output:
            result.update(
                status="available",
                probe_status="passed",
                reason="fixed_version_probe_passed",
            )
        else:
            result.update(
                status="installed_unverified",
                probe_status="failed",
                reason="provider_version_probe_failed",
            )
        return result

    def list_providers(self):
        return {"providers": [
            self.inspect_provider(item.provider_id)
            for item in list_provider_manifests()
        ]}

    def verify_provider(self, provider_id):
        """Run and audit the fixed version probe; this is not live-tool smoke."""
        result = self.inspect_provider(provider_id)
        if not callable(getattr(self._audit_store, "append", None)):
            result["audit_status"] = "not_configured"
            return result
        try:
            manifest = get_provider_manifest(provider_id)
            actor = self._audit_actor() if callable(self._audit_actor) else None
            self._audit_store.append({
                "event_type": "provider_verification",
                "provider_id": manifest.provider_id,
                "manifest_schema_version": manifest.schema_version,
                "source_policy_id": manifest.source_policy_id,
                "actor": actor,
                "status": result.get("status"),
                "probe_status": result.get("probe_status"),
                "version": result.get("version"),
                "reason": result.get("reason"),
            })
            result["audit_status"] = "recorded"
        except Exception:
            result["audit_status"] = "write_failed"
        return result

    def plan_install(self, provider_id, version=None):
        try:
            manifest = get_provider_manifest(provider_id)
        except KeyError as exc:
            raise ValueError("unknown UEIF provider: {}".format(provider_id)) from exc
        plan = self._planner(
            manifest.provider_id,
            version=version,
            which=self._which,
            run=self._run,
        )
        value = plan.to_dict()
        if plan.plan_id:
            if len(self._plans) >= 64:
                self._plans.pop(next(iter(self._plans)))
            self._plans[plan.plan_id] = plan
        return value

    def read_install_audit(self, limit=100):
        """Return host-persisted installation events with an explicit integrity state."""
        if self._audit_store is None:
            return {
                "status": "not_configured",
                "events": [],
                "records": [],
                "integrity": "unavailable",
            }
        reader = getattr(self._audit_store, "read", None)
        verified_reader = getattr(self._audit_store, "read_verified", None)
        try:
            if callable(reader):
                result = reader(limit=limit)
                records = list(result.get("records", []))
                integrity = result.get("integrity", "unavailable")
            elif callable(verified_reader):
                records = list(verified_reader())
                integrity = "verified"
            else:
                records = []
                integrity = "unavailable"
            return {
                "status": integrity,
                "events": records,
                "records": records,
                "integrity": integrity,
            }
        except (OSError, ValueError):
            return {
                "status": "failed",
                "events": [],
                "records": [],
                "integrity": "failed",
            }

    def request_install(self, plan_id):
        """Consume a previously created plan; authorization is host-owned."""
        if not isinstance(plan_id, str) or not re.fullmatch(r"[a-f0-9]{64}", plan_id):
            return {"status": "blocked", "reason": "installation_plan_not_found"}
        plan = self._plans.pop(plan_id, None)
        if plan is None:
            return {"status": "blocked", "reason": "installation_plan_not_found"}
        if not callable(getattr(self._audit_store, "append", None)):
            return {"status": "blocked", "reason": "trusted_install_audit_store_required"}
        try:
            manifest = get_provider_manifest(plan.provider_id)
        except KeyError:
            return {"status": "blocked", "reason": "unknown_UEIF_provider"}
        try:
            actor = self._audit_actor() if callable(self._audit_actor) else None
        except Exception:
            actor = "host_actor_resolution_failed"
        audit_context = {
            "provider_id": plan.provider_id,
            "manifest_schema_version": manifest.schema_version,
            "source_policy_id": manifest.source_policy_id,
            "backend": plan.backend,
            "package_id": plan.package_id,
            "package_version": plan.package_version,
            "platform_id": plan.platform_id,
            "plan_id": plan.plan_id,
            "actor": actor,
        }
        try:
            self._audit_store.append({
                "event_type": "install_requested",
                **audit_context,
            })
        except Exception:
            return {"status": "blocked", "reason": "install_audit_write_failed"}
        try:
            result = self._installer(
                plan,
                authorize=self._authorize_install,
                run=self._run,
                is_admin=self._is_admin,
                which=self._which,
                include_output=True,
            )
        except Exception:
            result = {
                "status": "install_failed",
                "reason": "installer_unexpected_error",
                "partial_changes_possible": True,
            }
        audit_result = dict(result) if isinstance(result, dict) else {
            "status": "install_failed",
            "reason": "installer_returned_invalid_result",
        }
        stdout_excerpt = audit_result.pop("stdout_excerpt", "")
        stderr_excerpt = audit_result.pop("stderr_excerpt", "")
        try:
            self._audit_store.append({
                "event_type": "install_outcome",
                **audit_context,
                "status": audit_result.get("status"),
                "reason": audit_result.get("reason"),
                "return_code": audit_result.get("return_code"),
                "partial_changes_possible": audit_result.get("partial_changes_possible", False),
                "stdout_excerpt": stdout_excerpt,
                "stderr_excerpt": stderr_excerpt,
            })
            audit_result["audit_status"] = "recorded"
        except Exception:
            # The pre-install event is durable, but the outcome could not be
            # appended. Report this explicitly; never claim an audited success.
            audit_result["audit_status"] = "outcome_write_failed"
        return audit_result


__all__ = ["ProviderLifecycleService"]
