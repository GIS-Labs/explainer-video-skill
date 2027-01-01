#!/usr/bin/env python3
"""Install local CosyVoice (Fun-CosyVoice3-0.5B) for explainer-video.

    python setup_cosyvoice.py [--home DIR] [--model Fun-CosyVoice3-0.5B-2512] [--cuda cu128]

What it does (idempotent, re-run to resume):
  1. git clone FunAudioLLM/CosyVoice (+ Matcha-TTS submodule) into <home>/cosyvoice
  2. uv venv with Python 3.10 at <home>/cosyvoice/.venv
  3. PyTorch from the CUDA wheel index (default cu128: required by RTX 50-series / Blackwell),
     then the inference-only dependencies (no training, web UI, TensorRT or DeepSpeed)
  4. download the model from ModelScope into <home>/cosyvoice/pretrained_models
  5. prefetch the Whisper "medium" model used to time the captions
  6. smoke test: one sentence -> <home>/cosyvoice/smoke.wav
  7. check the reference voices (assets/voices); download any that are missing

Needs: git, uv (https://docs.astral.sh/uv/), an NVIDIA GPU with ~8 GB free VRAM (runs on CPU too, slowly),
about 12 GB of disk. Default <home> is ~/.cache/explainer-video (override: EV_COSYVOICE_HOME).
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEPS = [
    "conformer==0.3.2", "diffusers==0.29.0", "hydra-core==1.3.2", "HyperPyYAML==1.2.3", "inflect==7.3.1",
    "librosa==0.10.2", "lightning==2.2.4", "matplotlib", "modelscope==1.20.0", "networkx", "numpy==1.26.4",
    "omegaconf==2.3.0", "onnx==1.16.0", "onnxruntime==1.18.0", "protobuf==4.25", "pyworld",
    "pyarrow", "pydantic==2.7.0", "rich", "soundfile==0.12.1", "transformers==4.51.3", "x-transformers==2.11.24",
    "wetext==0.0.4", "gdown", "wget",
]
# torchaudio 2.9+ dropped the soundfile backend CosyVoice uses (needs torchcodec instead): stay on 2.8.
# 2.8 cu128 wheels support RTX 50-series (Blackwell, sm_120).
TORCH = ["torch==2.8.0", "torchaudio==2.8.0"]


def run(cmd, **kw):
    print("$ " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.environ.get("EV_COSYVOICE_HOME", str(Path.home() / ".cache" / "explainer-video")))
    ap.add_argument("--model", default="Fun-CosyVoice3-0.5B-2512")
    ap.add_argument("--cuda", default="cu128", help="PyTorch wheel index: cu128 (RTX 50/40/30), cu126, cpu")
    a = ap.parse_args()

    home = Path(a.home).expanduser()
    repo = home / "cosyvoice"
    home.mkdir(parents=True, exist_ok=True)
    if not shutil.which("uv"):
        sys.exit("uv not found: install it first (https://docs.astral.sh/uv/getting-started/installation/)")

    if not (repo / "cosyvoice").exists():
        run(["git", "clone", "--recursive", "--depth", "1", "https://github.com/FunAudioLLM/CosyVoice.git", repo])
    py = repo / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        run(["uv", "venv", "--python", "3.10", repo / ".venv"])
    idx = f"https://download.pytorch.org/whl/{a.cuda}"
    run(["uv", "pip", "install", "--python", py, *TORCH, "--index-url", idx])
    run(["uv", "pip", "install", "--python", py, "setuptools<70", "wheel", *DEPS])
    # openai-whisper's sdist needs pkg_resources at build time
    run(["uv", "pip", "install", "--python", py, "--no-build-isolation", "openai-whisper==20250625", "zhconv==1.4.3"])

    short = a.model.replace("-2512", "")
    mdir = repo / "pretrained_models" / short
    if not (mdir / "cosyvoice3.yaml").exists() and not (mdir / "cosyvoice2.yaml").exists():
        org = "FunAudioLLM" if a.model.startswith("Fun-") else "iic"
        run([py, "-c", f"from modelscope import snapshot_download; snapshot_download('{org}/{a.model}', local_dir=r'{mdir}')"])
    run([py, "-c", "import whisper; whisper.load_model('medium', device='cpu')"])
    run([py, "-c", "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"])

    smoke = (
        "import sys; sys.path[:0]=['.', 'third_party/Matcha-TTS']\n"
        "from cosyvoice.cli.cosyvoice import AutoModel\nimport torch, torchaudio\n"
        f"m=AutoModel(model_dir=r'{mdir}')\n"
        "g=m.inference_zero_shot('你好，这是一段测试语音。','You are a helpful assistant.<|endofprompt|>希望你以后能够做的比我还好呦。','asset/zero_shot_prompt.wav',stream=False)\n"
        "torchaudio.save('smoke.wav', torch.cat([j['tts_speech'] for j in g],1), m.sample_rate); print('smoke ok')\n"
    )
    run([py, "-c", smoke], cwd=repo)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import voices
    res = voices.ensure_all()
    bad = [str(r) for r in res.values() if not isinstance(r, Path)]
    print(f"voices: {len(res) - len(bad)}/{len(res)} reference voices ok")
    for b in bad:
        print(b)
    print(f"\n✓ CosyVoice ready at {repo}\n  model: {mdir}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
