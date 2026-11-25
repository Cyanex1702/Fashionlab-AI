"""Cross-platform hardware detection without mandatory ML/runtime dependencies."""

from __future__ import annotations

import ctypes
import importlib
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

from fashionlab.hardware.profile import (
    AccelerationBackend,
    CPUInfo,
    GPUDevice,
    HardwareProfile,
    MemoryInfo,
    Precision,
    RuntimeInfo,
    StorageInfo,
)

_GIB = 1024**3


def _bytes_to_gib(value: int | float) -> float:
    return round(float(value) / _GIB, 2)


def _run_command(command: list[str]) -> str | None:
    """Run a read-only system probe and return text when available."""

    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=2,
        )
    except (FileNotFoundError, PermissionError, subprocess.SubprocessError, OSError):
        return None
    output = completed.stdout.strip()
    return output or None


def _linux_cpu_model() -> str | None:
    path = Path("/proc/cpuinfo")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    preferred_keys = ("model name", "hardware", "processor")
    lines = [line for line in text.splitlines() if ":" in line]
    for preferred in preferred_keys:
        for line in lines:
            key, value = line.split(":", 1)
            if key.strip().lower() != preferred:
                continue
            resolved = value.strip()
            if resolved and not resolved.isdigit():
                return resolved
    return None


def _cpu_model() -> str:
    model = platform.processor().strip()
    if model and not model.isdigit() and model.lower() not in {"unknown", "processor"}:
        return model
    if sys.platform.startswith("linux"):
        linux_model = _linux_cpu_model()
        if linux_model:
            return linux_model
    if sys.platform == "darwin":
        value = _run_command(["sysctl", "-n", "machdep.cpu.brand_string"])
        if value:
            return value
    return platform.machine() or "Unknown CPU"


def _linux_physical_cores() -> int | None:
    path = Path("/proc/cpuinfo")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    physical_pairs: set[tuple[str, str]] = set()
    block: dict[str, str] = {}
    for line in [*text.splitlines(), ""]:
        if not line.strip():
            physical_id = block.get("physical id")
            core_id = block.get("core id")
            if physical_id is not None and core_id is not None:
                physical_pairs.add((physical_id, core_id))
            block = {}
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            block[key.strip().lower()] = value.strip()
    return len(physical_pairs) or None


def _physical_cores() -> int | None:
    if sys.platform.startswith("linux"):
        return _linux_physical_cores()
    if sys.platform == "darwin":
        value = _run_command(["sysctl", "-n", "hw.physicalcpu"])
        if value and value.isdigit():
            return int(value)
    return None


def detect_cpu() -> CPUInfo:
    """Detect CPU model and topology using OS-native information."""

    logical = os.cpu_count() or 1
    return CPUInfo(
        model=_cpu_model(),
        physical_cores=_physical_cores(),
        logical_threads=logical,
        architecture=platform.machine() or "unknown",
    )


def _linux_memory() -> MemoryInfo | None:
    path = Path("/proc/meminfo")
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    values: dict[str, int] = {}
    for line in lines:
        if ":" not in line:
            continue
        key, remainder = line.split(":", 1)
        token = remainder.strip().split()[0] if remainder.strip() else ""
        if token.isdigit():
            values[key] = int(token) * 1024
    total = values.get("MemTotal")
    available = values.get("MemAvailable")
    if total is None:
        return None
    return MemoryInfo(
        total_gb=_bytes_to_gib(total),
        available_gb=_bytes_to_gib(available) if available is not None else None,
    )


def _windows_memory() -> MemoryInfo | None:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatus()
    status.dwLength = ctypes.sizeof(status)
    try:
        success = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    except (AttributeError, OSError):
        return None
    if not success:
        return None
    return MemoryInfo(
        total_gb=_bytes_to_gib(status.ullTotalPhys),
        available_gb=_bytes_to_gib(status.ullAvailPhys),
    )


def _sysconf_memory() -> MemoryInfo | None:
    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        total_pages = os.sysconf("SC_PHYS_PAGES")
        available_pages = os.sysconf("SC_AVPHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        return None
    return MemoryInfo(
        total_gb=_bytes_to_gib(page_size * total_pages),
        available_gb=_bytes_to_gib(page_size * available_pages),
    )


def detect_memory() -> MemoryInfo:
    """Detect total and currently available system memory."""

    detected: MemoryInfo | None = None
    if sys.platform.startswith("linux"):
        detected = _linux_memory()
    elif sys.platform == "win32":
        detected = _windows_memory()
    if detected is None:
        detected = _sysconf_memory()
    return detected or MemoryInfo(total_gb=None, available_gb=None)


def detect_storage(path: Path) -> StorageInfo:
    """Detect capacity of the filesystem that will contain the model cache."""

    probe = path.expanduser()
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    usage = shutil.disk_usage(probe)
    return StorageInfo(
        path=str(path.expanduser()),
        total_gb=_bytes_to_gib(usage.total),
        free_gb=_bytes_to_gib(usage.free),
    )


def _optional_torch() -> ModuleType | None:
    try:
        return importlib.import_module("torch")
    except (ImportError, OSError):
        return None


def _torch_version_value(torch_module: ModuleType, name: str) -> str | None:
    version_namespace = getattr(torch_module, "version", None)
    value = getattr(version_namespace, name, None)
    return str(value) if value else None


def _cuda_precisions(torch_module: ModuleType, major: int | None) -> tuple[Precision, ...]:
    precisions = [Precision.FP32, Precision.FP16]
    cuda = getattr(torch_module, "cuda", None)
    bf16_probe = getattr(cuda, "is_bf16_supported", None)
    try:
        if major is not None and major >= 8 and callable(bf16_probe) and bool(bf16_probe()):
            precisions.append(Precision.BF16)
    except (RuntimeError, AssertionError):
        pass
    if major is not None and major >= 8:
        precisions.append(Precision.TF32)
    return tuple(precisions)


def _torch_cuda_devices(torch_module: ModuleType) -> list[GPUDevice]:
    cuda = getattr(torch_module, "cuda", None)
    is_available = getattr(cuda, "is_available", None)
    try:
        if not callable(is_available) or not bool(is_available()):
            return []
    except (RuntimeError, AssertionError):
        return []

    rocm = _torch_version_value(torch_module, "hip") is not None
    backend = AccelerationBackend.ROCM if rocm else AccelerationBackend.CUDA
    devices: list[GPUDevice] = []
    try:
        count = int(cuda.device_count())
    except (AttributeError, RuntimeError, AssertionError, TypeError, ValueError):
        return []
    for index in range(count):
        try:
            properties = cuda.get_device_properties(index)
            name = str(getattr(properties, "name", f"GPU {index}"))
            total_memory = getattr(properties, "total_memory", None)
            major = getattr(properties, "major", None)
            minor = getattr(properties, "minor", None)
            capability = (
                f"{major}.{minor}" if isinstance(major, int) and isinstance(minor, int) else None
            )
            precisions = _cuda_precisions(torch_module, major if isinstance(major, int) else None)
            devices.append(
                GPUDevice(
                    backend=backend,
                    index=index,
                    name=name,
                    manufacturer="AMD" if backend == AccelerationBackend.ROCM else "NVIDIA",
                    total_memory_gb=(
                        _bytes_to_gib(total_memory) if isinstance(total_memory, int) else None
                    ),
                    compute_capability=capability,
                    supported_precisions=precisions,
                    runtime_available=True,
                )
            )
        except (AttributeError, RuntimeError, AssertionError, TypeError, ValueError):
            continue
    return devices


def _torch_xpu_devices(torch_module: ModuleType) -> list[GPUDevice]:
    xpu = getattr(torch_module, "xpu", None)
    if xpu is None:
        return []
    try:
        if not bool(xpu.is_available()):
            return []
        count = int(xpu.device_count())
    except (AttributeError, RuntimeError, AssertionError, TypeError, ValueError):
        return []

    devices: list[GPUDevice] = []
    for index in range(count):
        try:
            properties = xpu.get_device_properties(index)
            name = str(getattr(properties, "name", f"Intel XPU {index}"))
            total_memory = getattr(properties, "total_memory", None)
            devices.append(
                GPUDevice(
                    backend=AccelerationBackend.XPU,
                    index=index,
                    name=name,
                    manufacturer="Intel",
                    total_memory_gb=(
                        _bytes_to_gib(total_memory) if isinstance(total_memory, int) else None
                    ),
                    compute_capability=None,
                    supported_precisions=(Precision.FP32, Precision.FP16, Precision.BF16),
                    runtime_available=True,
                )
            )
        except (AttributeError, RuntimeError, AssertionError, TypeError, ValueError):
            continue
    return devices


def _torch_mps_device(torch_module: ModuleType) -> list[GPUDevice]:
    backends = getattr(torch_module, "backends", None)
    mps = getattr(backends, "mps", None)
    try:
        available = bool(mps is not None and mps.is_available())
    except (AttributeError, RuntimeError, AssertionError):
        available = False
    if not available:
        return []
    return [
        GPUDevice(
            backend=AccelerationBackend.MPS,
            index=0,
            name="Apple Metal Performance Shaders",
            manufacturer="Apple",
            total_memory_gb=None,
            compute_capability=None,
            supported_precisions=(Precision.FP32, Precision.FP16),
            runtime_available=True,
        )
    ]


def _nvidia_smi_devices() -> list[GPUDevice]:
    output = _run_command(
        [
            "nvidia-smi",
            "--query-gpu=index,name,memory.total,compute_cap",
            "--format=csv,noheader,nounits",
        ]
    )
    if output is None:
        return []
    devices: list[GPUDevice] = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 4:
            continue
        try:
            index = int(parts[0])
            memory_gb = round(float(parts[2]) / 1024, 2)
        except ValueError:
            continue
        capability = parts[3] or None
        major: int | None = None
        if capability:
            try:
                major = int(capability.split(".", 1)[0])
            except ValueError:
                major = None
        precisions = [Precision.FP32, Precision.FP16]
        if major is not None and major >= 8:
            precisions.extend((Precision.BF16, Precision.TF32))
        devices.append(
            GPUDevice(
                backend=AccelerationBackend.CUDA,
                index=index,
                name=parts[1],
                manufacturer="NVIDIA",
                total_memory_gb=memory_gb,
                compute_capability=capability,
                supported_precisions=tuple(precisions),
                runtime_available=False,
            )
        )
    return devices


def detect_accelerators(torch_module: ModuleType | None = None) -> tuple[GPUDevice, ...]:
    """Detect CUDA/ROCm, XPU and MPS accelerators without requiring PyTorch."""

    torch_runtime = _optional_torch() if torch_module is None else torch_module
    devices: list[GPUDevice] = []
    if torch_runtime is not None:
        devices.extend(_torch_cuda_devices(torch_runtime))
        devices.extend(_torch_xpu_devices(torch_runtime))
        devices.extend(_torch_mps_device(torch_runtime))
    if not any(device.backend == AccelerationBackend.CUDA for device in devices):
        devices.extend(_nvidia_smi_devices())
    return tuple(devices)


def _runtime_info(torch_module: ModuleType | None) -> RuntimeInfo:
    pytorch = str(getattr(torch_module, "__version__", "")) or None if torch_module else None
    return RuntimeInfo(
        os=platform.system() or "Unknown",
        os_version=platform.release() or platform.version(),
        python=platform.python_version(),
        pytorch=pytorch,
        cuda_runtime=_torch_version_value(torch_module, "cuda") if torch_module else None,
        rocm_runtime=_torch_version_value(torch_module, "hip") if torch_module else None,
    )


def _preferred_backend(devices: tuple[GPUDevice, ...]) -> AccelerationBackend:
    order = (
        AccelerationBackend.CUDA,
        AccelerationBackend.ROCM,
        AccelerationBackend.XPU,
        AccelerationBackend.MPS,
    )
    for backend in order:
        if any(device.backend == backend and device.runtime_available for device in devices):
            return backend
    return AccelerationBackend.CPU


def detect_hardware(cache_dir: Path) -> HardwareProfile:
    """Build a full FashionLab hardware profile for the current machine."""

    torch_module = _optional_torch()
    accelerators = detect_accelerators(torch_module)
    memory = detect_memory()
    storage = detect_storage(cache_dir)
    warnings: list[str] = []
    if memory.total_gb is None:
        warnings.append("System RAM could not be determined on this platform.")
    if not accelerators:
        warnings.append(
            "No supported GPU accelerator was detected; AI inference will fall back to CPU."
        )
    elif not any(device.runtime_available for device in accelerators):
        warnings.append(
            "GPU hardware was detected, but no compatible accelerator runtime is currently "
            "available."
        )
    if storage.free_gb < 20:
        warnings.append("Less than 20 GiB is free on the FashionLab cache filesystem.")

    return HardwareProfile(
        cpu=detect_cpu(),
        memory=memory,
        storage=storage,
        runtime=_runtime_info(torch_module),
        accelerators=accelerators,
        preferred_backend=_preferred_backend(accelerators),
        warnings=tuple(warnings),
    )
