"""Install the tested Windows FASHN runtime for older NVIDIA cards."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


def run(*command):
    subprocess.run(list(map(str, command)), check=True)


def main():
    if os.name != "nt":
        raise SystemExit(
            "This installer targets Windows. Use the manual runtime instructions on other platforms."
        )
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    python = root / ".venv-ai/Scripts/python.exe"
    if not python.is_file():
        uv = shutil.which("uv")
        if not uv:
            bootstrap = root / ".venv-setup"
            run(sys.executable, "-m", "venv", bootstrap)
            run(bootstrap / "Scripts/python.exe", "-m", "pip", "install", "uv")
            uv = bootstrap / "Scripts/uv.exe"
        run(uv, "python", "install", "3.11")
        run(uv, "venv", "--seed", "--python", "3.11", root / ".venv-ai")
    check = subprocess.run(
        [
            str(python),
            "-c",
            "import fashionlab,torch,torchvision,fashn_vton,fashn_human_parser,onnxruntime,fastapi,uvicorn",
        ],
        capture_output=True,
    )
    if check.returncode:
        if shutil.disk_usage(root).free < 20 * 1024**3:
            raise SystemExit(
                "A fresh Windows AI runtime needs at least 20 GiB free for installation and model caches."
            )
        print(
            "Installing the tested CUDA 11.8 runtime. Several gigabytes will be downloaded.",
            flush=True,
        )
        run(
            python,
            "-m",
            "pip",
            "install",
            "torch==2.7.1",
            "torchvision==0.22.1",
            "--index-url",
            "https://download.pytorch.org/whl/cu118",
        )
        run(
            python,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "fashn-vton @ https://github.com/fashn-AI/fashn-vton-1.5/archive/7c0f10af3f91ad4048fe9729c470a13ef905d25a.zip",
            "fashn-human-parser==0.1.1",
        )
        run(
            python,
            "-m",
            "pip",
            "install",
            "pillow>=11,<13",
            "PyYAML",
            "numpy<3",
            "safetensors",
            "huggingface-hub",
            "opencv-python",
            "tqdm",
            "einops",
            "onnxruntime",
            "matplotlib",
            "transformers>=4.57,<5",
        )
        run(python, "-m", "pip", "install", "-e", ".[server]")
    print(
        "Checking try-on weights. Missing assets are downloaded into your FashionLab cache.",
        flush=True,
    )
    run(
        python,
        "-c",
        "from fashionlab import FashionLab; p=FashionLab(discover_local_plugins=False).models.get('fashn-vton-1.5'); print(p.weight_status() if p.weight_status().ready else p.download_weights())",
    )
    # This matches the upstream CPU-ONNX installation option. The main model
    # still uses CUDA; pose detection runs on CPU to avoid another GPU runtime.
    run(
        python,
        "-c",
        "import torch; print('CUDA available:',torch.cuda.is_available()); from fashn_human_parser import FashnHumanParser; FashnHumanParser(device='cpu'); print('Human-parser cache ready')",
    )
    print(
        "Setup complete. FASHN uses automatic precision and one Fast result by default.", flush=True
    )


if __name__ == "__main__":
    main()
