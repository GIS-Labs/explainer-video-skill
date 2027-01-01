"""IndexTTS2 / 2.5 worker. Runs INSIDE the IndexTTS venv (set up by setup_indextts.py), called by ev.py.

    <indextts-venv-python> tts_indextts.py jobs.json

jobs.json:
{
  "repo": ".../indextts", "model_dir": ".../indextts/checkpoints",   # IndexTTS-2.5 layout
  "prompt_wav": "...",                       # default speaker reference, a job may override it
  "emo_vector": [0.15, 0, 0, 0, 0, 0, 0, 0], # [happy, angry, sad, afraid, disgusted, melancholic, surprised, calm]; [] = off
  "whisper_model": "medium",
  "jobs": [{"id": "hook", "text": "<whole scene narration>", "wav": ".../hook.raw.wav", "words": ".../hook.words.json"}]
}

The whole scene goes in as one paragraph; IndexTTS does its own phrasing. Emotion is used lightly.
"""
import json
import os
import sys
import tempfile

import torch
import torchaudio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tts_common import Listener, best_of  # noqa: E402


def main(cfg_path: str) -> None:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    repo = cfg["repo"]
    sys.path.insert(0, repo)
    os.chdir(repo)
    mdir = cfg["model_dir"]
    v25 = os.path.exists(os.path.join(repo, "indextts", "infer_v2_5.py")) and "checkpoints_2" not in mdir
    if v25:
        from indextts.infer_v2_5 import IndexTTS2  # noqa: E402
        tts = IndexTTS2(cfg_path=os.path.join(mdir, "config.yaml"), model_dir=mdir, use_bf16=True)
    else:
        from indextts.infer_v2 import IndexTTS2  # noqa: E402
        tts = IndexTTS2(cfg_path=os.path.join(mdir, "config.yaml"), model_dir=mdir, use_fp16=True)
    listener = Listener(cfg.get("whisper_model", "medium"))
    tmp = os.path.join(tempfile.gettempdir(), f"ev-indextts-{os.getpid()}.wav")

    for job in cfg["jobs"]:
        prompt = job.get("prompt_wav", cfg["prompt_wav"])
        emo = job.get("emo_vector", cfg.get("emo_vector")) or None

        def synth(text: str) -> torch.Tensor:
            kw = dict(spk_audio_prompt=prompt, text=text, output_path=tmp, verbose=False, use_random=False)
            if emo:
                kw["emo_vector"] = emo
            if v25:
                kw["lang"] = "ZH"
            tts.infer(**kw)
            a, sr = torchaudio.load(tmp, backend="soundfile")
            synth.sr = sr
            return a.mean(0)

        synth.sr = getattr(main, "sr", None)
        if synth.sr is None:
            synth("你好。")  # learn the output sample rate once
            main.sr = synth.sr
        sr = main.sr
        seed = job.get("seed", cfg.get("seed"))
        r, a, words = best_of(synth, listener, job["text"], sr, seed=seed, ok=float(cfg.get("min_match", 0.8)),
                              log=lambda m: print(f"retry {job['id']}: {m}", flush=True))
        torchaudio.save(job["wav"], a.unsqueeze(0), sr)
        json.dump({"match": round(r, 2), "duration": round(a.shape[0] / sr, 3), "words": words},
                  open(job["words"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"ok {job['id']} {a.shape[0] / sr:.2f}s match {r:.2f}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
