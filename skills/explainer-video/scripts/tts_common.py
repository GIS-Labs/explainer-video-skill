"""Shared by the local TTS workers (tts_cosyvoice.py, tts_indextts.py). Runs inside an engine venv.

Each scene's narration is synthesised as ONE paragraph (the engine handles its own phrasing and
pauses); Whisper then listens to the result to (a) check it says what the script says and
(b) give per-word times that ev.py aligns back to the script for captions and cues.
"""
import difflib
import random

import torch
import torchaudio

try:  # Whisper sometimes answers in traditional characters even with language="zh": fold them back
    from zhconv import convert as _zhconv

    def simplified(t: str) -> str:
        return _zhconv(t, "zh-cn")
except ImportError:  # older engine venvs: `uv pip install --python <venv python> zhconv`
    def simplified(t: str) -> str:
        return t

PUNCT = set("，。！？；：、,.!?;:“”\"'‘’（）()《》【】—…·~～ ")


def norm(t: str) -> list[str]:
    return [c for c in simplified(t).lower() if c not in PUNCT and not c.isspace()]


def trim(a: torch.Tensor, sr: int) -> torch.Tensor:
    """Cut leading/trailing near-silence (keeps a little air on both ends)."""
    thr = 0.01 * a.abs().max()
    idx = (a.abs() > thr).nonzero()
    if len(idx):
        a = a[max(0, idx[0].item() - int(0.03 * sr)): idx[-1].item() + int(0.08 * sr)]
    return a


class Listener:
    def __init__(self, model_name: str = "medium"):
        import whisper
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = whisper.load_model(model_name, device=self.dev)
        self._rs = {}

    def words(self, a: torch.Tensor, sr: int) -> list[dict]:
        if sr not in self._rs:
            self._rs[sr] = torchaudio.transforms.Resample(sr, 16000)
        a16 = self._rs[sr](a.unsqueeze(0).float().cpu())[0].numpy()
        # a neutral prompt keeps Whisper in simplified Chinese; prompting with the script itself
        # makes it hallucinate the script
        res = self.model.transcribe(a16, language="zh", word_timestamps=True, initial_prompt="以下是普通话的句子。",
                                    condition_on_previous_text=False, fp16=self.dev == "cuda")
        dur = a.shape[0] / sr
        out = []
        for seg in res.get("segments", []):
            for w in seg.get("words", []):
                wt = simplified(w["word"].strip())
                if wt:
                    out.append({"text": wt, "start": round(max(0.0, w["start"]), 3), "end": round(min(dur, w["end"]), 3)})
        return out


def match(script: str, words: list[dict]) -> float:
    return difflib.SequenceMatcher(None, norm(script), norm("".join(w["text"] for w in words)), autojunk=False).ratio()


def seed_all(seed: int) -> None:
    """Same seed -> same sampling: every scene of a film uses one seed, so its pace stays even."""
    random.seed(seed)
    try:
        import numpy as np
        np.random.seed(seed % (2 ** 32))
    except ImportError:
        pass
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def best_of(synth, listener: Listener, text: str, sr: int, retries: int = 3, ok: float = 0.8, log=print, seed: int | None = None):
    """Synthesise the paragraph, re-synthesise when Whisper hears something clearly different.
    With a seed, attempt k samples with seed + 1000 * k (reproducible, still different on a retry)."""
    best = None
    for attempt in range(retries):
        if seed is not None:
            seed_all(int(seed) + 1000 * attempt)
        a = trim(synth(text), sr)
        ws = listener.words(a, sr)
        r = match(text, ws)
        if best is None or r > best[0]:
            best = (r, a, ws)
        if r >= ok:
            break
        log(f"retry match {r:.2f}")
    return best
