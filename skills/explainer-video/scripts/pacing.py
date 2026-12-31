"""Even pacing for the local TTS engines, used by `ev.py voice` and `ev.py pace`.

Every scene is synthesised on its own, so its pace drifts. Pace is managed as two separate things:

- pauses: every pause between sentences becomes the same length (default 250 ms), every comma pause
  another (150 ms), other gaps are capped (120 ms); the clip gets fixed lead/tail silence, so the gap
  from one scene's last word to the next scene's first word is the same everywhere;
- articulation rate: speech units per second of speaking time, pauses excluded. One target for the
  film; each scene within ±3% of it, each sentence within ±10% of its scene.

Fix order: pauses -> the engine's own speed parameter (per scene) -> another seed -> atempo (±6%).
Audio I/O goes through ffmpeg; numpy does the rest. No model code here.
"""
from __future__ import annotations

import subprocess

import numpy as np

SR = 24000
FRAME = 0.01                                   # 10 ms analysis frames
SENT_P = set("。！？!?；;")                      # sentence-level pause
COMMA_P = set("，,、：:")                        # comma-level pause
PACE_DEFAULT = {
    "target": 4.8,             # film rate in 字/秒 incl. the normalised pauses (picked by ear), or "auto" (median articulation)
    "scene_tol": 0.03,         # each scene's articulation rate vs the film's
    "sentence_tol": 0.10,      # each sentence vs its scene
    "pause_sentence": 0.25, "pause_comma": 0.15, "pause_other_max": 0.12,
    "lead": 0.05, "tail": 0.10,                # silence kept at both ends of every clip
    "voice_gap": 0.40,                         # last word of a scene -> first word of the next
    "speed_min": 0.85, "speed_max": 1.30,      # engine speed parameter range
    "reseed": 2, "max_atempo": 0.06,
    "min_sentence_units": 6,                   # shorter sentences are too noisy to rate on their own
}


def load(path, ff: str) -> np.ndarray:
    raw = subprocess.run([ff, "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def save(path, a: np.ndarray, ff: str) -> None:
    subprocess.run([ff, "-y", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s16le", str(path)],
                   input=np.clip(a, -1, 1).astype(np.float32).tobytes(), check=True)


def atempo(a: np.ndarray, tempo: float, ff: str) -> np.ndarray:
    if abs(tempo - 1) < 1e-4:
        return a
    out = subprocess.run([ff, "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-", "-af", f"atempo={tempo:.4f}",
                          "-f", "f32le", "-"], input=a.astype(np.float32).tobytes(), check=True, capture_output=True).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def silences(a: np.ndarray, min_len: float = 0.06, rel_db: float = -38.0) -> list[tuple[float, float]]:
    """Runs of frames quieter than rel_db below the loudest frame, at least min_len long (seconds)."""
    n = int(SR * FRAME)
    k = len(a) // n
    if k == 0:
        return []
    rms = np.sqrt((a[: k * n].reshape(k, n) ** 2).mean(axis=1) + 1e-12)
    quiet = rms < rms.max() * 10 ** (rel_db / 20)
    out, s = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and s is None:
            s = i
        elif not q and s is not None:
            if (i - s) * FRAME >= min_len:
                out.append((s * FRAME, i * FRAME))
            s = None
    return out


def _gaps(text: str, ct: list) -> list[tuple[float, float, float]]:
    """Punctuation gaps: (end of the char before, start of the char after, target kind) per punctuation run."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] in SENT_P or text[i] in COMMA_P:
            j = i
            while j < n and (text[j] in SENT_P or text[j] in COMMA_P or text[j].isspace()):
                j += 1
            if i > 0 and j < n:
                kind = "sentence" if any(c in SENT_P for c in text[i:j]) else "comma"
                out.append((ct[i - 1][1], ct[j][0], kind))
            i = j
        else:
            i += 1
    return out


def normalise(a: np.ndarray, text: str, ct: list, p: dict):
    """Rebuild the clip with uniform pauses. Returns (audio, time map [(old, new)...])."""
    sil = silences(a)
    voiced = [(s, e) for s, e in sil]
    dur = len(a) / SR
    # edges
    first = sil[0][1] if sil and sil[0][0] <= 0.001 else 0.0
    last = sil[-1][0] if sil and sil[-1][1] >= dur - FRAME else dur
    interior = [(s, e) for s, e in voiced if s > first + 1e-6 and e < last - 1e-6]
    edits, used = [], set()
    for g0, g1, kind in _gaps(text, ct):
        target = p["pause_sentence"] if kind == "sentence" else p["pause_comma"]
        lo, hi = min(g0, g1) - 0.08, max(g0, g1) + 0.08
        best, ov = None, 0.0
        for k, (s, e) in enumerate(interior):
            o = min(e, hi) - max(s, lo)
            if o > ov and k not in used:
                best, ov = k, o
        if best is not None:
            used.add(best)
            edits.append((interior[best][0], interior[best][1], target))
        else:  # the model ran straight through: insert the pause at the quietest point of the gap
            t0, t1 = sorted((g0, g1))
            t0, t1 = max(first, t0 - 0.03), min(last, t1 + 0.03)
            i0, i1 = int(t0 * SR), max(int(t1 * SR), int(t0 * SR) + 1)
            seg = np.abs(a[i0:i1])
            w = int(0.01 * SR)
            if len(seg) > w:
                sm = np.convolve(seg, np.ones(w) / w, mode="same")
                t = (i0 + int(sm.argmin())) / SR
            else:
                t = (t0 + t1) / 2
            edits.append((t, t, target))
    for k, (s, e) in enumerate(interior):
        if k not in used and e - s > p["pause_other_max"]:
            edits.append((s, e, p["pause_other_max"]))
    edits.sort()
    pieces, tmap, cur_old, cur_new = [], [], first, 0.0
    lead = np.zeros(int(p["lead"] * SR), dtype=np.float32)
    pieces.append(lead)
    cur_new = len(lead) / SR
    tmap.append((first, cur_new))
    for s, e, target in edits:
        if s < cur_old:  # overlaps the previous edit
            continue
        seg = a[int(cur_old * SR): int(s * SR)]
        pieces.append(seg)
        cur_new += len(seg) / SR
        tmap.append((s, cur_new))
        L = e - s
        if target <= L:  # shorten: keep the two ends of the original silence (room tone, breath tails)
            h = int(target / 2 * SR)
            mid = np.concatenate([a[int(s * SR): int(s * SR) + h], a[int(e * SR) - (int(target * SR) - h): int(e * SR)]])
        else:            # lengthen: original silence with digital silence in the middle
            h = int(L / 2 * SR)
            mid = np.concatenate([a[int(s * SR): int(s * SR) + h], np.zeros(int((target - L) * SR), dtype=np.float32),
                                  a[int(s * SR) + h: int(e * SR)]])
        pieces.append(mid.astype(np.float32))
        cur_new += len(mid) / SR
        tmap.append((e, cur_new))
        cur_old = e
    seg = a[int(cur_old * SR): int(last * SR)]
    pieces.append(seg)
    cur_new += len(seg) / SR
    tmap.append((last, cur_new))
    pieces.append(np.zeros(int(p["tail"] * SR), dtype=np.float32))
    return np.concatenate(pieces), tmap


def remap(t: float, tmap: list[tuple[float, float]]) -> float:
    if t <= tmap[0][0]:
        return tmap[0][1] - (tmap[0][0] - t)
    for (o0, n0), (o1, n1) in zip(tmap, tmap[1:]):
        if t <= o1:
            if o1 - o0 < 1e-9:
                return n1
            return n0 + (t - o0) * (n1 - n0) / (o1 - o0)
    return tmap[-1][1] + (t - tmap[-1][0])


def measure(a: np.ndarray, text: str, ct: list, units, p: dict) -> dict:
    """Articulation rate of the scene and of each sentence (pauses excluded), pause totals."""
    sil = silences(a)
    dur = len(a) / SR
    v0 = sil[0][1] if sil and sil[0][0] <= 0.001 else 0.0
    v1 = sil[-1][0] if sil and sil[-1][1] >= dur - FRAME else dur
    inner = [(max(s, v0), min(e, v1)) for s, e in sil if e > v0 and s < v1]
    pause = sum(e - s for s, e in inner)
    n = units(text)
    out = {"units": n, "span": round(v1 - v0, 3), "pause": round(pause, 3),
           "artic": n / max(v1 - v0 - pause, 0.1), "rate": n / max(v1 - v0, 0.1), "sentences": []}
    a_i = 0
    for i, ch in enumerate(text + "。"):
        if ch in SENT_P or i == len(text):
            seg = text[a_i:i]
            idx = [k for k in range(a_i, i) if not text[k].isspace() and text[k] not in SENT_P and text[k] not in COMMA_P]
            if idx and units(seg) >= p["min_sentence_units"]:
                t0, t1 = ct[idx[0]][0], ct[idx[-1]][1]
                ps = sum(max(0.0, min(e, t1) - max(s, t0)) for s, e in inner)
                out["sentences"].append({"text": seg.strip(), "units": units(seg), "artic": units(seg) / max(t1 - t0 - ps, 0.1)})
            a_i = i + 1
    # each sentence against the scene's sentence average (weighted by length), both measured the same way
    ss = out["sentences"]
    m = sum(x["artic"] * x["units"] for x in ss) / max(sum(x["units"] for x in ss), 1) if ss else out["artic"]
    out["sentence_mean"] = m
    out["sentence_dev"] = max((abs(x["artic"] / m - 1) for x in ss), default=0.0)
    return out
