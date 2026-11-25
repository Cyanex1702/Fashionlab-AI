"""Compatibility bridge for the pinned official FASHN runtime on older GPUs."""

from contextvars import ContextVar
from pathlib import Path
from threading import Lock

_query_chunk = ContextVar("fashionlab_attention_query_chunk", default=0)
_install_lock = Lock()


def install_bounded_attention(torch, model_module):
    """Limit temporary attention matrices without changing the softmax keys."""
    with _install_lock:
        if getattr(model_module, "_fashionlab_bounded_attention", False):
            return
        original = model_module._attn_processor

        def attention(q, k, v):
            chunk = _query_chunk.get()
            if chunk and q.shape[-2] > chunk:
                return torch.cat([original(part, k, v) for part in q.split(chunk, dim=-2)], dim=-2)
            return original(q, k, v)

        model_module._attn_processor = attention
        model_module._fashionlab_bounded_attention = True


def compatible_pipeline():
    import torch
    from fashn_vton import TryOnPipeline, tryon_mmdit
    from fashn_vton.tryon_mmdit import TryOnModel
    from fashn_vton.utils import load_checkpoint

    install_bounded_attention(torch, tryon_mmdit)

    class CompatibleTryOnPipeline(TryOnPipeline):
        def _setup_pose_model(self):
            import onnxruntime
            from fashn_vton.dwpose import DWposeDetector

            providers = onnxruntime.get_available_providers()
            cuda_pose = self.device.type == "cuda" and "CUDAExecutionProvider" in providers
            pose_device = f"cuda:{self.device.index or 0}" if cuda_pose else "cpu"
            self.pose_model = DWposeDetector(
                checkpoints_dir=str(Path(self.weights_dir) / "dwpose"), device=pose_device
            )
            self.logger.info("DWPose device: %s", pose_device)

        def __call__(self, *args, **kwargs):
            older_gpu = (
                self.device.type == "cuda" and torch.cuda.get_device_capability(self.device)[0] < 8
            )
            token = _query_chunk.set(256 if older_gpu else 0)
            try:
                return super().__call__(*args, **kwargs)
            finally:
                _query_chunk.reset(token)

        def _setup_tryon_model(self):
            # PyTorch may report emulated BF16 support on pre-Ampere hardware.
            # FASHN requires a hardware-native dtype for a practical GPU run.
            native_bf16 = (
                self.device.type == "cuda" and torch.cuda.get_device_capability(self.device)[0] >= 8
            )
            self.inference_dtype = torch.bfloat16 if native_bf16 else torch.float32
            self.logger.info("FashionLab inference dtype: %s", self.inference_dtype)
            self.tryon_model = TryOnModel()
            # CPU staging avoids direct GPU-storage loading incompatibilities on
            # Windows and avoids keeping an extra checkpoint copy in VRAM.
            state = load_checkpoint(str(Path(self.weights_dir) / "model.safetensors"), device="cpu")
            self.tryon_model.load_state_dict(state, assign=True)
            del state
            self.tryon_model.to(self.device, dtype=self.inference_dtype).eval()

    return CompatibleTryOnPipeline
