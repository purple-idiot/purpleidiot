"""Explicit, hash-pinned distribution of trusted third-party UEIF adapter wheels."""
from dataclasses import dataclass
from email.parser import BytesParser
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile

from .compatibility import UEIF_API_VERSION, negotiate_api_compatibility

_ID = re.compile(r"^[a-z][a-z0-9_.-]{1,127}$")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.!+_-]{0,127}$")
_WHEEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.+-]{0,180}\.whl$")
_DIGEST = re.compile(r"^[a-f0-9]{64}$")


def _norm_name(value):
    return re.sub(r"[-_.]+", "-", value).lower()


@dataclass(frozen=True)
class AdapterDistributionManifest:
    """Trusted host metadata for one locally staged adapter wheel."""
    adapter_id: str
    distribution_name: str
    distribution_version: str
    wheel_filename: str
    sha256: str
    minimum_ueif_api: str
    maximum_ueif_api: str

    def __post_init__(self):
        checks = (
            (self.adapter_id, _ID, "adapter_id"),
            (self.distribution_name, _NAME, "distribution_name"),
            (self.distribution_version, _VERSION, "distribution_version"),
            (self.wheel_filename, _WHEEL, "wheel_filename"),
            (self.sha256, _DIGEST, "sha256"),
        )
        for value, pattern, field in checks:
            if not isinstance(value, str) or not pattern.fullmatch(value):
                raise ValueError("{} is invalid".format(field))
        result = negotiate_api_compatibility(
            UEIF_API_VERSION, self.minimum_ueif_api, self.maximum_ueif_api
        )
        if not result.compatible:
            raise ValueError("adapter wheel is incompatible with this UEIF API version")

    def to_dict(self):
        return {
            "adapter_id": self.adapter_id,
            "distribution_name": self.distribution_name,
            "distribution_version": self.distribution_version,
            "wheel_filename": self.wheel_filename,
            "sha256": self.sha256,
            "minimum_ueif_api": self.minimum_ueif_api,
            "maximum_ueif_api": self.maximum_ueif_api,
        }


@dataclass(frozen=True)
class AdapterDistributionPlan:
    """One-use installation plan bound to the trusted manifest and wheel digest."""
    adapter_id: str
    distribution_name: str
    distribution_version: str
    wheel_filename: str
    sha256: str
    ueif_api_version: str
    plan_id: str
    action: str = "install_or_update"

    def to_dict(self):
        return {
            "adapter_id": self.adapter_id,
            "distribution_name": self.distribution_name,
            "distribution_version": self.distribution_version,
            "wheel_filename": self.wheel_filename,
            "sha256": self.sha256,
            "ueif_api_version": self.ueif_api_version,
            "plan_id": self.plan_id,
            "action": self.action,
            "requires_administrator": True,
            "network_access": False,
            "dependency_resolution": False,
        }


def _wheel_metadata(path):
    try:
        with zipfile.ZipFile(path, "r") as archive:
            members = archive.infolist()
            for item in members:
                name = item.filename
                parts = name.split("/")
                if name.startswith("/") or chr(92) in name or ".." in parts:
                    raise ValueError("wheel contains an unsafe archive path")
                if name.endswith(".pth") or name in ("sitecustomize.py", "usercustomize.py"):
                    raise ValueError("wheel contains an interpreter startup hook")
            entries = [
                item for item in members
                if item.filename.endswith(".dist-info/METADATA")
                and item.filename.count("/") == 1
            ]
            if len(entries) != 1 or entries[0].file_size > 65536:
                raise ValueError("wheel must contain exactly one bounded dist-info/METADATA")
            metadata = BytesParser().parsebytes(archive.read(entries[0]))
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        raise ValueError("wheel archive is invalid") from exc
    name, version = metadata.get("Name"), metadata.get("Version")
    if not isinstance(name, str) or not isinstance(version, str):
        raise ValueError("wheel metadata must declare Name and Version")
    return name, version


def _file_digest(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pip_install_adapter_wheel(plan, wheel_path, run=None, python_executable=None):
    """Install one local wheel offline, without dependency resolution or a shell."""
    if not isinstance(plan, AdapterDistributionPlan):
        raise TypeError("plan must be an AdapterDistributionPlan")
    run = subprocess.run if run is None else run
    python_executable = sys.executable if python_executable is None else python_executable
    command = [
        python_executable, "-m", "pip", "install", "--upgrade",
        "--no-deps", "--no-index", "--disable-pip-version-check",
        "--no-compile", "--", wheel_path,
    ]
    try:
        result = run(command, capture_output=True, text=True, timeout=300, check=False)
    except subprocess.TimeoutExpired:
        return {"status": "install_interrupted", "reason": "installer_timeout", "partial_changes_possible": True}
    except OSError:
        return {"status": "install_failed", "reason": "installer_unavailable", "partial_changes_possible": False}
    if result.returncode:
        return {"status": "install_failed", "reason": "installer_nonzero_exit", "partial_changes_possible": True}
    return {
        "status": "installed_unverified",
        "reason": "wheel_installed_import_not_attempted",
    }


class AdapterDistributionService:
    """Host-owned catalog, plan and install boundary for trusted adapter wheels.

    The host supplies trusted manifests and authorization callbacks. Installation
    never imports, discovers, instantiates or registers the installed adapter.
    """
    def __init__(
        self, package_root, manifests, authorize_install=None, is_admin=None,
        installer=None, audit_store=None, audit_actor=None,
    ):
        if not isinstance(package_root, str) or not package_root or os.path.islink(package_root):
            raise ValueError("package_root must be a non-symlink trusted directory")
        self._package_root = os.path.realpath(package_root)
        if not os.path.isdir(self._package_root):
            raise ValueError("package_root must exist as a directory")
        values = tuple(manifests)
        if any(not isinstance(item, AdapterDistributionManifest) for item in values):
            raise TypeError("manifests must contain AdapterDistributionManifest values")
        if len({item.adapter_id for item in values}) != len(values):
            raise ValueError("adapter_id values must be unique")
        if len({_norm_name(item.distribution_name) for item in values}) != len(values):
            raise ValueError("distribution_name values must be unique")
        self._manifests = {item.adapter_id: item for item in values}
        self._authorize = authorize_install
        self._is_admin = is_admin
        self._installer = pip_install_adapter_wheel if installer is None else installer
        self._audit = audit_store
        self._actor = audit_actor
        self._plans = {}

    @property
    def installation_authorized_by_host(self):
        return callable(self._authorize) and callable(self._is_admin)

    def list_adapters(self):
        return {"adapters": [
            {**manifest.to_dict(), "distribution_status": "catalogued",
             "installation_status": "unknown"}
            for _, manifest in sorted(self._manifests.items())
        ]}

    def _verify_wheel(self, manifest):
        path = os.path.join(self._package_root, manifest.wheel_filename)
        if os.path.islink(path) or not os.path.isfile(path):
            raise ValueError("trusted adapter wheel is unavailable")
        resolved = os.path.realpath(path)
        if os.path.commonpath((self._package_root, resolved)) != self._package_root:
            raise ValueError("adapter wheel escapes trusted package root")
        if _file_digest(resolved) != manifest.sha256:
            raise ValueError("wheel digest does not match trusted manifest")
        name, version = _wheel_metadata(resolved)
        if _norm_name(name) != _norm_name(manifest.distribution_name):
            raise ValueError("wheel distribution name does not match trusted manifest")
        if version != manifest.distribution_version:
            raise ValueError("wheel distribution version does not match trusted manifest")
        return resolved

    def plan_install(self, adapter_id):
        manifest = self._manifests.get(adapter_id)
        if manifest is None:
            raise ValueError("adapter is not present in trusted distribution catalog")
        wheel_path = self._verify_wheel(manifest)
        payload = {
            **manifest.to_dict(),
            "ueif_api_version": UEIF_API_VERSION,
            "path_digest": hashlib.sha256(wheel_path.encode("utf-8")).hexdigest(),
        }
        plan_id = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        plan = AdapterDistributionPlan(
            manifest.adapter_id, manifest.distribution_name,
            manifest.distribution_version, manifest.wheel_filename,
            manifest.sha256, UEIF_API_VERSION, plan_id,
        )
        if len(self._plans) >= 64:
            self._plans.pop(next(iter(self._plans)))
        self._plans[plan_id] = (plan, wheel_path)
        return plan.to_dict()

    def install(self, plan_id):
        if not isinstance(plan_id, str) or not _DIGEST.fullmatch(plan_id):
            return {"status": "blocked", "reason": "distribution_plan_not_found"}
        stored = self._plans.pop(plan_id, None)
        if stored is None:
            return {"status": "blocked", "reason": "distribution_plan_not_found"}
        plan, wheel_path = stored
        if not self.installation_authorized_by_host:
            return {"status": "blocked", "reason": "trusted_host_authorizer_required"}
        try:
            if not self._is_admin():
                return {"status": "blocked", "reason": "administrator_privileges_required"}
            if not self._authorize(plan):
                return {"status": "blocked", "reason": "host_authorization_denied"}
        except Exception:
            return {"status": "blocked", "reason": "host_authorization_failed"}
        if not callable(getattr(self._audit, "append", None)):
            return {"status": "blocked", "reason": "trusted_distribution_audit_store_required"}
        manifest = self._manifests.get(plan.adapter_id)
        if manifest is None:
            return {"status": "blocked", "reason": "trusted_manifest_unavailable"}
        try:
            if self._verify_wheel(manifest) != wheel_path or manifest.sha256 != plan.sha256:
                return {"status": "blocked", "reason": "distribution_plan_changed"}
        except (OSError, ValueError):
            return {"status": "blocked", "reason": "wheel_integrity_verification_failed"}
        try:
            actor = self._actor() if callable(self._actor) else None
        except Exception:
            actor = "host_actor_resolution_failed"
        audit = {
            "adapter_id": plan.adapter_id,
            "distribution_name": plan.distribution_name,
            "distribution_version": plan.distribution_version,
            "wheel_sha256": plan.sha256,
            "plan_id": plan.plan_id,
            "ueif_api_version": plan.ueif_api_version,
            "actor": actor,
        }
        try:
            self._audit.append({"event_type": "adapter_distribution_requested", **audit})
        except Exception:
            return {"status": "blocked", "reason": "distribution_audit_write_failed"}
        try:
            result = self._installer(plan, wheel_path)
            if not isinstance(result, dict):
                result = {"status": "install_failed", "reason": "installer_returned_invalid_result"}
        except Exception:
            result = {"status": "install_failed", "reason": "installer_unexpected_error"}
        public = {
            key: result[key] for key in ("status", "reason", "partial_changes_possible")
            if key in result
        }
        try:
            self._audit.append({
                "event_type": "adapter_distribution_outcome", **audit,
                "status": public.get("status", "install_failed"),
                "reason": public.get("reason", "unspecified"),
            })
            public["audit_status"] = "recorded"
        except Exception:
            public["audit_status"] = "outcome_write_failed"
        return public


__all__ = [
    "AdapterDistributionManifest", "AdapterDistributionPlan",
    "AdapterDistributionService", "pip_install_adapter_wheel",
]
