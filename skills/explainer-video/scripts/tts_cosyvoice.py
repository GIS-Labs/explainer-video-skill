"""CosyVoice worker. Runs INSIDE the CosyVoice venv (set up by setup_cosyvoice.py), called by ev.py.

    <cosyvoice-venv-python> tts_cosyvoice.py jobs.json

jobs.json:
{
  "repo": ".../cosyvoice", "model_dir": ".../pretrained_models/Fun-CosyVoice3-0.5B",
  "prompt_wav": "...", "prompt_text": "...", "instruct": "",   # defaults, a job may override them
  "speed": 1.0, "whisper_model": "medium", "seed": 1986,      # a job may carry its own "seed"
  "jobs": [{"id": "hook", "text": "<whole scene narration>", "wav": ".../hook.raw.wav", "words": ".../hook.words.json"}]
}

Each job's narration goes to the model as one paragraph; no sentence-by-sentence stitching. A job may carry
its own "speed" (the model's speed parameter, set per scene by ev.py's pacing check) and "seed".
"""
import json
import os
import sys

import torch
import torchaudio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tts_common import Listener, best_of  # noqa: E402


def main(cfg_path: str) -> None:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    repo = cfg["repo"]
    sys.path.insert(0, repo)
    sys.path.insert(0, os.path.join(repo, "third_party", "Matcha-TTS"))
    os.chdir(repo)
    from cosyvoice.cli.cosyvoice import AutoModel  # noqa: E402

    model = AutoModel(model_dir=cfg["model_dir"])
    sr = model.sample_rate
    is_v3 = "cosyvoice3" in cfg["model_dir"].lower()
    sys_prefix = "You are a helpful assistant."
    speed = float(cfg.get("speed", 1.0))
    listener = Listener(cfg.get("whisper_model", "medium"))

    for job in cfg["jobs"]:
        prompt_wav = job.get("prompt_wav", cfg["prompt_wav"])
        prompt_text = job.get("prompt_text", cfg["prompt_text"])
        instruct = job.get("instruct", cfg.get("instruct") or "")
        jspeed = float(job.get("speed", speed))   # per-scene speed from the pacing check

        def synth(text: str) -> torch.Tensor:
            if instruct:
                ins = (sys_prefix + " " + instruct if is_v3 else instruct) + "<|endofprompt|>"
                gen = model.inference_instruct2(text, ins, prompt_wav, stream=False, speed=jspeed)
            else:
                pt = (sys_prefix + "<|endofprompt|>" + prompt_text) if is_v3 else prompt_text
                gen = model.inference_zero_shot(text, pt, prompt_wav, stream=False, speed=jspeed)
            return torch.cat([j["tts_speech"] for j in gen], dim=1)[0]

        seed = job.get("seed", cfg.get("seed"))
        r, a, words = best_of(synth, listener, job["text"], sr, seed=seed, ok=float(cfg.get("min_match", 0.8)),
                              log=lambda m: print(f"retry {job['id']}: {m}", flush=True))
        torchaudio.save(job["wav"], a.unsqueeze(0), sr)
        json.dump({"match": round(r, 2), "duration": round(a.shape[0] / sr, 3), "words": words},
                  open(job["words"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"ok {job['id']} {a.shape[0] / sr:.2f}s match {r:.2f}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
