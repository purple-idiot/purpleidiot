"""Declarative, dependency-free catalog of trusted UEIF EDA providers.

Provider manifests are data only. They describe fixed executable/version probes and
compatibility metadata; they never contain commands, download URLs or installer code.
"""
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple


PROVIDER_MANIFEST_SCHEMA_VERSION = "1.0"
_SUPPORTED_PLATFORMS = ("linux-x86_64", "linux-aarch64", "windows-x86_64", "macos-arm64", "macos-x86_64")


@dataclass(frozen=True)
class ProviderManifest:
    """Validated immutable metadata for one provider integration."""

    provider_id: str
    display_name: str
    schema_version: str
    executable: str
    version_arguments: Tuple[str, ...]
    supported_platforms: Tuple[str, ...]
    supported_operations: Tuple[str, ...]
    adapter_ids: Tuple[str, ...]
    install_backend: Optional[str] = None
    source_policy_id: Optional[str] = None

    def to_dict(self):
        """Return a JSON-compatible copy; tuples become lists."""
        return {
            "provider_id": self.provider_id,
            "display_name": self.display_name,
            "schema_version": self.schema_version,
            "executable": self.executable,
            "version_arguments": list(self.version_arguments),
            "supported_platforms": list(self.supported_platforms),
            "supported_operations": list(self.supported_operations),
            "adapter_ids": list(self.adapter_ids),
            "install_backend": self.install_backend,
            "source_policy_id": self.source_policy_id,
        }


_BUILTIN_MANIFESTS = (
    ProviderManifest(
        "kicad", "KiCad", PROVIDER_MANIFEST_SCHEMA_VERSION, "kicad-cli",
        ("version",), _SUPPORTED_PLATFORMS,
        ("schematic_export", "pcb_export", "design_inspection"),
        ("kicad-ipc",), "system_package", "kicad_official_or_os_repo",
    ),
    ProviderManifest(
        "klayout", "KLayout", PROVIDER_MANIFEST_SCHEMA_VERSION, "klayout",
        ("-v",), _SUPPORTED_PLATFORMS,
        ("layout_read", "layout_export", "drc"),
        ("klayout-batch",), "system_package", "klayout_official_or_os_repo",
    ),
    ProviderManifest(
        "ngspice", "ngspice", PROVIDER_MANIFEST_SCHEMA_VERSION, "ngspice",
        ("--version",), _SUPPORTED_PLATFORMS,
        ("spice_simulation",), ("ngspice-batch",),
        "system_package", "ngspice_official_or_os_repo",
    ),
    ProviderManifest(
        "openroad", "OpenROAD", PROVIDER_MANIFEST_SCHEMA_VERSION, "openroad",
        ("-version",), _SUPPORTED_PLATFORMS,
        ("floorplan", "placement", "routing", "timing_analysis"),
        ("openroad-flow",), "system_package", "openroad_official_or_os_repo",
    ),
)
_BUILTIN_BY_ID = {item.provider_id: item for item in _BUILTIN_MANIFESTS}


def list_provider_manifests():
    """Return built-in trusted manifests in stable provider-ID order."""
    return tuple(_BUILTIN_BY_ID[key] for key in sorted(_BUILTIN_BY_ID))


def get_provider_manifest(provider_id):
    """Return a built-in manifest; unknown IDs fail closed with KeyError."""
    if not isinstance(provider_id, str) or not provider_id.strip():
        raise ValueError("provider_id must be a non-empty string")
    return _BUILTIN_BY_ID[provider_id.strip()]


def validate_provider_manifest(data):
    """Validate untrusted manifest data and return an immutable typed manifest.

    This validates shape and safe declarative values only. It does not grant trust
    to third-party manifests or authorize installation.
    """
    if not isinstance(data, Mapping):
        raise TypeError("manifest must be a mapping")
    allowed = {
        "provider_id", "display_name", "schema_version", "executable",
        "version_arguments", "supported_platforms", "supported_operations",
        "adapter_ids", "install_backend", "source_policy_id",
    }
    unknown = set(data) - allowed
    if unknown:
        raise ValueError("unsupported manifest fields: {}".format(", ".join(sorted(unknown))))
    required = allowed - {"install_backend", "source_policy_id"}
    missing = required - set(data)
    if missing:
        raise ValueError("missing manifest fields: {}".format(", ".join(sorted(missing))))

    def safe_token(value, field):
        if not isinstance(value, str) or not value or value.strip() != value:
            raise ValueError("{} must be a non-empty trimmed string".format(field))
        if any(char in value for char in ("\\x00", "\\n", "\\r", ";", "|", "&", "$", "`")):
            raise ValueError("{} contains a forbidden character".format(field))
        return value

    provider_id = safe_token(data["provider_id"], "provider_id")
    if provider_id.lower() != provider_id or not all(c.isalnum() or c in "-_" for c in provider_id):
        raise ValueError("provider_id must be a lowercase stable identifier")
    if data["schema_version"] != PROVIDER_MANIFEST_SCHEMA_VERSION:
        raise ValueError("unsupported provider manifest schema_version")
    executable = safe_token(data["executable"], "executable")
    if "/" in executable or "\\\\" in executable:
        raise ValueError("executable must be a basename, not a path")

    def token_tuple(field, allowed_values=None):
        values = data[field]
        if not isinstance(values, (list, tuple)) or not values:
            raise ValueError("{} must be a non-empty list".format(field))
        result = tuple(safe_token(value, field) for value in values)
        if len(set(result)) != len(result):
            raise ValueError("{} must not contain duplicates".format(field))
        if allowed_values is not None and any(value not in allowed_values for value in result):
            raise ValueError("{} contains an unsupported value".format(field))
        return result

    platforms = token_tuple("supported_platforms", _SUPPORTED_PLATFORMS)
    arguments = token_tuple("version_arguments")
    if any("/" in arg or "\\\\" in arg or any(not (c.isalnum() or c in "-_.") for c in arg) for arg in arguments):
        raise ValueError("version_arguments contains an invalid probe token")
    operations = token_tuple("supported_operations")
    adapters = token_tuple("adapter_ids")
    backend = data.get("install_backend")
    source_policy = data.get("source_policy_id")
    if backend is not None:
        backend = safe_token(backend, "install_backend")
        if backend not in ("system_package", "vendor_managed"):
            raise ValueError("install_backend is not a reviewed backend")
    if source_policy is not None:
        source_policy = safe_token(source_policy, "source_policy_id")
        if not all(c.isalnum() or c in "-_" for c in source_policy):
            raise ValueError("source_policy_id must be a stable policy identifier")

    return ProviderManifest(
        provider_id, safe_token(data["display_name"], "display_name"),
        PROVIDER_MANIFEST_SCHEMA_VERSION, executable, arguments, platforms,
        operations, adapters, backend, source_policy,
    )


__all__ = [
    "PROVIDER_MANIFEST_SCHEMA_VERSION", "ProviderManifest",
    "list_provider_manifests", "get_provider_manifest",
    "validate_provider_manifest",
]
