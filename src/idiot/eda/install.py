"""Explicit, pinned Linux package installation for built-in UEIF providers.

Planning is read-only. Installation is a separate privileged host action that
requires a caller-supplied authorization callback and an exact apt candidate.
No shell, sudo escalation, repository setup, package-index refresh or auto-install
is performed by this module.
"""
from dataclasses import dataclass
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from typing import Optional, Tuple

from .providers import get_provider_manifest


_PACKAGE_IDS = {
    "kicad": "kicad",
    "klayout": "klayout",
    "ngspice": "ngspice",
    "openroad": "openroad",
}
_VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+:~_-]{0,127}$")


@dataclass(frozen=True)
class InstallationPlan:
    provider_id: str
    status: str
    reason: str
    backend: str
    package_id: str
    package_version: str
    platform_id: str
    plan_id: str
    command_preview: Tuple[str, ...]
    requires_administrator: bool = True

    def to_dict(self):
        return {
            "provider_id": self.provider_id,
            "status": self.status,
            "reason": self.reason,
            "backend": self.backend,
            "package_id": self.package_id,
            "package_version": self.package_version,
            "platform_id": self.platform_id,
            "plan_id": self.plan_id,
            "command_preview": list(self.command_preview),
            "requires_administrator": self.requires_administrator,
        }


def _platform_id(system_name, machine):
    if system_name != "Linux":
        return None
    normalized = machine.lower()
    if normalized in ("x86_64", "amd64"):
        return "linux-x86_64"
    if normalized in ("aarch64", "arm64"):
        return "linux-aarch64"
    return None


def _host_distro_id():
    """Read the operating-system vendor ID from the standard host metadata file."""
    try:
        with open("/etc/os-release", "r") as handle:
            for line in handle:
                if line.startswith("ID="):
                    return line.split("=", 1)[1].strip().strip('"').lower()
    except OSError:
        return ""
    return ""


def _blocked(provider_id, reason, platform_id=""):
    return InstallationPlan(
        provider_id, "blocked", reason, "apt", _PACKAGE_IDS.get(provider_id, ""),
        "", platform_id or "", "", tuple(), True,
    )


def create_install_plan(
    provider_id,
    version=None,
    which=None,
    run=None,
    system_name=None,
    machine=None,
    distro_id=None,
):
    """Create a read-only apt install plan pinned to the host's apt candidate."""
    manifest = get_provider_manifest(provider_id)
    which = shutil.which if which is None else which
    run = subprocess.run if run is None else run
    system_name = platform.system() if system_name is None else system_name
    machine = platform.machine() if machine is None else machine
    platform_id = _platform_id(system_name, machine)

    if platform_id is None or platform_id not in manifest.supported_platforms:
        return _blocked(provider_id, "unsupported_host_platform", platform_id or "")
    distro_id = _host_distro_id() if distro_id is None else distro_id
    if distro_id.lower() not in ("ubuntu", "debian", "linuxmint", "pop"):
        return _blocked(provider_id, "unsupported_linux_distribution", platform_id)

    if which(manifest.executable):
        return InstallationPlan(
            provider_id, "already_present", "provider_executable_already_on_path",
            "apt", _PACKAGE_IDS[provider_id], "", platform_id, "", tuple(), True,
        )

    apt_cache = which("apt-cache")
    apt_get = which("apt-get")
    if not apt_cache or not apt_get:
        return _blocked(provider_id, "apt_backend_unavailable", platform_id)

    package_id = _PACKAGE_IDS[provider_id]
    try:
        result = run(
            [apt_cache, "policy", package_id],
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return _blocked(provider_id, "package_candidate_lookup_failed", platform_id)
    if result.returncode != 0:
        return _blocked(provider_id, "package_candidate_lookup_failed", platform_id)

    candidate = ""
    for line in (result.stdout or "").splitlines():
        if line.strip().startswith("Candidate:"):
            candidate = line.split(":", 1)[1].strip()
            break
    if not candidate or candidate == "(none)" or not _VERSION_RE.match(candidate):
        return _blocked(provider_id, "package_candidate_unavailable", platform_id)
    if version is not None and version != candidate:
        return _blocked(provider_id, "requested_version_not_current_apt_candidate", platform_id)

    package_version = candidate
    command = (
        apt_get, "install", "-y", "--no-install-recommends", "--",
        "{}={}".format(package_id, package_version),
    )
    payload = {
        "provider_id": provider_id,
        "platform_id": platform_id,
        "backend": "apt",
        "package_id": package_id,
        "package_version": package_version,
        "command": list(command),
    }
    plan_id = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return InstallationPlan(
        provider_id, "ready", "pinned_apt_candidate_available", "apt",
        package_id, package_version, platform_id, plan_id, command, True,
    )


def execute_install_plan(plan, authorize, run=None, is_admin=None, which=None, include_output=False):
    """Execute one plan only after explicit host authorization.

    The authorization callback must be supplied by the trusted host, not by an
    untrusted project payload or model. The caller is responsible for invoking
    this function only from a direct operator action.
    """
    if not isinstance(plan, InstallationPlan):
        raise TypeError("plan must be an InstallationPlan")
    if plan.status != "ready" or not plan.plan_id or not plan.command_preview:
        return {"status": "blocked", "reason": "installation_plan_not_ready"}
    if plan.provider_id not in _PACKAGE_IDS or plan.package_id != _PACKAGE_IDS[plan.provider_id]:
        return {"status": "blocked", "reason": "installation_plan_invalid"}
    if plan.backend != "apt" or plan.platform_id not in ("linux-x86_64", "linux-aarch64"):
        return {"status": "blocked", "reason": "installation_plan_invalid"}
    if not _VERSION_RE.match(plan.package_version or ""):
        return {"status": "blocked", "reason": "installation_plan_invalid"}
    which = shutil.which if which is None else which
    apt_get = which("apt-get")
    expected_command = (
        apt_get, "install", "-y", "--no-install-recommends", "--",
        "{}={}".format(plan.package_id, plan.package_version),
    )
    payload = {
        "provider_id": plan.provider_id,
        "platform_id": plan.platform_id,
        "backend": "apt",
        "package_id": plan.package_id,
        "package_version": plan.package_version,
        "command": list(expected_command),
    }
    expected_id = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if not apt_get or tuple(plan.command_preview) != expected_command or plan.plan_id != expected_id:
        return {"status": "blocked", "reason": "installation_plan_invalid"}
    if not callable(authorize):
        return {"status": "blocked", "reason": "trusted_host_authorizer_required"}
    if not callable(is_admin) or not is_admin():
        return {"status": "blocked", "reason": "administrator_privileges_required"}
    try:
        approved = authorize(plan)
    except Exception:
        return {"status": "blocked", "reason": "host_authorization_failed"}
    if approved is not True:
        return {"status": "blocked", "reason": "installation_not_authorized"}

    run = subprocess.run if run is None else run
    try:
        result = run(
            list(plan.command_preview),
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        return {
            "status": "partial_install",
            "reason": "installation_timed_out_partial_state_unknown",
            "partial_changes_possible": True,
            "recovery_action": "inspect_package_manager_state_then_run_provider_verification",
            **({
                "stdout_excerpt": _bounded_process_output(exc.stdout),
                "stderr_excerpt": _bounded_process_output(exc.stderr),
            } if include_output else {}),
        }
    except KeyboardInterrupt:
        return {
            "status": "cancelled",
            "reason": "installation_interrupted_partial_state_unknown",
            "partial_changes_possible": True,
            "recovery_action": "inspect_package_manager_state_then_run_provider_verification",
        }
    except OSError:
        return {"status": "install_failed", "reason": "installer_execution_failed"}

    output = {
        "stdout_excerpt": _bounded_process_output(result.stdout),
        "stderr_excerpt": _bounded_process_output(result.stderr),
    }
    if result.returncode != 0:
        return {
            "status": "partial_install",
            "reason": "package_manager_returned_nonzero_partial_state_unknown",
            "return_code": result.returncode,
            "partial_changes_possible": True,
            "recovery_action": "inspect_package_manager_state_then_run_provider_verification",
            **(output if include_output else {}),
        }
    return {
        "status": "installed_unverified",
        "reason": "package_manager_completed_post_install_verification_required",
        "provider_id": plan.provider_id,
        "package_id": plan.package_id,
        "package_version": plan.package_version,
        "plan_id": plan.plan_id,
        **(output if include_output else {}),
    }


def _bounded_process_output(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if not isinstance(value, str):
        return ""
    return value[-4096:]


__all__ = ["InstallationPlan", "create_install_plan", "execute_install_plan"]
