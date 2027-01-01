"""Even, seamless pacing for the local TTS engines, used by `ev.py voice` and `ev.py pace`.

Every scene is synthesised on its own, so its pace drifts. This module manages pace without audible
edits:

- clean-up: runs of digital silence inside the model output (where it joins its own sentence pieces)
  are filled with room tone taken from the model's own quiet passages (about -60 dB);
- pauses: natural pauses are kept; only pauses longer than 180 ms are shortened (sentence 160 ms,
  comma / other 120 ms; a brisk, even delivery). Cuts stay at least 40 ms away from every word (Whisper word times) and from
  the edges of the pause, and every join is a 15 ms equal-power crossfade;
- clip edges: fixed room-tone lead and tail; the tail covers the scene change, so there is no digital
  silence between two scenes either and the gap from last word to next first word is the same;
- articulation rate: speech units per second of speaking time, pauses excluded. One target for the
  film; each scene within ±3% of it, each sentence within ±10% of its scene;
- glitch check: an abrupt onset (< -55 dB to > -30 dB within 10 ms), an abrupt ending (the reverse) or
  digital silence between words fails the take, so ev.py re-synthesises it.

Fix order for the rate: pauses -> the engine's own speed parameter (per scene) -> another seed ->
atempo (±6%). Audio I/O goes through ffmpeg; numpy does the rest. No model code here.
"""
from __future__ import annotations

import subprocess

import numpy as np

SR = 24000
FRAME = 0.01                                   # 10 ms frames for pause detection
SENT_P = set("。！？!?；;")                      # sentence-level pause
COMMA_P = set("，,、：:")                        # comma-level pause
PACE_DEFAULT = {
    "target": 6.0,             # film rate in 字/秒 incl. pauses (picked by ear), or "auto" (median articulation)
    "scene_tol": 0.03,         # each scene's articulation rate vs the film's
    "sentence_tol": 0.10,      # each sentence vs its scene
    "anchor": None,            # a scene id: its articulation rate becomes the film's (that scene keeps its take)
    "pause_long": 0.18,        # only pauses longer than this are shortened ...
    "pause_sentence": 0.16, "pause_comma": 0.12,   # ... to this (sentence end / comma or other)
    "word_margin": 0.04,       # a cut stays this far from a word and from the pause edges
    "xfade": 0.015,            # equal-power crossfade at every join
    "room_db": -60.0,          # room tone level used to fill digital silence and pad the edges
    "lead": 0.10,              # room tone before the first word of a clip
    "voice_gap": 0.40,         # last word of a scene -> first word of the next (tail = voice_gap - lead)
    "speed_min": 0.85, "speed_max": 1.35,      # engine speed parameter range
    "reseed": 3, "max_atempo": 0.10,           # speed and atempo share a fast target, so no one of them distorts the words
    "min_match": 0.90,         # Whisper must hear the script: every accepted take and every finished clip
    "relisten": 4,             # finished-voice Whisper match < min_match: re-synthesise that scene with another seed, up to N times
    "min_sentence_units": 6,   # shorter sentences are too noisy to rate on their own
}


# ---------------------------------------------------------------- audio I/O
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


# ---------------------------------------------------------------- analysis
def frames_db(a: np.ndarray, frame: float) -> np.ndarray:
    n = int(SR * frame)
    k = len(a) // n
    if k == 0:
        return np.zeros(0)
    return 20 * np.log10(np.sqrt((a[: k * n].reshape(k, n) ** 2).mean(axis=1)) + 1e-9)


def silences(a: np.ndarray, min_len: float = 0.06, rel_db: float = -38.0) -> list[tuple[float, float]]:
    """Runs of frames quieter than rel_db below the loudest frame, at least min_len long (seconds)."""
    db = frames_db(a, FRAME)
    if not len(db):
        return []
    quiet = db < db.max() + rel_db
    out, s = [], None
    for i, q in enumerate(np.append(quiet, False)):
        if q and s is None:
            s = i
        elif not q and s is not None:
            if (i - s) * FRAME >= min_len:
                out.append((s * FRAME, i * FRAME))
            s = None
    return out


def digital_runs(a: np.ndarray, min_len: float = 0.005) -> list[tuple[int, int]]:
    """Sample ranges of digital silence (|x| < 1e-5) at least min_len long."""
    z = np.abs(a) < 1e-5
    if not z.any():
        return []
    d = np.diff(np.concatenate([[0], z.astype(np.int8), [0]]))
    starts, ends = np.where(d == 1)[0], np.where(d == -1)[0]
    m = int(min_len * SR)
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s >= m]


def glitches(a: np.ndarray, frame: float = 0.005, strict: bool = True) -> dict:
    """Abrupt onsets / endings (< -55 dB <-> > -30 dB within 10 ms) and digital silence between words (> 20 ms).
    Frames are scanned at five 1 ms offsets, so the result does not depend on where the frame grid falls, and
    the test is "a rise/fall of more than 25 dB within 10 ms between below -50 dB and above -35 dB", which holds for any mix
    gain within about ±5 dB (the renderer's mix is a few dB louder than the clip)."""
    on, off = set(), set()
    for ph in range(5):
        o = int(ph * 0.001 * SR)
        db = frames_db(a[o:], frame)
        for i in range(len(db) - 2):
            t = round(o / SR + (i + 1) * frame, 3)
            hi, lo = max(db[i + 1], db[i + 2]), min(db[i + 1], db[i + 2])
            # gain-tolerant form of "< -55 dB -> > -30 dB within 10 ms" (and the reverse)
            if strict:  # per clip: holds for any later mix gain within about ±5 dB
                if db[i] < -50 and hi > -35 and hi - db[i] > 25:
                    on.add(t)
                if lo < -50 and db[i] > -35 and db[i] - lo > 25:
                    off.add(t)
            else:       # the finished film: exactly "< -55 dB -> > -30 dB within 10 ms" and the reverse
                if db[i] < -55 and hi > -30:
                    on.add(t)
                if db[i] > -30 and lo < -55:
                    off.add(t)
    merge = lambda ts: [t for k, t in enumerate(sorted(ts)) if k == 0 or t - sorted(ts)[k - 1] > 0.006]  # noqa: E731
    on, off = merge(on), merge(off)
    db = frames_db(a, frame)
    voiced = np.where(db > -45)[0]
    dig = []
    if len(voiced):
        v0, v1 = voiced[0] * int(SR * frame), (voiced[-1] + 1) * int(SR * frame)
        dig = [round((v0 + s) / SR, 3) for s, e in digital_runs(a[v0:v1], 0.02)]
    return {"onsets": on, "endings": off, "digital": dig, "count": len(on) + len(off) + len(dig)}


# ---------------------------------------------------------------- building blocks
def room_tone(a: np.ndarray, level_db: float, seed: int = 7):
    """A generator of steady room tone at level_db: soft low-passed noise (deterministic). Loops of the model's
    own quiet passages were tried first, but they are made of frames of uneven quietness and dip towards
    digital silence; steady noise keeps the floor between words at level_db."""
    rng = np.random.default_rng(seed)
    w = rng.standard_normal(SR * 2)
    src = np.convolve(w, np.ones(8) / 8, mode="same")            # gentle low-pass, like a quiet room
    src = src - src.mean()
    src = (src * (10 ** (level_db / 20) / (np.sqrt((src ** 2).mean()) + 1e-12))).astype(np.float32)

    def make(length: int) -> np.ndarray:
        if length <= 0:
            return np.zeros(0, dtype=np.float32)
        off = int(rng.integers(0, len(src)))
        reps = int(np.ceil((length + off) / len(src))) + 1
        return np.tile(src, reps)[off:off + length].copy()
    return make


def eq_fade(n: int):
    t = np.linspace(0, 1, n, dtype=np.float32) if n > 1 else np.ones(1, dtype=np.float32)
    return np.sin(t * np.pi / 2), np.cos(t * np.pi / 2)   # fade-in, fade-out (equal power)


def join(x: np.ndarray, y: np.ndarray, xf: int) -> np.ndarray:
    """x then y with an equal-power crossfade of xf samples (overlapping the end of x and start of y)."""
    xf = min(xf, len(x), len(y))
    if xf <= 1:
        return np.concatenate([x, y])
    fi, fo = eq_fade(xf)
    mid = x[-xf:] * fo + y[:xf] * fi
    return np.concatenate([x[:-xf], mid, y[xf:]])


def fill_quiet(a: np.ndarray, tone, level_db: float) -> np.ndarray:
    """Near-silent stretches (more than 12 dB under the room tone, 5 ms frames) get room tone mixed in through a
    smoothed mask, so the floor between words never drops to (near) digital silence."""
    n = int(0.005 * SR)
    db = frames_db(a, 0.005)
    if not len(db):
        return a
    mask = np.repeat((db < level_db - 12).astype(np.float32), n)
    mask = np.concatenate([mask, np.full(len(a) - len(mask), mask[-1] if len(mask) else 0, dtype=np.float32)])
    k = int(0.01 * SR)
    mask = np.convolve(mask, np.ones(k, dtype=np.float32) / k, mode="same")   # 10 ms smoothing: no steps
    return (a + tone(len(a)) * mask).astype(np.float32)


def fill_digital(a: np.ndarray, tone) -> np.ndarray:
    """Replace digital-silence runs with room tone, faded in and out over 5 ms."""
    a = a.copy()
    w = int(0.005 * SR)
    for s, e in digital_runs(a):
        t = tone(e - s)
        if e - s > 2 * w:
            fi, fo = eq_fade(w)
            t[:w] *= fi
            t[-w:] *= fo
        a[s:e] = t
    return a


def soften(a: np.ndarray, tone, frame: float = 0.005, passes: int = 3) -> np.ndarray:
    """Abrupt onsets / endings left by the model: crossfade from room tone into the voice over 60 ms with a
    cubic curve (onsets), and the mirror image for endings; repeated until none is left."""
    for _ in range(passes):
        g = glitches(a, frame)
        if not g["onsets"] and not g["endings"]:
            break
        a = _soften_once(a, tone, g, frame)
    return a


def _soften_once(a: np.ndarray, tone, g: dict, frame: float) -> np.ndarray:
    n = int(0.06 * SR)
    ramp = (np.linspace(0, 1, n, dtype=np.float32)) ** 3
    a = a.copy()
    for t in g["onsets"]:
        s = max(0, int((t - frame) * SR))
        e = min(len(a), s + n)
        a[s:e] = a[s:e] * ramp[: e - s] + tone(e - s) * (1 - ramp[: e - s])
    for t in g["endings"]:
        e = min(len(a), int((t + frame) * SR))
        s = max(0, e - n)
        r = ramp[: e - s][::-1]
        a[s:e] = a[s:e] * r + tone(e - s) * (1 - r)
    return a


def _gaps(text: str, ct: list) -> list[tuple[float, float, str]]:
    """Punctuation gaps: (end of the word before, start of the word after, kind)."""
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
    """Clean-up + long-pause shortening + room-tone edges. Returns (audio, time map [(old, new)...])."""
    tone = room_tone(a, p["room_db"])
    a = fill_quiet(fill_digital(a, tone), tone, p["room_db"])
    dur = len(a) / SR
    m, xf = p["word_margin"], int(p["xfade"] * SR)
    # voiced extent (energy) and word extent (Whisper): keep a margin before the first and after the last word
    words = [t for i, t in enumerate(ct) if not text[i].isspace() and text[i] not in SENT_P and text[i] not in COMMA_P]
    db = frames_db(a, 0.005)
    vz = np.where(db > -45)[0]
    v0 = vz[0] * 0.005 if len(vz) else 0.0
    v1 = (vz[-1] + 1) * 0.005 if len(vz) else dur
    head = max(0.0, min(v0, words[0][0] if words else v0) - m)
    end = min(dur, max(v1, words[-1][1] if words else v1) + m)
    # long pauses -> cut windows
    gaps = _gaps(text, ct)
    cuts = []
    for s, e in silences(a):
        if e - s <= p["pause_long"] or s <= head or e >= end:
            continue
        mid = (s + e) / 2
        kind = next((k for g0, g1, k in gaps if min(g0, g1) - 0.15 <= mid <= max(g0, g1) + 0.15), "other")
        target = p["pause_sentence"] if kind == "sentence" else p["pause_comma"]
        before = max([t[1] for t in words if t[1] <= mid] or [s])
        after = min([t[0] for t in words if t[0] >= mid] or [e])
        lo, hi = max(s + m, before + m), min(e - m, after - m)
        remove = min(e - s - target, hi - lo - p["xfade"])
        if remove > 0.02:
            c0 = (lo + hi) / 2 - remove / 2
            cuts.append((c0, c0 + remove))
    # rebuild: room-tone lead, the clip with the cuts joined by crossfades, room-tone tail
    lead_n = int(p["lead"] * SR)
    tail_n = int(max(0.05, p["voice_gap"] - p["lead"]) * SR)
    out = join(tone(lead_n), a[int(head * SR):int((cuts[0][0] if cuts else end) * SR)], xf)
    tmap = [(head, lead_n / SR - xf / SR)]
    for k, (c0, c1) in enumerate(cuts):
        tmap.append((c0, len(out) / SR))
        nxt = cuts[k + 1][0] if k + 1 < len(cuts) else end
        out = join(out, a[int(c1 * SR):int(nxt * SR)], xf)
        tmap.append((c1, len(out) / SR - (nxt - c1)))
    tmap.append((end, len(out) / SR))
    out = join(out, tone(tail_n), xf)
    out = soften(out, tone)
    fi, fo = eq_fade(int(0.003 * SR))  # the clip starts and ends without a click (3 ms: clips abut at scene changes)
    out[: len(fi)] *= fi
    out[-len(fo):] *= fo
    return out.astype(np.float32), tmap


def fit_sentence(a: np.ndarray, text: str, ct: list, m: dict, p: dict, ff: str):
    """Last resort for a sentence off its scene's average (e.g. a short question said slowly): atempo on that
    sentence only, at most max_atempo, cut in the middle of the pauses around it and joined with crossfades.
    Returns (audio, time map) or None when nothing is off."""
    ss = m["sentences"]
    if not ss or m["sentence_dev"] <= p["sentence_tol"]:
        return None
    worst = max(ss, key=lambda x: abs(x["artic"] / m["sentence_mean"] - 1))
    f = min(1 + p["max_atempo"], max(1 - p["max_atempo"], m["sentence_mean"] / worst["artic"]))
    i0 = text.find(worst["text"])
    if i0 < 0 or abs(f - 1) < 0.005:
        return None
    idx = [k for k in range(i0, i0 + len(worst["text"])) if not text[k].isspace() and text[k] not in SENT_P and text[k] not in COMMA_P]
    t0, t1 = ct[idx[0]][0], ct[idx[-1]][1]
    sil = silences(a)
    before = [(s0, e0) for s0, e0 in sil if e0 <= t0 + 0.02]
    after = [(s0, e0) for s0, e0 in sil if s0 >= t1 - 0.02]
    c0 = (before[-1][0] + before[-1][1]) / 2 if before else 0.0
    c1 = (after[0][0] + after[0][1]) / 2 if after else len(a) / SR
    seg = atempo(a[int(c0 * SR):int(c1 * SR)], f, ff)
    xf = int(p["xfade"] * SR)
    out = join(join(a[:int(c0 * SR)], seg, xf), a[int(c1 * SR):], xf)
    tone = room_tone(a, p["room_db"], seed=11)   # atempo output starts near-silent: same clean-up as normalise()
    out = soften(fill_quiet(fill_digital(out, tone), tone, p["room_db"]), tone)
    n0 = c0 - (xf / SR if c0 > 0 else 0)
    n1 = n0 + len(seg) / SR
    tmap = [(0.0, 0.0), (c0, n0), (c1, n1), (len(a) / SR, n1 + (len(a) / SR - c1) - (xf / SR))]
    return out.astype(np.float32), tmap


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
    """Articulation rate of the scene and of each sentence (pauses excluded), pause totals, glitches."""
    sil = silences(a)
    db = frames_db(a, 0.005)
    vz = np.where(db > -45)[0]
    v0 = vz[0] * 0.005 if len(vz) else 0.0
    v1 = (vz[-1] + 1) * 0.005 if len(vz) else len(a) / SR
    inner = [(max(s, v0), min(e, v1)) for s, e in sil if e > v0 and s < v1]
    pause = sum(e - s for s, e in inner)
    n = units(text)
    g = glitches(a)
    out = {"units": n, "span": round(v1 - v0, 3), "pause": round(pause, 3), "glitches": g["count"], "glitch_detail": g,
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
    mm = sum(x["artic"] * x["units"] for x in ss) / max(sum(x["units"] for x in ss), 1) if ss else out["artic"]
    out["sentence_mean"] = mm
    out["sentence_dev"] = max((abs(x["artic"] / mm - 1) for x in ss), default=0.0)
    return out
