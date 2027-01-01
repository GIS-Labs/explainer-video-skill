#!/usr/bin/env python3
"""Install local IndexTTS-2.5 (bilibili, index-tts) for explainer-video.

    python setup_indextts.py [--home DIR] [--model IndexTTS-2.5|IndexTTS-2]

What it does (idempotent, re-run to resume):
  1. git clone index-tts/index-tts into <home>/indextts (no Git LFS needed)
  2. `uv sync` - the project pins PyTorch 2.8 from the CUDA 12.8 index, which RTX 50-series
     (Blackwell) needs; uv also installs the right Python (3.10/3.11) into <home>/indextts/.venv
  3. openai-whisper into the same venv (captions are timed by listening to the result)
  4. download the model from Hugging Face into <home>/indextts/checkpoints (about 5 GB)
  5. smoke test: one sentence with an AISHELL-3 reference voice (downloaded if missing)

Needs: git, uv (https://docs.astral.sh/uv/), an NVIDIA GPU (about 8-10 GB VRAM in bf16), ~12 GB disk.
Default <home> is ~/.cache/explainer-video (override: EV_INDEXTTS_HOME).
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(cmd, **kw):
    print("$ " + " ".join(str(c) for c in cmd), flush=True)
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=os.environ.get("EV_INDEXTTS_HOME", str(Path.home() / ".cache" / "explainer-video")))
    ap.add_argument("--model", default="IndexTTS-2.5", choices=["IndexTTS-2.5", "IndexTTS-2"])
    a = ap.parse_args()
    if not shutil.which("uv"):
        sys.exit("uv not found: install it first (https://docs.astral.sh/uv/getting-started/installation/)")
    home = Path(a.home).expanduser()
    repo = home / "indextts"
    home.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE="1")
    if not (repo / "indextts").exists():
        run(["git", "clone", "--depth", "1", "https://github.com/index-tts/index-tts.git", repo], env=env)
    run(["uv", "sync"], cwd=repo)
    py = repo / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(["uv", "pip", "install", "--python", py, "setuptools<70", "wheel"])
    run(["uv", "pip", "install", "--python", py, "--no-build-isolation", "openai-whisper==20250625", "zhconv==1.4.3"])
    mdir = repo / ("checkpoints" if a.model == "IndexTTS-2.5" else "checkpoints_2")
    if not (mdir / "config.yaml").exists():
        run([py, "-c", f"from huggingface_hub import snapshot_download; snapshot_download('IndexTeam/{a.model}', local_dir=r'{mdir}')"])
    run([py, "-c", "import whisper; whisper.load_model('medium', device='cpu')"])
    run([py, "-c", "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"])
    sys.path.insert(0, str(HERE))
    import voices
    try:
        ref = voices.ensure("soft-female")  # downloaded when the skill copy has no .wav files
    except voices.VoiceError as e:
        sys.exit(str(e))
    v25 = a.model == "IndexTTS-2.5"
    smoke = (
        "import sys; sys.path.insert(0, '.')\n"
        + ("from indextts.infer_v2_5 import IndexTTS2\n" if v25 else "from indextts.infer_v2 import IndexTTS2\n")
        + f"t=IndexTTS2(cfg_path=r'{mdir}/config.yaml', model_dir=r'{mdir}', " + ("use_bf16=True)\n" if v25 else "use_fp16=True)\n")
        + f"t.infer(spk_audio_prompt=r'{ref}', text='你好，这是一段测试语音。', output_path='smoke.wav'"
        + (", lang='ZH')\n" if v25 else ")\n") + "print('smoke ok')\n"
    )
    run([py, "-c", smoke], cwd=repo)
    print(f"\n✓ IndexTTS ready at {repo}\n  model: {mdir}\n  use it with \"voice\": {{\"engine\": \"indextts\"}}")


if __name__ == "__main__":
    main()
