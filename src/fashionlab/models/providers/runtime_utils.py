import importlib
import sys
from pathlib import Path

from fashionlab.core.exceptions import ModelLoadError


def create_generator(device, seed):
    return importlib.import_module("torch").Generator(device=device).manual_seed(seed)


def resolve_cuda_device(requested, name):
    torch = importlib.import_module("torch")
    if requested not in {"auto", "cuda"} and not requested.startswith("cuda:"):
        raise ModelLoadError(f"{name} requires CUDA")
    if not torch.cuda.is_available():
        raise ModelLoadError(f"{name} requires a compatible CUDA runtime")
    return "cuda" if requested == "auto" else requested


def resolve_torch_dtype(precision):
    torch = importlib.import_module("torch")
    precision = (
        ("bf16" if torch.cuda.is_bf16_supported() else "fp32") if precision == "auto" else precision
    )
    if precision == "bf16" and not torch.cuda.is_bf16_supported():
        raise ModelLoadError("This GPU does not support BF16; choose FP32")
    return {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}[
        precision
    ], precision


def import_runtime_module(runtime_dir, module_name):
    root = Path(runtime_dir).resolve()
    for name in [module_name.split(".")[0], module_name]:
        existing = sys.modules.get(name)
        if (
            existing
            and getattr(existing, "__file__", None)
            and not Path(existing.__file__).resolve().is_relative_to(root)
        ):
            raise ModelLoadError("Conflicting runtime module already loaded; restart the API")
    sys.path.insert(0, str(root))
    try:
        return importlib.import_module(module_name)
    finally:
        sys.path.remove(str(root))
