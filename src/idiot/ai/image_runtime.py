"""Local hardware discovery and safe image-model profile selection.

Discovery is advisory, local-only, and never installs or downloads models.
"""
import csv
import ctypes
import io
import json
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
    """Privacy-preserving host inventory plus explicitly verified runtime backends."""
    operating_system: str
    os_release: str
    architecture: str
    cpu_count: int
    system_memory_bytes: Optional[int]
    free_disk_bytes: Optional[int]
    available_system_memory_bytes: Optional[int] = None
    accelerators: Tuple[AcceleratorInfo, ...] = field(default_factory=tuple)
    warnings: Tuple[str, ...] = field(default_factory=tuple)
    verified_inference_backends: Tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self):
        backends = self.verified_inference_backends
        if isinstance(backends, str):
            raise TypeError("verified_inference_backends must be an iterable of backend names")
        try:
            raw_backends = tuple(backends)
        except TypeError:
            raise TypeError("verified_inference_backends must be an iterable of backend names")
        if any(not isinstance(item, str) or not item.strip() for item in raw_backends):
            raise ValueError("verified_inference_backends must contain non-empty strings")
        normalized = tuple(sorted(set(item.strip().lower() for item in raw_backends)))
        if len(normalized) != len(raw_backends):
            raise ValueError("verified_inference_backends must contain unique backend names")
        object.__setattr__(self, "verified_inference_backends", normalized)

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
            "verified_inference_backends": list(self.verified_inference_backends),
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



def _read_cgroup_value(path):
    """Read a small cgroup control file; unreadable or malformed values are unknown."""
    try:
        with open(path, "r") as stream:
            value = stream.read(4096).strip()
        return value if value else None
    except (OSError, ValueError):
        return None


def _cgroup_member_path(proc_root, controller):
    """Return the process cgroup path for v2 (None controller) or a v1 controller."""
    try:
        with open(os.path.join(proc_root, "self", "cgroup"), "r") as stream:
            for line in stream:
                hierarchy, controllers, path = line.rstrip("\\n").split(":", 2)
                names = controllers.split(",") if controllers else []
                if controller is None and hierarchy == "0" and not controllers:
                    return path
                if controller and controller in names:
                    return path
    except (OSError, ValueError):
        return None
    return None


def _safe_cgroup_file(root, member, filename):
    """Resolve a cgroup file beneath its mount root without path traversal."""
    if not member or not member.startswith("/"):
        return None
    candidate = os.path.abspath(os.path.join(root, member.lstrip("/"), filename))
    root = os.path.abspath(root)
    if os.path.commonpath((root, candidate)) != root:
        return None
    return candidate


def _parse_cpu_set(value):
    """Count CPUs in a Linux cpuset expression such as '0-3,6'."""
    if not value:
        return None
    cpus = set()
    try:
        for part in value.split(","):
            bounds = part.split("-")
            if len(bounds) == 1:
                first = last = int(bounds[0])
            elif len(bounds) == 2:
                first, last = int(bounds[0]), int(bounds[1])
            else:
                return None
            if first < 0 or last < first or last - first > 65535:
                return None
            cpus.update(range(first, last + 1))
    except (TypeError, ValueError):
        return None
    return len(cpus) or None


def _detect_linux_cgroup_limits(proc_root="/proc", cgroup_root="/sys/fs/cgroup"):
    """Return effective cgroup memory/CPU limits when visible; never guess missing values.

    Supports the common unified cgroup-v2 mount and conventional v1 memory/cpu
    controller mounts. The returned limits are advisory and do not inspect disk quotas.
    """
    limits = {"memory_bytes": None, "available_memory_bytes": None, "cpu_count": None}
    warnings = []
    v2_member = _cgroup_member_path(proc_root, None)
    if v2_member is not None:
        memory_max = _read_cgroup_value(_safe_cgroup_file(cgroup_root, v2_member, "memory.max"))
        memory_current = _read_cgroup_value(_safe_cgroup_file(cgroup_root, v2_member, "memory.current"))
        if memory_max and memory_max != "max":
            try:
                maximum = int(memory_max)
                current = int(memory_current) if memory_current is not None else None
                if maximum > 0:
                    limits["memory_bytes"] = maximum
                    if current is not None and current >= 0:
                        limits["available_memory_bytes"] = max(0, maximum - current)
            except ValueError:
                warnings.append("Linux cgroup-v2 memory limit could not be parsed")
        cpu_max = _read_cgroup_value(_safe_cgroup_file(cgroup_root, v2_member, "cpu.max"))
        if cpu_max:
            try:
                quota, period = cpu_max.split()
                if quota != "max" and int(quota) > 0 and int(period) > 0:
                    limits["cpu_count"] = max(1, (int(quota) + int(period) - 1) // int(period))
            except (ValueError, TypeError):
                warnings.append("Linux cgroup-v2 CPU quota could not be parsed")
        cpuset = _read_cgroup_value(_safe_cgroup_file(cgroup_root, v2_member, "cpuset.cpus.effective"))
        cpuset_count = _parse_cpu_set(cpuset)
        if cpuset_count is not None:
            limits["cpu_count"] = min(limits["cpu_count"], cpuset_count) if limits["cpu_count"] else cpuset_count
        return limits, tuple(warnings)

    memory_member = _cgroup_member_path(proc_root, "memory")
    if memory_member is not None:
        memory_file = _safe_cgroup_file(os.path.join(cgroup_root, "memory"), memory_member, "memory.limit_in_bytes")
        current_file = _safe_cgroup_file(os.path.join(cgroup_root, "memory"), memory_member, "memory.usage_in_bytes")
        raw_limit = _read_cgroup_value(memory_file)
        raw_current = _read_cgroup_value(current_file)
        try:
            maximum = int(raw_limit) if raw_limit is not None else 0
            current = int(raw_current) if raw_current is not None else None
            # v1 commonly represents "unlimited" with a huge sentinel value.
            if 0 < maximum < (1 << 60):
                limits["memory_bytes"] = maximum
                if current is not None and current >= 0:
                    limits["available_memory_bytes"] = max(0, maximum - current)
        except ValueError:
            warnings.append("Linux cgroup-v1 memory limit could not be parsed")

    cpu_member = _cgroup_member_path(proc_root, "cpu")
    if cpu_member is not None:
        cpu_root = os.path.join(cgroup_root, "cpu")
        quota = _read_cgroup_value(_safe_cgroup_file(cpu_root, cpu_member, "cpu.cfs_quota_us"))
        period = _read_cgroup_value(_safe_cgroup_file(cpu_root, cpu_member, "cpu.cfs_period_us"))
        try:
            if quota is not None and period is not None and int(quota) > 0 and int(period) > 0:
                limits["cpu_count"] = max(1, (int(quota) + int(period) - 1) // int(period))
        except ValueError:
            warnings.append("Linux cgroup-v1 CPU quota could not be parsed")
        cpuset_member = _cgroup_member_path(proc_root, "cpuset")
        if cpuset_member is not None:
            cpuset_root = os.path.join(cgroup_root, "cpuset")
            cpuset = _read_cgroup_value(_safe_cgroup_file(cpuset_root, cpuset_member, "cpuset.cpus"))
            cpuset_count = _parse_cpu_set(cpuset)
            if cpuset_count is not None:
                limits["cpu_count"] = min(limits["cpu_count"], cpuset_count) if limits["cpu_count"] else cpuset_count
    return limits, tuple(warnings)


def _detect_nvidia_accelerators():
    """Detect NVIDIA GPUs when nvidia-smi is installed; never invoke a shell."""
    payload, error = _run_local_probe(
        "nvidia-smi",
        ("--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"),
    )
    if payload is None:
        return (), (error,)
    accelerators = []
    try:
        for row in csv.reader(io.StringIO(payload)):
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


def _walk_mappings(value):
    """Yield nested JSON mappings without assuming a vendor CLI schema."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            for item in _walk_mappings(child):
                yield item
    elif isinstance(value, list):
        for child in value:
            for item in _walk_mappings(child):
                yield item


def _normalized_key(value):
    return "".join(character.lower() for character in str(value) if character.isalnum())


def _first_value(mapping, keys):
    wanted = {_normalized_key(item) for item in keys}
    for key, value in mapping.items():
        if _normalized_key(key) in wanted and value not in (None, ""):
            return value
    return None


def _parse_rocm_smi_json(payload):
    """Parse only explicit byte-valued ROCm VRAM fields; unknown schemas stay unknown."""
    try:
        decoded = json.loads(payload)
    except (TypeError, ValueError):
        return ()
    found = []
    for item in _walk_mappings(decoded):
        name = _first_value(item, ("Card series", "Product Name", "GPU Name", "Name"))
        if not isinstance(name, str) or not name.strip():
            continue
        total_raw = _first_value(item, (
            "VRAM Total Memory (B)", "vram_total_bytes", "total_vram_bytes",
        ))
        used_raw = _first_value(item, (
            "VRAM Total Used Memory (B)", "vram_used_bytes", "used_vram_bytes",
        ))
        try:
            total = int(str(total_raw).replace(",", "")) if total_raw is not None else None
            used = int(str(used_raw).replace(",", "")) if used_raw is not None else None
        except (TypeError, ValueError):
            total, used = None, None
        free = total - used if total is not None and used is not None and 0 <= used <= total else None
        if total is not None and total <= 0:
            total, free = None, None
        found.append(AcceleratorInfo(
            name=name.strip()[:160], vendor="AMD", backend="rocm",
            total_memory_bytes=total, free_memory_bytes=free,
        ))
    return tuple(found)


def _parse_intel_xpu_json(payload):
    """Parse Intel XPU-SMI discovery names without guessing memory units."""
    try:
        decoded = json.loads(payload)
    except (TypeError, ValueError):
        return ()
    found = []
    seen = set()
    for item in _walk_mappings(decoded):
        name = _first_value(item, ("device_name", "device name", "product_name", "product name"))
        if not isinstance(name, str) or not name.strip():
            continue
        key = name.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        found.append(AcceleratorInfo(
            name=name.strip()[:160], vendor="Intel", backend="xpu",
        ))
    return tuple(found)


def _parse_macos_displays_json(payload):
    """Identify display GPUs on macOS; do not mistake unified memory for VRAM."""
    try:
        decoded = json.loads(payload)
    except (TypeError, ValueError):
        return ()
    found = []
    seen = set()
    for item in _walk_mappings(decoded):
        name = _first_value(item, ("sppci_model", "spdisplays_device-id", "chipset_model"))
        if not isinstance(name, str) or not name.strip():
            continue
        key = name.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        vendor_text = str(_first_value(item, ("sppci_vendor", "spdisplays_vendor")) or "").lower()
        if "nvidia" in vendor_text or "nvidia" in key:
            vendor = "NVIDIA"
        elif "amd" in vendor_text or "radeon" in key:
            vendor = "AMD"
        elif "intel" in vendor_text or "intel" in key:
            vendor = "Intel"
        elif "apple" in vendor_text or key.startswith("apple m") or key.startswith("apple "):
            vendor = "Apple"
        else:
            vendor = "Unknown"
        found.append(AcceleratorInfo(
            name=name.strip()[:160], vendor=vendor, backend="metal",
        ))
    return tuple(found)


def _run_local_probe(command, args, timeout=3):
    """Run a fixed local hardware probe with no shell and bounded wait time."""
    executable = shutil.which(command)
    if not executable:
        return None, "{} was not found".format(command)
    try:
        result = subprocess.run(
            [executable] + list(args), stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, universal_newlines=True,
            timeout=timeout, check=False, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None, "{} query failed or timed out".format(command)
    if result.returncode != 0:
        return None, "{} query returned an error".format(command)
    if not isinstance(result.stdout, str) or len(result.stdout) > 1024 * 1024:
        return None, "{} query returned invalid or oversized output".format(command)
    return result.stdout, None



def _parse_windows_video_json(payload):
    """Identify Windows display adapters; WMI memory values are deliberately ignored."""
    try:
        decoded = json.loads(payload)
    except (TypeError, ValueError):
        return ()
    rows = decoded if isinstance(decoded, list) else [decoded]
    found = []
    seen = set()
    for item in rows:
        if not isinstance(item, dict):
            continue
        name = _first_value(item, ("Name", "Caption"))
        compatibility = str(_first_value(item, ("AdapterCompatibility", "Manufacturer")) or "")
        if not isinstance(name, str) or not name.strip():
            continue
        identity = (compatibility + " " + name).lower()
        if "microsoft basic" in identity or "remote display" in identity or "virtual" in identity:
            continue
        if "nvidia" in identity:
            vendor = "NVIDIA"
        elif "advanced micro devices" in identity or "amd" in identity or "radeon" in identity:
            vendor = "AMD"
        elif "intel" in identity:
            vendor = "Intel"
        else:
            vendor = "Unknown"
        key = (vendor, name.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        found.append(AcceleratorInfo(
            name=name.strip()[:160], vendor=vendor, backend="windows-gpu",
        ))
    return tuple(found)


def _detect_windows_accelerators():
    """Use a fixed PowerShell WMI query for inventory when vendor tools are absent."""
    executable = shutil.which("powershell") or shutil.which("powershell.exe")
    if not executable:
        return (), ("Windows display inventory unavailable: PowerShell was not found",)
    script = (
        "Get-CimInstance Win32_VideoController | "
        "Select-Object Name,AdapterCompatibility | ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(
            [executable, "-NoProfile", "-NonInteractive", "-Command", script],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            universal_newlines=True, timeout=4, check=False, shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return (), ("Windows display inventory query failed or timed out",)
    if result.returncode != 0:
        return (), ("Windows display inventory query returned an error",)
    if not isinstance(result.stdout, str) or len(result.stdout) > 1024 * 1024:
        return (), ("Windows display inventory returned invalid or oversized output",)
    detected = _parse_windows_video_json(result.stdout)
    if not detected:
        return (), ("Windows display inventory returned no recognized adapters",)
    return detected, ()


def _detect_vendor_accelerators():
    """Best-effort AMD, Intel and Apple GPU inventory; memory is never inferred."""
    accelerators = []
    warnings = []

    payload, error = _run_local_probe(
        "rocm-smi", ("--showproductname", "--showmeminfo", "vram", "--json")
    )
    if payload is not None:
        detected = _parse_rocm_smi_json(payload)
        accelerators.extend(detected)
        if not detected:
            warnings.append("ROCm GPU details were returned in an unrecognized format")
    elif error and "was not found" not in error:
        warnings.append(error)

    payload, error = _run_local_probe("xpu-smi", ("discovery", "-j"))
    if payload is not None:
        detected = _parse_intel_xpu_json(payload)
        accelerators.extend(detected)
        if not detected:
            warnings.append("Intel XPU-SMI returned an unrecognized discovery format")
    elif error and "was not found" not in error:
        warnings.append(error)

    if sys.platform == "darwin":
        payload, error = _run_local_probe("system_profiler", ("SPDisplaysDataType", "-json"), timeout=5)
        if payload is not None:
            detected = _parse_macos_displays_json(payload)
            accelerators.extend(detected)
            if not detected:
                warnings.append("macOS display inventory did not identify a GPU model")
        elif error:
            warnings.append(error)

    unique = []
    seen = set()
    for item in accelerators:
        key = (item.vendor, item.backend, item.name.lower())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return tuple(unique), tuple(warnings)


def detect_hardware(data_path=None):
    """Inspect the current process host locally; data_path selects the disk volume.

    This inventory does not verify that CUDA, ROCm, XPU, Metal, or another
    inference runtime is installed or usable. Supply verified backend names
    separately when constructing HardwareCapabilities for profile assessment.
    """
    warnings = []
    memory = _system_memory_bytes()
    available_memory = _available_system_memory_bytes()
    cpu_count = os.cpu_count() or 1
    if sys.platform.startswith("linux"):
        cgroup_limits, cgroup_warnings = _detect_linux_cgroup_limits()
        warnings.extend(cgroup_warnings)
        if cgroup_limits["memory_bytes"] is not None:
            memory = min(memory, cgroup_limits["memory_bytes"]) if memory is not None else cgroup_limits["memory_bytes"]
        if cgroup_limits["available_memory_bytes"] is not None:
            available_memory = min(available_memory, cgroup_limits["available_memory_bytes"]) if available_memory is not None else cgroup_limits["available_memory_bytes"]
        if cgroup_limits["cpu_count"] is not None:
            cpu_count = min(cpu_count, cgroup_limits["cpu_count"])
    if memory is None:
        warnings.append("System RAM could not be determined on this platform")
    disk_free = None
    try:
        disk_free = int(shutil.disk_usage(os.path.abspath(data_path or os.getcwd())).free)
    except (OSError, ValueError):
        warnings.append("Free disk space could not be determined for the selected data path")
    nvidia_accelerators, accelerator_warnings = _detect_nvidia_accelerators()
    vendor_accelerators, vendor_warnings = _detect_vendor_accelerators()
    windows_accelerators, windows_warnings = ((), ())
    if os.name == "nt":
        windows_accelerators, windows_warnings = _detect_windows_accelerators()
    accelerators = []
    seen_accelerators = set()
    for item in tuple(nvidia_accelerators) + tuple(vendor_accelerators) + tuple(windows_accelerators):
        key = (item.vendor, item.name.lower())
        if key not in seen_accelerators:
            seen_accelerators.add(key)
            accelerators.append(item)
    warnings.extend(
        warning for warning in accelerator_warnings
        if not ((vendor_accelerators or windows_accelerators) and "nvidia-smi was not found" in warning)
    )
    warnings.extend(vendor_warnings)
    warnings.extend(windows_warnings)
    return HardwareCapabilities(
        operating_system=platform.system() or "unknown",
        os_release=platform.release() or "unknown",
        architecture=platform.machine() or "unknown",
        cpu_count=cpu_count,
        system_memory_bytes=memory,
        free_disk_bytes=disk_free,
        available_system_memory_bytes=available_memory,
        accelerators=accelerators,
        warnings=tuple(warnings),
    )


def assess_model_profile(capabilities, profile):
    """Evaluate host resources and explicitly verified inference backends.

    Accelerator inventory labels alone never prove that an inference runtime
    is installed, initialized, or usable.
    """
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

    backend = profile.backend.lower()
    if backend not in capabilities.verified_inference_backends:
        reasons.append("required inference backend has not been verified by the host")
    if backend == "windows-gpu":
        reasons.append("Windows display inventory is not an executable inference backend")
    elif backend != "cpu":
        matches = [item for item in capabilities.accelerators
                   if item.backend.lower() == backend]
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
    "assess_model_profile", "select_model_profile", "_parse_rocm_smi_json",
    "_parse_intel_xpu_json", "_parse_macos_displays_json", "_parse_windows_video_json",
    "_detect_linux_cgroup_limits", "_parse_cpu_set",
]