"""Whisper listens to finished voice clips (runs inside a TTS engine venv, called by ev.py).

    <engine-venv-python> tts_listen.py jobs.json result.json
jobs.json: {"whisper_model": "medium", "jobs": [{"id", "wav", "text"}]}  ->  result.json: {id: {"match", "text"}}
Used after pacing (speed / atempo / pause edits) to make sure every word is still intelligible.
"""
import json
import os
import sys

import torchaudio

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tts_common import Listener, match  # noqa: E402


def main(jobs_path: str, out_path: str) -> None:
    cfg = json.load(open(jobs_path, encoding="utf-8"))
    listener = Listener(cfg.get("whisper_model", "medium"))
    res = {}
    for job in cfg["jobs"]:
        a, sr = torchaudio.load(job["wav"], backend="soundfile")
        words = listener.words(a.mean(0), sr)
        res[job["id"]] = {"match": round(match(job["text"], words), 3), "text": "".join(w["text"] for w in words)}
    json.dump(res, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
