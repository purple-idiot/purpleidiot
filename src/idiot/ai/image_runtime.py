"""Local hardware discovery and safe image-model profile selection.

Discovery is advisory, local-only, and never installs or downloads models.
"""
import csv
import ctypes
import io
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Optional, Tuple

_MIB = 1024 * 1024


@dataclass(frozen=True)
class AcceleratorInfo:
    """A locally detected accelerator; memory values are bytes."""
    name: str
    vendor: str
    backend: str
    total_memory_bytes: Optional[int] = None
    free_memory_bytes: Optional[int] = None


@dataclass(frozen=True)
class HardwareCapabilities:
    """Privacy-preserving hardware facts for the current machine."""
    operating_system: str
    os_release: str
    architecture: str
    cpu_count: int
    system_memory_bytes: Optional[int]
    free_disk_bytes: Optional[int]
    available_system_memory_bytes: Optional[int] = None
    accelerators: Tuple[AcceleratorInfo, ...] = field(default_factory=tuple)
    warnings: Tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self):
        """Return a JSON-friendly report without serial numbers or device IDs."""
        return {
            "operating_system": self.operating_system,
            "os_release": self.os_release,
            "architecture": self.architecture,
            "cpu_count": self.cpu_count,
            "system_memory_bytes": self.system_memory_bytes,
            "available_system_memory_bytes": self.available_system_memory_bytes,
            "free_disk_bytes": self.free_disk_bytes,
            "accelerators": [
                {
                    "name": item.name, "vendor": item.vendor, "backend": item.backend,
                    "total_memory_bytes": item.total_memory_bytes,
                    "free_memory_bytes": item.free_memory_bytes,
                }
                for item in self.accelerators
            ],
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class ImageModelProfile:
    """A model/workflow profile with benchmarked minimum hardware gates.

    Automatic selection is permitted only after requirements are measured and
    the profile is explicitly marked validated.
    """
    profile_id: str
    display_name: str
    model_id: str
    backend: str
    minimum_system_memory_bytes: int
    minimum_free_disk_bytes: int
    minimum_available_system_memory_bytes: Optional[int] = None
    minimum_total_vram_bytes: Optional[int] = None
    minimum_free_vram_bytes: Optional[int] = None
    priority: int = 0
    supports_reference_images: bool = False
    benchmark_status: str = "pending"
    auto_select_enabled: bool = False

    def __post_init__(self):
        for name in ("profile_id", "display_name", "model_id", "backend"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError("{} must be a non-empty string".format(name))
        for name in ("minimum_system_memory_bytes", "minimum_free_disk_bytes"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("{} must be a non-negative integer".format(name))
        for name in ("minimum_available_system_memory_bytes", "minimum_total_vram_bytes", "minimum_free_vram_bytes"):
            value = getattr(self, name)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, int) or value < 0
            ):
                raise ValueError("{} must be a non-negative integer or None".format(name))
        if self.minimum_free_vram_bytes is not None and self.minimum_total_vram_bytes is not None:
            if self.minimum_free_vram_bytes > self.minimum_total_vram_bytes:
                raise ValueError("minimum free VRAM cannot exceed minimum total VRAM")
        if isinstance(self.priority, bool) or not isinstance(self.priority, int):
            raise ValueError("priority must be an integer")
        if self.benchmark_status not in ("pending", "validated", "failed"):
            raise ValueError("benchmark_status must be pending, validated, or failed")
        if not isinstance(self.supports_reference_images, bool) or not isinstance(self.auto_select_enabled, bool):
            raise TypeError("profile capability flags must be booleans")
        if self.auto_select_enabled and self.benchmark_status != "validated":
            raise ValueError("automatic selection requires a validated benchmark")


@dataclass(frozen=True)
class ProfileAssessment:
    profile_id: str
    compatible: bool
    eligible_for_auto_selection: bool
    reasons: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ModelProfileSelection:
    selected_profile_id: Optional[str]
    assessments: Tuple[ProfileAssessment, ...]


def _system_memory_bytes():
    """Best-effort physical RAM detection using the standard library."""
    if sys.platform.startswith("linux") or "bsd" in sys.platform:
        try:
            return int(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"))
        except (AttributeError, OSError, ValueError):
            return None
    if sys.platform == "darwin":
        try:
            result = subprocess.run(
                ["sysctl", "-n", "hw.memsize"], stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, universal_newlines=True,
                timeout=2, check=False,
            )
            if result.returncode == 0:
                return int(result.stdout.strip())
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None
    if os.name == "nt":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        try:
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except (AttributeError, OSError):
            return None
    return None


def _available_system_memory_bytes():
    """Best-effort currently available RAM; unknown values fail closed if required."""
    if sys.platform.startswith("linux"):
        try:
            with open("/proc/meminfo", "r") as stream:
                for line in stream:
                    if line.startswith("MemAvailable:"):
                        return int(line.split()[1]) * 1024
        except (OSError, ValueError, IndexError):
            return None
    if os.name == "nt":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        try:
            status = MEMORYSTATUSEX()
            status.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullAvailPhys)
        except (AttributeError, OSError):
            return None
    return None


def _detect_nvidia_accelerators():
    """Detect NVIDIA GPUs when nvidia-smi is installed; never invoke a shell."""
    executable = shutil.which("nvidia-smi")
    if not executable:
        return (), ("NVIDIA GPU details unavailable: nvidia-smi was not found",)
    try:
        result = subprocess.run(
            [executable, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            universal_newlines=True, timeout=3, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return (), ("NVIDIA GPU query failed or timed out",)
    if result.returncode != 0:
        return (), ("NVIDIA GPU query returned an error",)
    accelerators = []
    try:
        for row in csv.reader(io.StringIO(result.stdout)):
            if len(row) != 3:
                continue
            name, total_mib, free_mib = (item.strip() for item in row)
            total, free = int(total_mib) * _MIB, int(free_mib) * _MIB
            if name and total > 0 and 0 <= free <= total:
                accelerators.append(AcceleratorInfo(
                    name=name[:160], vendor="NVIDIA", backend="cuda",
                    total_memory_bytes=total, free_memory_bytes=free,
                ))
    except (TypeError, ValueError):
        return (), ("NVIDIA GPU query returned an unrecognized format",)
    if not accelerators:
        return (), ("No usable NVIDIA GPU details were returned",)
    return tuple(accelerators), ()


def detect_hardware(data_path=None):
    """Inspect this PC locally; data_path controls which disk is measured."""
    warnings = []
    memory = _system_memory_bytes()
    available_memory = _available_system_memory_bytes()
    if memory is None:
        warnings.append("System RAM could not be determined on this platform")
    disk_free = None
    try:
        disk_free = int(shutil.disk_usage(os.path.abspath(data_path or os.getcwd())).free)
    except (OSError, ValueError):
        warnings.append("Free disk space could not be determined for the selected data path")
    accelerators, accelerator_warnings = _detect_nvidia_accelerators()
    warnings.extend(accelerator_warnings)
    return HardwareCapabilities(
        operating_system=platform.system() or "unknown",
        os_release=platform.release() or "unknown",
        architecture=platform.machine() or "unknown",
        cpu_count=os.cpu_count() or 1,
        system_memory_bytes=memory,
        free_disk_bytes=disk_free,
        available_system_memory_bytes=available_memory,
        accelerators=accelerators,
        warnings=tuple(warnings),
    )


def assess_model_profile(capabilities, profile):
    """Evaluate a profile against measured local facts without guessing."""
    if not isinstance(capabilities, HardwareCapabilities):
        raise TypeError("capabilities must be HardwareCapabilities")
    if not isinstance(profile, ImageModelProfile):
        raise TypeError("profile must be ImageModelProfile")
    reasons = []
    if capabilities.system_memory_bytes is None:
        reasons.append("system RAM is unknown")
    elif capabilities.system_memory_bytes < profile.minimum_system_memory_bytes:
        reasons.append("system RAM is below the profile minimum")
    if profile.minimum_available_system_memory_bytes is not None:
        if capabilities.available_system_memory_bytes is None:
            reasons.append("currently available system RAM is unknown")
        elif capabilities.available_system_memory_bytes < profile.minimum_available_system_memory_bytes:
            reasons.append("currently available system RAM is below the profile minimum")
    if capabilities.free_disk_bytes is None:
        reasons.append("free disk space is unknown")
    elif capabilities.free_disk_bytes < profile.minimum_free_disk_bytes:
        reasons.append("free disk space is below the profile minimum")

    if profile.backend.lower() != "cpu":
        matches = [item for item in capabilities.accelerators
                   if item.backend.lower() == profile.backend.lower()]
        if not matches:
            reasons.append("required {} accelerator was not detected".format(profile.backend))
        else:
            def meets_vram(accelerator):
                total_ok = (
                    profile.minimum_total_vram_bytes is None
                    or (accelerator.total_memory_bytes is not None
                        and accelerator.total_memory_bytes >= profile.minimum_total_vram_bytes)
                )
                free_ok = (
                    profile.minimum_free_vram_bytes is None
                    or (accelerator.free_memory_bytes is not None
                        and accelerator.free_memory_bytes >= profile.minimum_free_vram_bytes)
                )
                return total_ok and free_ok

            if not any(meets_vram(item) for item in matches):
                if profile.minimum_total_vram_bytes is not None and not any(
                    item.total_memory_bytes is not None
                    and item.total_memory_bytes >= profile.minimum_total_vram_bytes
                    for item in matches
                ):
                    reasons.append("accelerator total VRAM is below the profile minimum")
                if profile.minimum_free_vram_bytes is not None and not any(
                    item.free_memory_bytes is not None
                    and item.free_memory_bytes >= profile.minimum_free_vram_bytes
                    for item in matches
                ):
                    reasons.append("currently free VRAM is below the profile minimum")
                if not reasons:
                    reasons.append("no single accelerator meets all VRAM requirements")
    elif profile.minimum_total_vram_bytes is not None or profile.minimum_free_vram_bytes is not None:
        reasons.append("CPU profile cannot declare GPU memory requirements")

    compatible = not reasons
    eligible = compatible and profile.auto_select_enabled and profile.benchmark_status == "validated"
    if profile.benchmark_status != "validated":
        reasons.append("profile has not passed its hardware benchmark")
    elif not profile.auto_select_enabled:
        reasons.append("automatic selection is disabled for this profile")
    return ProfileAssessment(profile.profile_id, compatible, eligible, tuple(reasons))


def select_model_profile(capabilities, profiles):
    """Choose the highest-priority validated compatible profile, or none."""
    profiles = tuple(profiles)
    if any(not isinstance(item, ImageModelProfile) for item in profiles):
        raise TypeError("profiles must contain ImageModelProfile instances")
    if len({item.profile_id for item in profiles}) != len(profiles):
        raise ValueError("model profile IDs must be unique")
    assessments = tuple(assess_model_profile(capabilities, item) for item in profiles)
    eligible_ids = {item.profile_id for item in assessments if item.eligible_for_auto_selection}
    candidates = [item for item in profiles if item.profile_id in eligible_ids]
    selected = max(candidates, key=lambda item: item.priority).profile_id if candidates else None
    return ModelProfileSelection(selected, assessments)


__all__ = [
    "AcceleratorInfo", "HardwareCapabilities", "ImageModelProfile",
    "ProfileAssessment", "ModelProfileSelection", "detect_hardware",
    "assess_model_profile", "select_model_profile",
]
