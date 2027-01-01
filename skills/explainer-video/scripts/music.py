"""Background music: royalty-free tracks, ducked under the voice, whole film normalised to -14 LUFS.

Tracks are listed in assets/music/music.json (title, artist, license, source page, SHA-256, download URL).
Only tracks that may be used commercially without attribution are listed (CC0). The audio files are not in
the git repo: they are downloaded on first use from the GitHub release `music-v1` into
$EV_CACHE/music (default ~/.cache/explainer-video/music) and checked against their SHA-256.

    python music.py [track ...]      fetch / check tracks (all when none given)

script.json:
    "music": {"enabled": true, "track": "keeping-cool", "gain": -6, "duck": 6, "lufs": -14,
              "attack": 0.08, "release": 0.12, "highpass": 100, "presence_hz": 3500, "presence_db": 2.5,
              "fade_in": 1.0, "fade_out": 2.5, "offset": 0}
  track   a name from music.json, or a path to your own file (you are responsible for its licence)
  gain    music level in dB relative to the voice while nobody speaks (pauses, scene changes)
  duck    extra dB the music goes down while the voice speaks (sidechain-style; attack / release in seconds,
          release 120 ms so the music comes back up even in short pauses)
  highpass / presence_hz / presence_db   music EQ so it carries on phone speakers: cut below ~100 Hz (phones
          cannot play it anyway) and lift 2-5 kHz a little; the voice is not touched
          The level is calibrated on the film itself (base level and ducking depth): the music measures
          gain - duck dB (default -12) under the voice while it speaks and about gain - 1 dB (default -7) in
          the pauses, whatever the track's own dynamics
  lufs    integrated loudness of the finished film (both the music and the voice-only version); the finished
          MP4 is measured with ebur128 and trimmed (gain + true-peak limiter) until it reads the target
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voices  # noqa: E402  (sha256 + verified download)

MUSIC = HERE.parent / "assets" / "music"
CACHE = Path(os.environ.get("EV_CACHE", Path.home() / ".cache" / "explainer-video")) / "music"
SR = 48000
DEFAULT = {"enabled": True, "track": "keeping-cool", "gain": -6.0, "duck": 6.0, "lufs": -14.0,
           "attack": 0.08, "release": 0.12, "highpass": 100.0, "presence_hz": 3500.0, "presence_db": 2.5,
           "fade_in": 1.0, "fade_out": 2.5, "offset": 0.0}


class MusicError(RuntimeError):
    pass


def tracks() -> dict:
    f = MUSIC / "music.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def cfg_of(data: dict) -> dict:
    m = data.get("music")
    if m is False:
        return {**DEFAULT, "enabled": False}
    return {**DEFAULT, **(m or {})}


def ensure(name: str, quiet: bool = False) -> Path:
    """A verified local copy of track `name` (or the path itself when `name` is a file)."""
    if Path(name).is_file():
        return Path(name)
    allt = tracks()
    if name not in allt:
        raise MusicError(f"unknown music track '{name}': {', '.join(allt) or 'assets/music/music.json missing'}")
    t = allt[name]
    for p in (MUSIC / t["file"], CACHE / t["file"]):
        if p.is_file() and voices.sha256(p) == t["sha256"]:
            return p
    CACHE.mkdir(parents=True, exist_ok=True)
    dst, errors = CACHE / t["file"], []
    for u in [x for x in (t.get("url"), t.get("mirror")) if x]:
        if not quiet:
            print(f"  downloading music '{name}' <- {u}", file=sys.stderr, flush=True)
        try:
            voices._download(u, dst, t["sha256"])
            return dst
        except Exception as e:  # noqa: BLE001 - try the next URL
            errors.append(f"{u}: {e}")
    raise MusicError(f"music '{name}' could not be downloaded:\n" + "".join(f"    {e}\n" for e in errors)
                     + f"  fix: download it from {t.get('source_url')} and put it at {CACHE / t['file']} (SHA-256 {t['sha256']}),\n"
                     + '       or set "music": {"enabled": false} in script.json')


def _load(path, ff: str, start: float = 0.0, dur: float | None = None, af: str = "") -> np.ndarray:
    cmd = [ff, "-v", "error", "-ss", f"{start:.3f}"] + (["-t", f"{dur:.3f}"] if dur else []) + \
          ["-i", str(path)] + (["-af", af] if af else []) + ["-f", "f32le", "-ac", "2", "-ar", str(SR), "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def _save(path, a: np.ndarray, ff: str) -> None:
    subprocess.run([ff, "-y", "-v", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s16le", str(path)],
                   input=np.clip(a, -1, 1).astype(np.float32).tobytes(), check=True)


def _frames_db(mono: np.ndarray, frame: float = 0.01) -> np.ndarray:
    n = int(SR * frame)
    k = len(mono) // n
    return 20 * np.log10(np.sqrt((mono[: k * n].reshape(k, n) ** 2).mean(axis=1)) + 1e-9)


def _active_db(mono: np.ndarray) -> float:
    """Level of the voice while it speaks (frames above -45 dB)."""
    db = _frames_db(mono)
    act = db[db > -45]
    return float(10 * np.log10(np.mean(10 ** (act / 10)))) if len(act) else -30.0


def _duck_curve(mono: np.ndarray, duck_db: float, attack: float = 0.08, release: float = 0.12) -> np.ndarray:
    """Per-sample gain (dB): -duck_db while the voice speaks, 0 otherwise."""
    frame = 0.01
    db = _frames_db(mono, frame)
    on = (db > -40).astype(np.float64)
    env = np.zeros_like(on)
    a_att, a_rel = 1 - np.exp(-frame / attack), 1 - np.exp(-frame / release)
    v = 0.0
    for i, x in enumerate(on):
        v += (x - v) * (a_att if x > v else a_rel)
        env[i] = v
    g = np.repeat(-duck_db * env, int(SR * frame))
    return np.concatenate([g, np.full(max(0, len(mono) - len(g)), g[-1] if len(g) else 0.0)])[: len(mono)]


def loudnorm(src, dst, ff: str, lufs: float) -> dict:
    """Two-pass EBU R128 normalisation to `lufs` (true peak -1.5 dBTP, linear gain)."""
    f1 = f"loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json"
    r = subprocess.run([ff, "-hide_banner", "-i", str(src), "-af", f1, "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)[-1])
    f2 = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
          f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run([ff, "-y", "-v", "error", "-i", str(src), "-af", f2, "-ar", str(SR), str(dst)], check=True)
    # loudnorm stays linear and stops short of the target when the true-peak ceiling is in the way (a voice with
    # sharp consonants lands at -14.3 / -14.4): close the rest with a plain gain + a true-peak limiter on the few peaks
    for _ in range(3):
        got = lufs_precise(dst, ff)
        if abs(got - lufs) <= 0.05:
            break
        trim(dst, lufs - got, ff)
    return m


def trim(path, db: float, ff: str) -> None:
    """In place: gain by `db` with a true-peak limiter at -1.5 dBTP catching the few peaks it pushes over."""
    tmp = Path(str(path) + ".fix.wav")
    af = f"volume={db:.2f}dB,alimiter=limit={10 ** (-1.5 / 20):.4f}:attack=1:release=50:level=false"
    subprocess.run([ff, "-y", "-v", "error", "-i", str(path), "-af", af, "-ar", str(SR), str(tmp)], check=True)
    os.replace(tmp, path)


def lufs_precise(path, ff: str) -> float:
    """Integrated loudness with two decimals (loudnorm's analysis; ebur128 prints one)."""
    r = subprocess.run([ff, "-hide_banner", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return float(json.loads(re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)[-1])["input_i"])


def measure_lufs(path, ff: str) -> float:
    r = subprocess.run([ff, "-hide_banner", "-i", str(path), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def mix(voice_wav: Path, out_wav: Path, cfg: dict, ff: str) -> dict:
    """voice (the rendered film's audio) + ducked music -> out_wav (not yet loudness-normalised)."""
    v = _load(voice_wav, ff)
    dur = len(v) / SR
    track = ensure(cfg["track"])
    eq = []
    if float(cfg.get("highpass") or 0) > 0:
        eq.append(f"highpass=f={float(cfg['highpass']):.0f}")
    if float(cfg.get("presence_db") or 0):
        eq.append(f"equalizer=f={float(cfg['presence_hz']):.0f}:t=q:w=0.7:g={float(cfg['presence_db']):.1f}")
    m = _load(track, ff, float(cfg["offset"]), af=",".join(eq))
    if len(m) < len(v):  # loop the track when the film is longer
        m = np.concatenate([m] * (len(v) // max(len(m), 1) + 1))
    m = m[: len(v)]
    vmono, mmono = v.mean(axis=1), m.mean(axis=1)
    base = _active_db(vmono) + float(cfg["gain"]) - float(10 * np.log10(np.mean(mmono ** 2) + 1e-12))
    duck = _duck_curve(vmono, float(cfg["duck"]), float(cfg["attack"]), float(cfg["release"]))
    fi, fo = int(float(cfg["fade_in"]) * SR), int(float(cfg["fade_out"]) * SR)
    env = np.ones(len(v))
    if fi:
        env[:fi] = np.linspace(0, 1, fi) ** 2
    if fo:
        env[-fo:] = np.linspace(1, 0, fo) ** 2
    n = int(SR * 0.01)
    vdb = _frames_db(vmono)
    vact = _active_db(vmono)
    pw = lambda x: float(10 * np.log10(np.mean(10 ** (x / 10)))) if len(x) else float("nan")  # noqa: E731

    def levels(mus):
        # measured, not just configured: music level against the voice's speaking level, while the voice speaks
        # and in the pauses between (frames away from the fades)
        mdb = _frames_db(mus.mean(axis=1))
        k = min(len(vdb), len(mdb))
        core = np.zeros(k, bool)
        core[int(fi / n) + 50: k - int(fo / n) - 50] = True
        speaking, pauses = core & (vdb[:k] > -40), core & (vdb[:k] < -50)
        return pw(mdb[:k][pauses]) - vact, pw(mdb[:k][speaking]) - vact

    # tracks differ (quiet intros, dense choruses, busy drums in the gaps): calibrate on this film so the music
    # measures `gain + duck` dB under the voice while it speaks (default -12) and about `gain - 1` dB in the pauses
    # (default -7, inside the 6-8 dB band): the base level and the ducking depth are both adjusted, a few passes
    want_s = float(cfg["gain"]) - float(cfg["duck"])
    want_p = float(cfg["gain"]) - 1.0
    depth = float(cfg["duck"])
    for _ in range(4):
        mus = m * (10 ** ((base + duck * depth / float(cfg["duck"] or 1)) / 20) * env)[:, None]
        p_db, s_db = levels(mus)
        if not (np.isfinite(p_db) and np.isfinite(s_db)) or (abs(s_db - want_s) <= 0.3 and abs(p_db - want_p) <= 0.6):
            break
        base += max(-8.0, min(8.0, want_p - p_db))
        spread = max(0.5, p_db - s_db)                     # how far the ducking currently pulls the music down
        depth = max(2.0, min(14.0, depth * (want_p - want_s) / spread))
    _save(out_wav, v + mus, ff)
    return {"track": str(track.name), "duration": round(dur, 2),
            "music_vs_voice_db": round(p_db, 1), "ducked_vs_voice_db": round(s_db, 1), "duck_db": round(depth, 1)}


if __name__ == "__main__":
    for n in sys.argv[1:] or list(tracks()):
        try:
            print(f"ok {n}: {ensure(n)}")
        except MusicError as e:
            print(f"FAIL {e}")
