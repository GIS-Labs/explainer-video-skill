#!/usr/bin/env python3
"""explainer-video pipeline helper.

The creative parts (script, storyboard, scene HTML, platform copy) are written
by the agent. This script does the deterministic plumbing around HyperFrames:

  ev.py doctor                 check Node / FFmpeg / edge-tts / fonttools / Chinese font
  ev.py init <dir> --title T   scaffold a 1080x1920 project (style pack recommended from the title, or --style)
  ev.py styles [topic]         list the style packs / recommend one for a topic
  ev.py formats [topic]        list brands and formats (栏目) / match a topic to a candidate or stable format
  ev.py voice <dir>            edge-tts voice per scene + word timings -> timing.json
  ev.py build <dir>            index.html, captions, scene stubs, Chinese font subset
  ev.py cover <dir>            out/cover-9x16.png + out/cover-3x4.png from the film's first frame (--html: render cover/index.html)
  ev.py render <dir>           build + hyperframes check + render -> out/video.mp4 (+ out/first-frame-3x4.png)
  ev.py voices [--engine E]    audition voice presets on the same paragraph (cosyvoice | indextts)
  ev.py layout <dir>           safe-area + fill audit of every scene's key frame
  ev.py keyframes <dir>        one still per scene from the render -> out/keyframes/, out/keyframes.jpg
  ev.py copy <dir|copy.md>     check the one copy.md shared by 小红书 and 抖音 (标题 ≤ 22 字, 话题 ≤ 5 个)
  ev.py hf <dir> -- <args>     run the pinned HyperFrames CLI inside the project

Only the Python standard library is needed, plus `edge-tts` (voice) and
`fonttools` + `brotli` (font subset).
"""
from __future__ import annotations

import argparse
import asyncio
import difflib
import glob
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pacing  # noqa: E402
import voices as voicelib  # noqa: E402
import styles as stylelib  # noqa: E402
import formats as fmtlib  # noqa: E402  (brands + formats: references/formats.md)

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
HF_VERSION = os.environ.get("HYPERFRAMES_VERSION", "0.10.84")
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
DEFAULT_SEED = 1986                # one sampling seed for every scene (even pace across scenes)
# target "auto" = the median scene rate of this film (keeps the voice's own pace); or a number in 字/秒
DEFAULT_PRESET = "bright-female"  # picked in a blind listening test (CosyVoice3)
DEFAULT_ENGINE = "cosyvoice"
DEFAULT_EMO = [0.15, 0, 0, 0, 0, 0, 0, 0]   # IndexTTS: [happy, angry, sad, afraid, disgusted, melancholic, surprised, calm]   # CosyVoice reference voice, see assets/voices/voices.json
W, H, FPS = 1080, 1920, 30
FONT_FAMILY = "EV Sans"
NOTO_URL = "https://github.com/google/fonts/raw/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
CACHE = Path(os.environ.get("EV_CACHE", Path.home() / ".cache" / "explainer-video"))

# Caption phrase breaks. Trailing punctuation is dropped from what is shown.
BREAK_CHARS = "，。！？；：、,.!?;:\n"
STRIP_CHARS = "，。！？；：、,.!?;:“”\"'‘’（）() \n\t"

import warnings
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


# --------------------------------------------------------------------------- tools

def die(msg: str) -> None:
    print(f"✗ {msg}", file=sys.stderr)
    sys.exit(1)


def find_ffmpeg() -> tuple[str | None, str | None]:
    ff = os.environ.get("HYPERFRAMES_FFMPEG_PATH") or shutil.which("ffmpeg")
    fp = os.environ.get("HYPERFRAMES_FFPROBE_PATH") or shutil.which("ffprobe")
    if (not ff or not fp) and os.name == "nt":
        # winget installs Gyan.FFmpeg here but only new shells see the PATH change
        pat = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\*\bin")
        for d in sorted(glob.glob(pat), reverse=True):
            ff = ff or str(Path(d) / "ffmpeg.exe")
            fp = fp or str(Path(d) / "ffprobe.exe")
            break
    return ff, fp


def tool_env() -> dict:
    env = dict(os.environ)
    ff, fp = find_ffmpeg()
    if ff:
        env["HYPERFRAMES_FFMPEG_PATH"] = ff
        env["PATH"] = str(Path(ff).parent) + os.pathsep + env.get("PATH", "")
    if fp:
        env["HYPERFRAMES_FFPROBE_PATH"] = fp
    env.setdefault("HYPERFRAMES_NO_TELEMETRY", "1")
    return env


def npx() -> str:
    exe = shutil.which("npx.cmd") or shutil.which("npx")
    if not exe:
        die("npx not found: install Node.js 22.19+ (https://nodejs.org)")
    return exe


def hf(project: Path, args: list[str], check: bool = True, capture: bool = False):
    cmd = [npx(), "-y", f"hyperframes@{HF_VERSION}", *args]
    print("$ hyperframes " + " ".join(args), file=sys.stderr, flush=True)
    return subprocess.run(cmd, cwd=project, env=tool_env(), check=check,
                          capture_output=capture, text=capture, encoding="utf-8" if capture else None)


def probe_duration(path: Path) -> float:
    _, fp = find_ffmpeg()
    if not fp:
        die("ffprobe not found: install FFmpeg")
    out = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def probe_video(path: Path) -> dict:
    _, fp = find_ffmpeg()
    out = subprocess.run([fp, "-v", "error", "-show_entries",
                          "format=duration:stream=codec_type,width,height,r_frame_rate",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def load_script(project: Path) -> dict:
    p = project / "script.json"
    if not p.exists():
        die(f"{p} not found (run: ev.py init {project})")
    data = json.loads(p.read_text(encoding="utf-8"))
    ids = [s["id"] for s in data.get("scenes", [])]
    if not ids:
        die("script.json has no scenes")
    for sid in ids:
        if not re.fullmatch(r"[a-z][a-z0-9-]*", sid):
            die(f"scene id '{sid}' must be lowercase letters, digits and dashes, starting with a letter")
    if len(set(ids)) != len(ids):
        die("scene ids must be unique")
    try:
        data = fmtlib.apply(data)     # brand defaults under the explicit values; data["_brand"] / data["_format"]
        return stylelib.apply(data)   # style pack defaults under the explicit values, data["_style"]
    except (stylelib.StyleError, fmtlib.FormatError) as e:
        die(str(e))


def cosyvoice_paths() -> dict:
    home = Path(os.environ.get("EV_COSYVOICE_HOME", CACHE)).expanduser()
    repo = home / "cosyvoice"
    py = repo / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pm = repo / "pretrained_models"
    models = sorted(pm.glob("*CosyVoice3*")) + sorted(pm.glob("CosyVoice2*"))
    model = next((m for m in models if any(m.glob("cosyvoice*.yaml"))), None)
    return {"repo": repo, "py": py, "model": model, "ok": py.exists() and model is not None}


def indextts_paths() -> dict:
    home = Path(os.environ.get("EV_INDEXTTS_HOME", CACHE)).expanduser()
    repo = home / "indextts"
    py = repo / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    model = next((m for m in (repo / "checkpoints", repo / "checkpoints_2") if (m / "config.yaml").exists()), None)
    return {"repo": repo, "py": py, "model": model, "ok": py.exists() and model is not None}


ENGINES = {"cosyvoice": (cosyvoice_paths, "tts_cosyvoice.py", "setup_cosyvoice.py"),
           "indextts": (indextts_paths, "tts_indextts.py", "setup_indextts.py")}


def voice_cfg(data: dict, engine: str | None = None) -> dict:
    """voice.engine: auto | cosyvoice | indextts | edge. auto = DEFAULT_ENGINE when installed,
    then the other local engine, then edge-tts."""
    v = data.get("voice") or {}
    engine = engine or os.environ.get("EV_TTS_ENGINE") or v.get("engine", "auto")
    if engine == "auto":
        order = [DEFAULT_ENGINE] + [e for e in ENGINES if e != DEFAULT_ENGINE]
        engine = next((e for e in order if ENGINES[e][0]()["ok"]), "edge")
    if engine == "edge":
        e = v.get("edge") or v
        rate = e.get("rate")   # voice.rate as a number is the pace target (local engines), not an edge-tts rate
        return {"engine": "edge", "name": e.get("name", DEFAULT_VOICE), "rate": rate if isinstance(rate, str) else "+12%",
                "pitch": e.get("pitch", "+0Hz"), "volume": e.get("volume", "+0%")}
    if engine not in ENGINES:
        die(f"unknown voice.engine '{engine}': auto, cosyvoice, indextts or edge")
    paths = ENGINES[engine][0]()
    if not paths["ok"]:
        die(f'{engine} is not installed: run scripts/{ENGINES[engine][2]}, or set voice.engine to "edge"')
    c = v.get(engine) or {}
    presets = voice_presets()
    preset = c.get("preset", v.get("preset", DEFAULT_PRESET))
    if preset not in presets and not c.get("prompt_wav"):
        die(f"unknown voice preset '{preset}': {', '.join(presets)}")
    pr = presets.get(preset, {})
    base = {"engine": engine, "model": str(paths["model"]), "preset": preset if not c.get("prompt_wav") else "custom",
            "prompt_wav": c.get("prompt_wav") or str(voice_wav(preset)),
            "whisper_model": c.get("whisper_model", "medium"),
            "seed": int(c.get("seed", v.get("seed", DEFAULT_SEED)))}
    if engine == "cosyvoice":
        # speed stays the model's own (1.0): no stretching; pick a faster reference voice instead
        base.update({"speed": float(c.get("speed", 1.0)), "prompt_text": c.get("prompt_text") or pr.get("prompt_text", ""),
                     "instruct": c.get("instruct", pr.get("instruct", ""))})
    else:
        # emotion only lightly: a little "happy" by default; [] turns it off
        base.update({"emo_vector": c.get("emo_vector", pr.get("emo_vector", DEFAULT_EMO))})
    return base


def voice_presets() -> dict:
    return voicelib.presets()


def voice_wav(preset: str) -> Path:
    """Verified reference .wav of a preset; downloaded on first use when the skill copy lacks it."""
    try:
        return voicelib.ensure(preset)
    except voicelib.VoiceError as e:
        die(str(e))


def post_cfg(data: dict) -> dict:
    """voice.post: light de-essing (only bites on real sibilance) + at most -1.5 dB above 9 kHz."""
    return {"enabled": True, "deess": 0.25, "high_cut_db": -1.5, **((data.get("voice") or {}).get("post") or {})}


def post_process(src: Path, dst: Path, p: dict, tempo: float = 1.0) -> None:
    """tempo != 1: pitch-preserving speed change (atempo) from the rate check, applied first."""
    ff, _ = find_ffmpeg()
    filters = [f"atempo={tempo:.4f}"] if abs(tempo - 1) > 1e-4 else []
    if p.get("enabled", True):
        db = max(-1.5, float(p.get("high_cut_db", -1.5)))  # keep the breath: never more than -1.5 dB
        filters.append(f"deesser=i={float(p.get('deess', 0.25)):.2f}:m=0.3:f=0.5:s=o,highshelf=f=9000:g={db:.1f}")
    if not filters:
        shutil.copy(src, dst)
        return
    subprocess.run([ff, "-y", "-v", "error", "-i", str(src), "-af", ",".join(filters), str(dst)], check=True)


def speech_units(text: str) -> int:
    """Syllables the voice says: one per CJK character or digit, an English word ~ one per 3 letters,
    an all-caps acronym (AI, MCP, USB) spelled out letter by letter (W counts 3: "double-u")."""
    n = 0
    for m in re.finditer(r"[A-Za-z]+|\d|[^\sA-Za-z\d]", text):
        tok = m.group(0)
        if tok in PUNCT:
            continue
        if tok[0].isascii() and tok[0].isalpha():
            n += sum(3 if ch == "W" else 1 for ch in tok) if tok.isupper() and len(tok) <= 5 else max(1, round(len(tok) / 3))
        else:
            n += 1
    return n


def pace_cfg(data: dict) -> dict:
    """voice.pace (pacing.PACE_DEFAULT): uniform pauses + one articulation rate for the whole film.
    voice.rate (a number, e.g. 4.8) or voice.rate.target (0.7.0) is read as the target."""
    v = data.get("voice") or {}
    r = v.get("rate")
    old = {"target": r} if isinstance(r, (int, float, str)) else {k: r[k] for k in ("target",) if isinstance(r, dict) and k in r}
    return {**pacing.PACE_DEFAULT, "enabled": True, **old, **(v.get("pace") or {})}


def _pace_one(sid: str, text: str, vdir: Path, pp: dict, tempo: float, ff: str, raw: Path | None = None, meta: dict | None = None,
              fit: bool = True):
    """raw clip -> atempo -> uniform pauses; returns (audio, words, measures). Words follow every step."""
    meta = meta or json.loads((vdir / f"{sid}.words.json").read_text(encoding="utf-8"))
    a = pacing.atempo(pacing.load(raw or vdir / f"{sid}.raw.wav", ff), tempo, ff)
    words = [{**w, "start": w["start"] / tempo, "end": w["end"] / tempo} for w in meta["words"]]
    ct, _ = char_times(text, words)
    b, tmap = pacing.normalise(a, text, ct, pp)
    words2 = [{**w, "start": round(pacing.remap(w["start"], tmap), 3), "end": round(pacing.remap(w["end"], tmap), 3)} for w in words]
    ct2, _ = char_times(text, words2)
    mm = pacing.measure(b, text, ct2, speech_units, pp)
    for _ in range(2 if fit else 0):  # a sentence still off its scene: atempo on that sentence only (at most max_atempo)
        fit = pacing.fit_sentence(b, text, ct2, mm, pp, ff)
        if not fit:
            break
        b2, tm2 = fit
        w3 = [{**w, "start": round(pacing.remap(w["start"], tm2), 3), "end": round(pacing.remap(w["end"], tm2), 3)} for w in words2]
        ct3, _ = char_times(text, w3)
        m3 = pacing.measure(b2, text, ct3, speech_units, pp)
        if m3["sentence_dev"] >= mm["sentence_dev"] or m3["glitches"] > mm["glitches"]:
            break
        b, words2, ct2, mm = b2, w3, ct3, {**m3, "sentence_atempo": True}
    return b, words2, mm


def pace_scenes(project: Path, cfg: dict, texts: dict, vdir: Path, pp: dict, log=print) -> dict:
    """Even pace across and within scenes. Order of fixes: uniform pauses, the engine's speed parameter
    (per scene, CosyVoice only), other seeds, atempo (at most max_atempo). Writes <id>.paced.wav and
    stores speed / seed / tempo / measures in <id>.words.json. Returns {scene: measures}."""
    ff, _ = find_ffmpeg()
    tol, stol = float(pp["scene_tol"]), float(pp["sentence_tol"])
    can_speed = cfg["engine"] == "cosyvoice"
    metas = {s: json.loads((vdir / f"{s}.words.json").read_text(encoding="utf-8")) for s in texts}
    for s, m in metas.items():
        m.setdefault("speed", float(cfg.get("speed", 1.0)))
        m.setdefault("seed", int(cfg["seed"]))
        m["tempo"] = 1.0
    anchor = pp.get("anchor") if pp.get("anchor") in texts else None   # the anchor keeps its take as it is
    res = {s: _pace_one(s, texts[s], vdir, pp, 1.0, ff, meta=metas[s], fit=s != anchor) for s in texts}
    # film articulation target
    u = sum(r[2]["units"] for r in res.values())
    P = sum(r[2]["pause"] for r in res.values())
    if pp.get("anchor") in res:  # "this scene sounds right": its articulation rate is the film's
        A = res[pp["anchor"]][2]["artic"]
    elif str(pp["target"]) == "auto":
        arts = sorted(r[2]["artic"] for r in res.values())
        A = (arts[(len(arts) - 1) // 2] + arts[len(arts) // 2]) / 2
    else:
        T = float(pp["target"])
        A = u / max(u / T - P, 0.1)
    log(f"  pace: target articulation {A:.2f} 字/秒 (pauses {pp['pause_sentence'] * 1000:.0f}/{pp['pause_comma'] * 1000:.0f} ms"
        + (f", anchored to {pp['anchor']}" if pp.get("anchor") in res else
           f", film rate {pp['target']} 字/秒 incl. pauses" if str(pp["target"]) != "auto" else ", auto") + ")")
    dev = lambda s: res[s][2]["artic"] / A - 1  # noqa: E731
    # a take with an audible glitch left after clean-up never passes (it is re-synthesised with another seed)
    score = lambda m: max(abs(m["artic"] / A - 1) / tol, m["sentence_dev"] / stol) + (10 * m["glitches"])  # noqa: E731
    steps = {s: [] for s in texts}

    def trial(cands: dict, label: str) -> None:
        """cands: {scene: {"speed", "seed"}} -> synthesise, keep each one that scores better."""
        if not cands:
            return
        jobs = [{"id": s, "wav": str(vdir / f"{s}.try.raw.wav"), "words": str(vdir / f"{s}.try.words.json"),
                 "text": tts_text(texts[s]), **c} for s, c in cands.items()]
        log(f"  pace: {label}: " + ", ".join(f"{s} (speed {c['speed']:.3f}, seed {c['seed']})" for s, c in cands.items()))
        _local_batch(project, cfg, jobs)
        for s, c in cands.items():
            nm = json.loads((vdir / f"{s}.try.words.json").read_text(encoding="utf-8"))
            if nm.get("match", 0) >= float(pp["min_match"]):
                r = _pace_one(s, texts[s], vdir, pp, 1.0, ff, raw=vdir / f"{s}.try.raw.wav", meta=nm)
                if score(r[2]) < score(res[s][2]):
                    shutil.move(str(vdir / f"{s}.try.raw.wav"), str(vdir / f"{s}.raw.wav"))
                    nm.update({"key": metas[s].get("key"), "speed": c["speed"], "seed": c["seed"], "tempo": 1.0,
                               **({"base_seed": metas[s]["base_seed"]} if "base_seed" in metas[s] else {})})
                    metas[s], res[s] = nm, r
                    # keep the cached raw.wav and its words in step right away: a run stopped before the end
                    # would otherwise leave the new audio with the old take's word times (captions drift)
                    (vdir / f"{s}.words.json").write_text(json.dumps(nm, ensure_ascii=False, indent=1), encoding="utf-8")
                    steps[s].append(label)
            for f in (vdir / f"{s}.try.raw.wav", vdir / f"{s}.try.words.json"):
                f.unlink(missing_ok=True)

    # 1. the engine's own speed parameter, refined twice
    for rnd in range(2 if can_speed else 0):
        bad = {s: {"speed": round(min(pp["speed_max"], max(pp["speed_min"], metas[s]["speed"] * A / res[s][2]["artic"])), 3),
                   "seed": metas[s]["seed"]} for s in texts if abs(dev(s)) > tol and s != anchor}
        trial(bad, "speed")
    # 2. other seeds (also for a sentence that is off within its scene)
    for k in range(1, int(pp["reseed"]) + 1):
        bad = {s: {"speed": metas[s]["speed"], "seed": int(metas[s].get("base_seed", cfg["seed"])) + 101 * k}
               for s in texts if score(res[s][2]) > 1 and s != anchor}
        trial(bad, "seed")
    # 3. atempo for what is still off (whole clip before the pauses are set, so pauses stay uniform)
    for s in texts:
        if abs(dev(s)) > tol and s != anchor:
            t = min(1 + pp["max_atempo"], max(1 - pp["max_atempo"], A / res[s][2]["artic"]))
            res[s] = _pace_one(s, texts[s], vdir, pp, t, ff, meta=metas[s])
            metas[s]["tempo"] = round(t, 4)
            steps[s].append(f"atempo {t:.3f}")
    out = {}
    for s in texts:
        b, words, mm = res[s]
        pacing.save(vdir / f"{s}.paced.wav", b, ff)
        metas[s].update({"paced_words": words, "pace": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in mm.items()},
                         "pace_target": round(A, 3)})
        (vdir / f"{s}.words.json").write_text(json.dumps(metas[s], ensure_ascii=False, indent=1), encoding="utf-8")
        out[s] = {**mm, "dev": mm["artic"] / A - 1, "speed": metas[s]["speed"], "seed": metas[s]["seed"],
                  "tempo": metas[s]["tempo"], "steps": steps[s], "target": A, "base_seed": int(cfg["seed"])}
    return out


def listen(project: Path, cfg: dict, clips: dict) -> dict:
    """Whisper (in the engine's venv) transcribes finished clips: {scene: {"match", "text"}}."""
    paths = ENGINES[cfg["engine"]][0]()
    jp = project / ".hyperframes" / "listen-jobs.json"
    out = project / ".hyperframes" / "listen-result.json"
    jp.write_text(json.dumps({"whisper_model": cfg.get("whisper_model", "medium"),
                              "jobs": [{"id": s, "wav": str(w), "text": t} for s, (w, t) in clips.items()]}, ensure_ascii=False),
                  encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    r = subprocess.run([str(paths["py"]), str(HERE / "tts_listen.py"), str(jp), str(out)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not out.exists():
        print(r.stderr[-1500:], file=sys.stderr)
        return {}
    return json.loads(out.read_text(encoding="utf-8"))


def print_pace(rep: dict, pp: dict) -> None:
    print(f"  {'scene':<12} {'发音语速':>8} {'偏差':>7} {'句间最大偏差':>10} {'总语速':>7} {'突兀/静音':>8} {'成片听写':>6}  手段")
    for s, r in rep.items():
        hm = (r.get("heard") or {}).get("match")
        ok = abs(r["dev"]) <= pp["scene_tol"] + 0.0005 and r["sentence_dev"] <= pp["sentence_tol"] + 0.0005 and not r["glitches"] \
            and (hm is None or hm >= pp["min_match"])
        how = ["长停顿压缩"] + ([f"speed {r['speed']:.3f}"] if abs(r["speed"] - 1) > 1e-3 else []) + \
              ([f"seed {r['seed']}"] if r["seed"] != r.get("base_seed", r["seed"]) else []) + \
              ([f"atempo {r['tempo']:.3f}"] if abs(r["tempo"] - 1) > 1e-4 else []) +               (["单句 atempo"] if r.get("sentence_atempo") else [])
        print(f"  {s:<12} {r['artic']:>8.2f} {r['dev']:>+7.1%} {r['sentence_dev']:>10.1%} {r['rate']:>7.2f} {r['glitches']:>8} {('%.2f' % hm) if hm is not None else '-':>6}  {' + '.join(how)} {'✓' if ok else '!'}")
        if hm is not None and hm < pp["min_match"]:
            print(f"    heard: {(r.get('heard') or {}).get('text', '')}")
        if r["glitches"]:
            print(f"    glitches: {r['glitch_detail']}")


def cmd_pace(args) -> None:
    """Auditions: one scene paced to several film rates -> <out>/<scene>-<rate>.mp3 + a report."""
    project = Path(args.dir).resolve()
    data = load_script(project)
    cfg = voice_cfg(data)
    if cfg["engine"] == "edge":
        die("pacing needs a local engine (cosyvoice / indextts)")
    sc = next((x for x in data["scenes"] if x["id"] == args.scene), None)
    if not sc:
        die(f"no scene '{args.scene}'")
    src = project / "assets" / "voice"
    if not (src / f"{sc['id']}.raw.wav").exists():
        die("run ev.py voice first (the audition starts from the scene's current take)")
    out = Path(args.out).resolve() if args.out else project / "out" / "pace-auditions"
    out.mkdir(parents=True, exist_ok=True)
    text = sc["narration"].strip().replace("|", "\n")
    ff, _ = find_ffmpeg()
    for t in [x.strip() for x in args.targets.split(",")]:
        work = out / f"work-{t}"
        work.mkdir(exist_ok=True)
        m = json.loads((src / f"{sc['id']}.words.json").read_text(encoding="utf-8"))
        m = {k: v for k, v in m.items() if k not in ("speed", "seed", "tempo", "paced_words", "pace", "pace_target")}
        (work / f"{sc['id']}.words.json").write_text(json.dumps(m, ensure_ascii=False), encoding="utf-8")
        shutil.copy(src / f"{sc['id']}.raw.wav", work / f"{sc['id']}.raw.wav")
        pp = {**pace_cfg(data), "target": float(t)}
        print(f"── {sc['id']} @ {t} 字/秒")
        r = pace_scenes(project, cfg, {sc["id"]: text}, work, pp)
        print_pace(r, pp)
        post_process(work / f"{sc['id']}.paced.wav", work / f"{sc['id']}.wav", post_cfg(data))
        mp3 = out / f"{sc['id']}-{t}字每秒.mp3"
        subprocess.run([ff, "-y", "-v", "error", "-i", str(work / f"{sc['id']}.wav"), "-b:a", "160k", str(mp3)], check=True)
        r = r[sc["id"]]
        (out / f"{sc['id']}-{t}.json").write_text(json.dumps({k: v for k, v in r.items()}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  -> {mp3.name}  {probe_duration(mp3):.2f}s")

# --------------------------------------------------------------------------- styles

def cmd_styles(args) -> None:
    allp = stylelib.packs()
    for k, v in allp.items():
        print(f"{k:<11} {v['label']}  适合：{v['fits']}")
        print(f"            音乐 {' / '.join(v['music']['tracks'])}"
              f" · 字体 标题 {v['fonts']['title']} / 正文 {v['fonts']['body']} / 字幕 {v['fonts']['caption']}"
              f" · 变化 强调色 {len(v['variants']['accent'])} × 版式 {len(v['variants']['layout'])} × 转场 {len(v['variants']['transitions'])}")
    if args.topic:
        text = " ".join(args.topic)
        name, hits = stylelib.recommend(text)
        print(f"\n“{text}” → 推荐 {name}（{allp[name]['label']}）")
        for k, h in hits.items():
            if h:
                print(f"  {k:<11} 命中 {len(h)}：{' '.join(dict.fromkeys(h))}")


def cmd_formats(args) -> None:
    try:
        print(fmtlib.listing(" ".join(args.topic)))
    except fmtlib.FormatError as e:
        die(str(e))


# --------------------------------------------------------------------------- doctor

def cmd_doctor(_args) -> None:
    ok = True

    def row(name, good, detail):
        nonlocal ok
        ok = ok and good
        print(f"{'✓' if good else '✗'} {name:<12} {detail}")

    node = shutil.which("node")
    ver = subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip() if node else ""
    m = re.match(r"v(\d+)\.(\d+)", ver)
    row("Node.js", bool(m) and (int(m[1]), int(m[2])) >= (22, 19), ver or "not found (need 22.19+)")
    ff, fp = find_ffmpeg()
    row("FFmpeg", bool(ff and fp), ff or "not found: winget install Gyan.FFmpeg / brew install ffmpeg / apt install ffmpeg")
    try:
        import edge_tts  # noqa: F401
        row("edge-tts", True, "python module ok")
    except ImportError:
        row("edge-tts", False, "pip install edge-tts")
    try:
        import fontTools  # noqa: F401
        import brotli  # noqa: F401
        row("fonttools", True, "fonttools + brotli ok")
    except ImportError:
        row("fonttools", False, "pip install fonttools brotli")
    cv = cosyvoice_paths()
    print(f"{'✓' if cv['ok'] else '·'} {'CosyVoice':<12} " + (f"{cv['model'].name} at {cv['repo']}" if cv["ok"]
          else "not installed (optional, needs an NVIDIA GPU): python scripts/setup_cosyvoice.py; edge-tts is used meanwhile"))
    ix = indextts_paths()
    print(f"{'✓' if ix['ok'] else '·'} {'IndexTTS':<12} " + (f"{ix['model'].name} at {ix['repo']}" if ix["ok"]
          else "not installed (optional, needs an NVIDIA GPU): python scripts/setup_indextts.py"))
    try:
        import jieba  # noqa: F401
        row("jieba", True, "caption word breaks ok")
    except ImportError:
        print("· jieba        optional, better caption breaks: pip install jieba")
    res = voicelib.ensure_all()
    bad = {k: r for k, r in res.items() if not isinstance(r, Path)}
    row("音色参考", bool(res) and not bad, f"{len(res) - len(bad)}/{len(res)} presets ok"
        + (f" ({', '.join(sorted({str(Path(r).parent) for r in res.values() if isinstance(r, Path)}))})" if not bad else ""))
    for k, e in bad.items():
        print("    " + str(e).replace(chr(10), chr(10) + "    ").rstrip())
    src = find_cjk_font(download=False)
    row("中文字体", True, str(src) if src else "none local; first build downloads Noto Sans SC (~17 MB)")
    have = []
    for fid in stylelib.fonts():
        try:
            if stylelib.font_path(fid, download=False):
                have.append(fid)
        except stylelib.StyleError:
            pass
    row("风格包字体", True, f"{len(have)}/{len(stylelib.fonts())} local" + ("" if len(have) == len(stylelib.fonts())
        else " (the rest download on first use from the GitHub release fonts-v1, SHA-256 checked)"))
    print(f"  HyperFrames  pinned {HF_VERSION} (npx downloads it on first use; Chrome on first render)")
    sys.exit(0 if ok else 1)


# --------------------------------------------------------------------------- init

SCRIPT_TEMPLATE = {
    "title": "",
    "topic": "",
    "audience": "刚入门的开发者",
    "one_idea": "",
    "style": "auto",
    "voice": {"engine": "auto"},
    "theme": {},
    "timing": {"lead_in": 0.35, "gap": 0.35, "tail": 1.6},
    "scenes": [
        {"id": "hook", "hero": True, "chapter": "", "title": "",
         "narration": "一句话抛出问题或反常识结论。", "cues": [], "visual": "画面：……"},
    ],
}


def cmd_init(args) -> None:
    project = Path(args.dir).resolve()
    project.mkdir(parents=True, exist_ok=True)
    for sub in ("compositions", "assets/voice", "assets/fonts", "out"):
        (project / sub).mkdir(parents=True, exist_ok=True)
    sp = project / "script.json"
    if not sp.exists():
        data = json.loads(json.dumps(SCRIPT_TEMPLATE))
        data["title"] = args.title or project.name
        data["topic"] = args.title or ""
        try:
            if args.brand:
                b = fmtlib.brand(args.brand)
                data["brand"] = b["id"]
                print(f"  brand {b['id']} ({b.get('name', '')})：风格包、配色、音色按品牌层，script.json 里写的值优先")
            if args.format:
                f = fmtlib.fmt(args.format)
                data["format"] = f["id"]
                print(f"  format {f['id']} ({f.get('label', '')}, {f['status']})：按 formats/{f['id']}/format.md 写脚本，"
                      f"示例 formats/{f['id']}/example/script.json")
            if args.style:
                data["style"] = stylelib.canonical(args.style)
            elif args.brand:       # a brand sets its own style (pack + accent + layout + theme): leave "style" out
                data.pop("style", None)
            else:
                data["style"] = stylelib.recommend(data["title"])[0]
            pack = data.get("style") or stylelib.canonical((fmtlib.brand(args.brand).get("style") or {}).get("name") or stylelib.DEFAULT)
        except (stylelib.StyleError, fmtlib.FormatError) as e:
            die(str(e))
        pk = stylelib.packs()[pack]
        print(f"  style {pack} ({pk['label']}, 适合{pk['fits']})" + ("" if args.style else "：品牌层指定" if args.brand else "：按标题推荐，改 script.json 的 style 可换")
              + f"；音乐 {' / '.join(pk['music']['tracks'])}")
        sp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cover = project / "cover" / "index.html"   # its own mini project: one root composition per folder
    if not cover.exists():
        cover.parent.mkdir(parents=True, exist_ok=True)
        bc = Path(fmtlib.brand(args.brand)["dir"]) / "cover.html" if args.brand else None   # the brand's cover layout
        shutil.copy(bc if bc and bc.exists() else TEMPLATES / "cover.html", cover)
        (project / "cover" / "hyperframes.json").write_text(json.dumps({"name": "cover"}) + "\n", encoding="utf-8")
    gi = project / ".gitignore"
    if not gi.exists():
        gi.write_text(".hyperframes/\ncover/.hyperframes/\ncover/assets/\nrenders/\nnode_modules/\nout/*.mp4\nassets/voice/*.mp3\nassets/voice/*.wav\nassets/kit/\n", encoding="utf-8")
    hj = project / "hyperframes.json"
    if not hj.exists():
        hj.write_text(json.dumps({"name": project.name}, indent=2) + "\n", encoding="utf-8")
    print(f"✓ project at {project}")
    print("  next: write script.json (references/script.md), then ev.py voice, ev.py build")


# --------------------------------------------------------------------------- voice

async def _tts(text: str, cfg: dict, mp3: Path) -> list[dict]:
    import edge_tts
    comm = edge_tts.Communicate(text, cfg["name"], rate=cfg["rate"], pitch=cfg["pitch"],
                                volume=cfg["volume"], boundary="WordBoundary")
    words = []
    with open(mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({"text": chunk["text"],
                              "start": chunk["offset"] / 1e7,
                              "end": (chunk["offset"] + chunk["duration"]) / 1e7})
    return words


PUNCT = set("，。！？；：、,.!?;:“”\"'‘’（）()《》【】—…·~～ \n\t")


def _seg_align(narr: str, idxs: list[int], words: list[dict], t0: float, t1: float,
               times: list, starts: set) -> None:
    """Give every narration char in idxs a (start, end) from the recognised/boundary words,
    matched by characters (difflib), unmatched runs interpolated inside [t0, t1]."""
    wch = []  # (char, start, end, is_word_start)
    for w in words:
        cs = [c for c in w["text"].lower() if c not in PUNCT]
        if not cs:
            continue
        d = (w["end"] - w["start"]) / len(cs)
        for k, c in enumerate(cs):
            wch.append((c, w["start"] + d * k, w["start"] + d * (k + 1), k == 0))
    nch = [narr[i].lower() for i in idxs]
    got: dict[int, tuple] = {}
    if wch:
        sm = difflib.SequenceMatcher(None, nch, [c[0] for c in wch], autojunk=False)
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                c = wch[blk.b + k]
                got[blk.a + k] = (max(t0, min(c[1], t1)), max(t0, min(c[2], t1)))
                if c[3]:
                    starts.add(idxs[blk.a + k])
    # interpolate unmatched runs between anchors
    n = len(idxs)
    k = 0
    while k < n:
        if k in got:
            times[idxs[k]] = got[k]
            k += 1
            continue
        j = k
        while j < n and j not in got:
            j += 1
        left = got[k - 1][1] if k - 1 in got else t0
        right = got[j][0] if j in got else t1
        right = max(right, left)
        step = (right - left) / (j - k)
        for m in range(k, j):
            times[idxs[m]] = (left + step * (m - k), left + step * (m - k + 1))
        k = j


def char_times(narration: str, words: list[dict], sentences: list[dict] | None = None,
               spans: list[tuple[int, int]] | None = None) -> tuple[list[tuple[float, float]], set[int]]:
    """Map every narration character to the (start, end) time it is spoken.

    words: [{text, start, end, sentence?}] from edge-tts word boundaries or Whisper.
    sentences/spans: exact per-sentence time ranges and their [a, b) char spans (CosyVoice path).
    Also returns caption cut points (char indices where a word starts): from jieba when
    installed, otherwise from the word boundaries."""
    times: list = [None] * len(narration)
    starts: set[int] = set()
    content = lambda a, b: [i for i in range(a, b) if narration[i] not in PUNCT]
    if sentences and spans:
        for k, ((a, b), s) in enumerate(zip(spans, sentences)):
            ws = [w for w in words if w.get("sentence") == k]
            _seg_align(narration, content(a, b), ws, s["start"], s["end"], times, starts)
    elif words:
        _seg_align(narration, content(0, len(narration)), words, words[0]["start"], words[-1]["end"], times, starts)
    last = (0.0, 0.0)
    for i, t in enumerate(times):
        if t is None:
            times[i] = (last[1], last[1])
        else:
            last = t
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            import jieba  # better Chinese word boundaries for caption breaks
        jieba.setLogLevel(60)
        starts, pos = set(), 0
        for tok in jieba.cut(narration):
            starts.add(pos)
            pos += len(tok)
        starts.add(pos)
    except ImportError:
        pass
    return times, starts


def sentence_spans(text: str) -> list[tuple[int, int, float]]:
    """Split narration into sentences for CosyVoice: (start, end, pause_after)."""
    out, a = [], 0
    for i, ch in enumerate(text):
        if ch in "。！？!?\n":
            b = i + 1 if ch != "\n" else i
            if text[a:b].strip():
                out.append((a, b, 0.15 if ch == "\n" else 0.3))
            a = i + 1
    if text[a:].strip():
        out.append((a, len(text), 0.3))
    # trim leading spaces
    res = []
    for a, b, p in out:
        while a < b and text[a].isspace():
            a += 1
        res.append((a, b, p))
    return res


def text_width(s: str) -> float:
    w = 0.0
    for ch in s:
        if ch.isspace():
            w += 0.3
        elif ord(ch) < 0x2E80:
            w += 0.55
        else:
            w += 1.0
    return w


def split_phrases(narration: str, max_units: float, cuts: set[int] | None = None) -> list[tuple[int, int]]:
    """Return [start, end) char spans of caption phrases."""
    spans, start = [], 0
    def latin_next(i):  # ".git", "3.5", "node.js": ASCII punctuation inside a word is not a break
        return i + 1 < len(narration) and narration[i + 1].isascii() and narration[i + 1].isalnum()

    for i, ch in enumerate(narration):
        if ch in BREAK_CHARS and not (ch in ",.!?;:" and latin_next(i)):
            if i > start:
                spans.append((start, i))
            start = i + 1
    if start < len(narration):
        spans.append((start, len(narration)))
    out = []
    for a, b in spans:
        # trim spaces
        while a < b and narration[a] in STRIP_CHARS and not (narration[a] == "." and latin_next(a)):
            a += 1
        while b > a and narration[b - 1] in STRIP_CHARS:
            b -= 1
        if a >= b:
            continue
        out.extend(_split_long(narration, a, b, max_units, cuts or set()))
    return out


def _trim(s: str, a: int, b: int) -> tuple[int, int]:
    while a < b and s[a].isspace():
        a += 1
    while b > a and s[b - 1].isspace():
        b -= 1
    return a, b


def _split_long(s: str, a: int, b: int, max_units: float, cuts: set[int]) -> list[tuple[int, int]]:
    a, b = _trim(s, a, b)
    if text_width(s[a:b]) <= max_units:
        return [(a, b)]
    parts = max(2, int(text_width(s[a:b]) // max_units) + 1)
    target = text_width(s[a:b]) / parts
    cut, acc = None, 0.0
    best = None
    for i in range(a, b):
        acc += text_width(s[i])
        if i + 1 >= b:
            break
        # never cut inside a Latin word or number
        # never cut inside Latin text, including "git branch feature" across spaces
        left = s[a:i + 1].rstrip()
        right = s[i + 1:b].lstrip()
        if left and right and left[-1].isascii() and left[-1].isalnum() and right[0].isascii() and right[0].isalnum():
            continue
        # a caption never starts with a particle (了 的 着 …)
        if s[i + 1] in "了的着过吗呢吧啊们地得":
            continue
        # only between spoken words (or at a space)
        if cuts and (i + 1) not in cuts and not s[i].isspace() and not s[i + 1].isspace():
            continue
        d = abs(acc - target)
        if best is None or d < best:
            best, cut = d, i + 1
    if cut is None:
        return [(a, b)]
    return _split_long(s, a, cut, max_units, cuts) + _split_long(s, cut, b, max_units, cuts)


def _local_batch(project: Path, cfg: dict, jobs: list[dict]) -> None:
    engine = cfg["engine"]
    paths = ENGINES[engine][0]()
    spec = {"repo": str(paths["repo"]), "model_dir": cfg["model"], **{k: v for k, v in cfg.items() if k not in ("engine", "model", "preset")},
            "min_match": float(cfg.get("min_match", 0.9)), "jobs": jobs}
    jp = project / ".hyperframes" / f"{engine}-jobs.json"
    jp.parent.mkdir(parents=True, exist_ok=True)
    jp.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  {engine}: {len(jobs)} paragraph(s) on {Path(cfg['model']).name}", flush=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONWARNINGS="ignore")
    r = subprocess.run([str(paths["py"]), str(HERE / ENGINES[engine][1]), str(jp)], env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in r.stdout.splitlines():
        if line.startswith(("ok ", "retry ")):
            print("   " + line)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        die(f'{engine} failed (see above); set voice.engine to "edge" to fall back')


def tts_text(text: str) -> str:
    """What the engine reads: the scene as one paragraph; a forced caption break '|' (stored as \n)
    becomes a comma so the engine pauses there. Same length, so char positions still line up."""
    return text.replace("\n", "，")


def cmd_voice(args) -> None:
    project = Path(args.dir).resolve()
    data = load_script(project)
    cfg = voice_cfg(data)
    tm = {"lead_in": 0.3, "gap": 0.25, "tail": 1.2, **(data.get("timing") or {})}
    max_units = float(data.get("caption_max_chars", 10))
    vdir = project / "assets" / "voice"
    vdir.mkdir(parents=True, exist_ok=True)
    ext = "mp3" if cfg["engine"] == "edge" else "wav"

    # 1. synthesise what is missing (cached per scene by text + voice settings)
    texts, pending, fresh, keys = {}, [], set(), {}
    for sc in data["scenes"]:
        # "|" in narration forces a caption break there; it is spoken as a short pause
        text = sc["narration"].strip().replace("|", "\n")
        texts[sc["id"]] = text
        key = hashlib.sha1(json.dumps([text, cfg], ensure_ascii=False).encode()).hexdigest()[:12]
        keys[sc["id"]] = key
        audio, wj = vdir / f"{sc['id']}.raw.{ext}", vdir / f"{sc['id']}.words.json"
        meta = json.loads(wj.read_text(encoding="utf-8")) if wj.exists() else {}
        if audio.exists() and meta.get("key") == key and not args.force:
            continue
        fresh.add(sc["id"])
        if cfg["engine"] == "edge":
            print(f"  edge-tts {sc['id']} ({len(text)} chars)", flush=True)
            for attempt in range(3):
                try:
                    words = asyncio.run(_tts(text, cfg, audio))
                    break
                except Exception as e:  # network hiccups are common
                    if attempt == 2:
                        die(f"edge-tts failed for {sc['id']}: {e}")
            wj.write_text(json.dumps({"key": key, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
        else:
            pending.append({"id": sc["id"], "key": key, "wav": str(audio), "words": str(wj), "text": tts_text(text)})
    if pending:
        _local_batch(project, cfg, pending)
        for j in pending:  # stamp the cache key
            wp = Path(j["words"])
            meta = json.loads(wp.read_text(encoding="utf-8"))
            meta["key"] = j["key"]
            wp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    pp = pace_cfg(data)
    cfg["min_match"] = float(pp["min_match"])
    paced = cfg["engine"] != "edge" and pp.get("enabled", True)
    pace_rep = pace_scenes(project, cfg, texts, vdir, pp) if paced else {}
    if paced:  # after speed / atempo / pause edits: does Whisper still hear every word?
        heard = listen(project, cfg, {s: (vdir / f"{s}.paced.wav", texts[s]) for s in texts})
        for s, h in heard.items():
            pace_rep[s]["heard"] = h
        # a scene Whisper no longer understands after pacing is re-synthesised with another seed and paced again,
        # up to voice.pace.relisten times; still unclear -> stop with the sentences it got wrong
        mm = float(pp["min_match"])
        low = lambda: [s for s in texts if (pace_rep[s].get("heard") or {}).get("match", 1.0) < mm]  # noqa: E731
        for k in range(1, int(pp.get("relisten", 4)) + 1):
            bad = low()
            if not bad:
                break
            jobs = [{"id": s, "wav": str(vdir / f"{s}.raw.wav"), "words": str(vdir / f"{s}.words.json"), "text": tts_text(texts[s]),
                     "seed": int(cfg["seed"]) + 1000 * k + 17} for s in bad]
            scores = ", ".join(f"{s} {pace_rep[s]['heard']['match']:.2f}" for s in bad)
            print(f"  listen: {scores} < {mm:.2f} after pacing: re-synthesising with seed {jobs[0]['seed']} ({k}/{int(pp.get('relisten', 4))})")
            _local_batch(project, cfg, jobs)
            for j in jobs:
                wp = Path(j["words"])
                meta = json.loads(wp.read_text(encoding="utf-8"))
                meta.update({"key": keys[j["id"]], "seed": j["seed"], "base_seed": j["seed"]})
                wp.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
            pace_rep = pace_scenes(project, cfg, texts, vdir, pp)
            heard = listen(project, cfg, {s: (vdir / f"{s}.paced.wav", texts[s]) for s in texts})
            for s, h in heard.items():
                pace_rep[s]["heard"] = h
        if low():
            print_pace(pace_rep, pp)
            lines = []
            for s in low():
                h = pace_rep[s]["heard"]
                a, b = [c for c in texts[s].lower() if c.strip() and c not in PUNCT], [c for c in h["text"].lower() if c.strip() and c not in PUNCT]
                for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
                    if op != "equal":
                        lines.append(f"    {s}: 「{''.join(a[i1:i2])}」 heard as 「{''.join(b[j1:j2])}」")
            die(f"Whisper still mishears {', '.join(low())} (match < {mm:.2f}) after {int(pp.get('relisten', 4))} re-syntheses:" + chr(10)
                + chr(10).join(lines) + chr(10) + "  reword those sentences (spell out English words, split long ones) or try another voice.preset")

    # post-process every scene (de-ess + high-frequency cut); cheap, so always re-run
    pc = post_cfg(data)
    for sc in data["scenes"]:
        src = vdir / (f"{sc['id']}.paced.wav" if paced else f"{sc['id']}.raw.{ext}")
        post_process(src, vdir / f"{sc['id']}.{ext}", pc)

    # 2. lay out the film on the voice and time captions + cues
    scenes_out, captions, cursor = [], [], 0.0
    n = len(data["scenes"])
    for i, sc in enumerate(data["scenes"]):
        text = texts[sc["id"]]
        audio, wj = vdir / f"{sc['id']}.{ext}", vdir / f"{sc['id']}.words.json"
        meta = json.loads(wj.read_text(encoding="utf-8"))
        dur = probe_duration(audio)
        scene_start = cursor
        # paced clips carry room-tone lead/tail (tail = voice_gap - lead): they abut at scene changes, so there
        # is no digital silence between scenes and every scene change is voice_gap from word to word
        audio_start = scene_start + (tm["lead_in"] if i == 0 else (0.0 if paced else 0.1))
        audio_end = audio_start + dur
        gap = 0.0 if paced else tm["gap"]
        scene_end = audio_end + (tm["tail"] if i == n - 1 else gap)
        cursor = scene_end
        offset = audio_start - scene_start   # scene-local time of the voice's 0

        words = meta["paced_words"] if paced else meta["words"]  # paced word times follow pauses/speed/atempo
        ct, cuts = char_times(text, words)
        cues = {}
        for cue in sc.get("cues", []):
            idx = text.lower().find(cue.lower())
            if idx < 0:
                print(f"  ! cue '{cue}' not found in narration of {sc['id']}", file=sys.stderr)
                continue
            cues[cue] = round(offset + ct[idx][0], 2)
        for a, b in split_phrases(text, max_units, cuts):
            captions.append({"scene": sc["id"], "text": text[a:b],
                             "start": round(audio_start + ct[a][0], 3),
                             "end": round(audio_start + ct[b - 1][1], 3)})
        scenes_out.append({"id": sc["id"], "start": round(scene_start, 3),
                           "duration": round(scene_end - scene_start, 3),
                           "voice": {"src": f"assets/voice/{sc['id']}.{ext}",
                                     "start": round(audio_start, 3), "duration": round(dur, 3),
                                     "local_start": round(offset, 3),
                                     **({"pace": {k: pace_rep[sc["id"]][k] for k in ("artic", "dev", "sentence_dev", "rate", "speed", "seed", "tempo")}}
                                        if paced else {})},
                           "cues": cues})

    # caption holds: bridge short gaps so text doesn't flicker, keep a minimum on-screen time
    for c in captions:
        c["start"] = round(max(c["start"] - 0.05, 0.1), 3)
    for j, c in enumerate(captions):
        nxt = captions[j + 1]["start"] if j + 1 < len(captions) else None
        end = max(c["end"] + 0.15, c["start"] + 0.6)
        if nxt is not None:
            end = nxt if nxt - end < 0.35 else end
            end = min(end, nxt)
        c["end"] = round(end, 3)

    total = round(cursor, 3)
    chars = sum(speech_units(t) for t in texts.values())
    speech = sum(s["voice"]["duration"] for s in scenes_out)
    timing = {"width": W, "height": H, "fps": FPS, "duration": total,
              "voice": cfg, "scenes": scenes_out, "captions": captions}
    (project / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ timing.json: {n} scenes, {len(captions)} caption groups, {total:.1f}s, "
          f"{cfg['engine']}{' / ' + cfg['preset'] if cfg.get('preset') else ''}, {chars / max(speech, 0.1):.1f} 字/秒, "
          f"post {'on' if pc.get('enabled', True) else 'off'}")
    if paced:
        print_pace(pace_rep, pp)
    for s in scenes_out:
        cues = ", ".join(f"{k}@{v}s" for k, v in s["cues"].items())
        print(f"  {s['id']:<14} start {s['start']:>6.2f}  len {s['duration']:>5.2f}  voice@{s['voice']['local_start']:.2f}  {cues}")


# --------------------------------------------------------------------------- fonts

def find_cjk_font(download: bool = True) -> Path | None:
    env = os.environ.get("EV_FONT")
    if env and Path(env).exists():
        return Path(env)
    cands = []
    if os.name == "nt":
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"
        for d in (fonts, local):
            cands += [d / "NotoSansSC-VF.ttf", d / "NotoSansSC[wght].ttf", d / "SourceHanSansSC-VF.ttf"]
    cands += [Path(p) for p in glob.glob("/usr/share/fonts/**/NotoSansSC*.ttf", recursive=True)]
    cands += [Path(p) for p in glob.glob("/usr/share/fonts/**/NotoSansCJKsc-*.otf", recursive=True)]
    cands += [Path(p) for p in glob.glob(str(Path.home() / "Library/Fonts/NotoSansSC*.ttf"))]
    cands += [Path(p) for p in glob.glob("/Library/Fonts/NotoSansSC*.ttf")]
    cands.append(CACHE / "fonts" / "NotoSansSC-VF.ttf")
    for c in cands:
        if c.exists():
            return c
    if not download:
        return None
    try:
        return stylelib.font_path("noto-sans-sc")   # GitHub release fonts-v1 (SHA-256 checked), Google Fonts as mirror
    except stylelib.StyleError as e:
        die(str(e))


def collect_text(project: Path) -> str:
    parts = [json.dumps(json.loads((project / "script.json").read_text(encoding="utf-8")), ensure_ascii=False)]
    for f in list((project / "compositions").glob("*.html")) + [project / "cover" / "index.html", project / "styles.css"]:
        if f.exists():
            parts.append(html.unescape(f.read_text(encoding="utf-8")))
    return "".join(parts)


FONT_ROLES = {"body": "EV Sans", "title": "EV Title", "caption": "EV Caption"}


def font_files(data: dict) -> dict:
    """role -> (CSS family, font id, file in assets/fonts). The body font keeps the old name zh.woff2."""
    f = data["_style"]["fonts"]
    body = f["body"]
    return {role: (fam, f.get(role) or body, "zh.woff2" if (f.get(role) or body) == body else f"{f.get(role)}.woff2")
            for role, fam in FONT_ROLES.items()}


def font_faces(data: dict, base: str = "assets/fonts/") -> str:
    """@font-face for the three families; weight range 100..900 so a single-weight face is never faux-bolded."""
    return "\n".join(f'      @font-face {{ font-family: "{fam}"; src: url("{base}{fn}") format("woff2"); font-weight: 100 900; font-display: block; }}'
                     for fam, _, fn in font_files(data).values())


def build_font(project: Path, data: dict | None = None) -> None:
    try:
        from fontTools import subset
    except ImportError:
        die("pip install fonttools brotli")
    data = data or load_script(project)
    chars = set(collect_text(project))
    chars |= set(chr(c) for c in range(0x20, 0x7F))
    chars |= set("，。！？；：、“”‘’（）《》【】—…·%+-×÷→←↑↓✓✗")
    files = {fn: fid for _, fid, fn in font_files(data).values()}
    for fn, fid in files.items():
        try:
            src = find_cjk_font() if fid == "noto-sans-sc" else stylelib.font_path(fid)
        except stylelib.StyleError as e:
            die(str(e))
        out = project / "assets" / "fonts" / fn
        out.parent.mkdir(parents=True, exist_ok=True)
        stamp = out.with_suffix(".chars")
        sig = hashlib.sha1(("".join(sorted(chars)) + str(src)).encode()).hexdigest()
        cover_font = project / "cover" / "assets" / "fonts" / fn
        fresh = out.exists() and stamp.exists() and stamp.read_text() == sig
        if not fresh:
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["*"]
            opts.name_IDs = ["*"]
            opts.notdef_outline = True
            font = subset.load_font(str(src), opts)
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(chars))
            sub.subset(font)
            subset.save_font(font, str(out), opts)
            stamp.write_text(sig)
            print(f"  font subset: {len(chars)} glyphs from {src.name} ({stylelib.fonts()[fid]['license']}) -> assets/fonts/{fn} ({out.stat().st_size // 1024} KB)")
        if (project / "cover").is_dir() and (not fresh or not cover_font.exists()):
            cover_font.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(out, cover_font)


# --------------------------------------------------------------------------- build

THEME_DEFAULT = {"bg": "#0b1020", "bg2": "#121a33", "ink": "#eef2ff", "muted": "#8e97b8",
                 "primary": "#4f8cff", "accent": "#ff7a45", "good": "#3ddc97", "bad": "#ff5d6c", "warn": "#ffc94d"}
# Safe area for Douyin + Xiaohongshu organic posts on 1080x1920 (references/design-system.md):
# top 240, bottom edge y 1520 (bottom 400 is caption/author/buttons), left 65,
# right edge x 1015 above y 780 and x 880 below it (the action-button column).
SAFE = {"top": 240, "bottom": 1520, "left": 65, "right_top": 1015, "left_low": 200, "right_low": 880, "rail_y": 780}
CENTRE_X, CENTRE_TOL = 540, 12
MIN_VISUAL_W = 680   # every scene's main visual is centred on the frame's middle line
COL_X, COL_W = 200, 680          # captions / progress column below y 780: x 200..880, centred, clear of the button rail
TITLE_X, TITLE_W = 80, 920       # chip + title band (above the rail, centred on the frame)
CAP_X, CAP_W, CAP_Y = 200, 680, 1318
PROG_Y = 1478
# Frame 0 is the cover: Xiaohongshu / Douyin show the film's first frame when no cover image is uploaded, and the
# 小红书 two-column feed crops its middle 3:4 (1080x1440, y 240..1680). The opening scene's chip (栏目 · 第 N 期),
# title and main visual are all on screen at frame 0 (EVKit.enter on that scene, see ev-kit.js coverFrame).
COVER_BAND = (240, 1680)


def cover_on(data: dict) -> bool:
    """Frame 0 = cover composition (default for every brand and format); script.json "cover_frame": false turns it off."""
    return data.get("cover_frame", True) is not False


def cover_chip(data: dict, scene: dict) -> str:
    """The opening scene's chip carries the episode number: script.json "episode": 4 -> '一分钟讲清 · 第 4 期'."""
    ch = scene.get("chapter", "")
    ep = data.get("episode")
    if ep and ch and "期" not in ch:
        ch = f"{ch} · 第 {ep} 期"
    return ch


def theme_vars(theme: dict) -> str:
    keys = {**THEME_DEFAULT, **(theme or {})}
    return " ".join(f"--{k}: {v};" for k, v in keys.items())


def em_html(text: str) -> str:
    """*word* -> accent, newline -> <br>."""
    t = html.escape(text)
    t = re.sub(r"\*([^*]+)\*", r'<em class="ev-em">\1</em>', t)
    return t.replace("\n", "<br />")


def fit_size(text: str, width: int, base: int, minimum: int) -> int:
    longest = max((text_width(line.replace("*", "")) for line in text.split("\n")), default=1)
    return max(minimum, min(base, int(width / max(longest, 1) / 1.02)))


def copy_kit(project: Path) -> None:
    dst = project / "assets" / "kit"
    dst.mkdir(parents=True, exist_ok=True)
    for f in (TEMPLATES / "kit").glob("*"):
        shutil.copy(f, dst / f.name)


def style_json(data: dict, ids: list[str]) -> str:
    st = data["_style"]
    return json.dumps({"name": st["name"], "reveal": st["reveal"], "layout": st["layout"], "transitions": st["transitions"],
                       "sketch": st.get("sketch", False), "paper": st.get("paper", False),
                       "scenes": stylelib.scene_transitions(st, ids),
                       "cover": ids[0] if ids and cover_on(data) else None}, ensure_ascii=False)


def render_index(data: dict, timing: dict, shared_css: str = "") -> str:
    st = data["_style"]
    css = stylelib.pack_css(st)
    lay = f"lay-{st['layout']}"
    dx, dy = (st.get("drift") or [0, 0])[:2]
    hosts, audios = [], []
    for z, s in enumerate(timing["scenes"], start=1):
        hosts.append(f"""      <div id="{s['id']}" data-composition-id="{s['id']}" data-composition-src="compositions/{s['id']}.html"
        data-start="{s['start']}" data-duration="{s['duration']}" data-track-index="1" data-track-kind="graphics"
        data-width="{W}" data-height="{H}" style="z-index: {10 + z}"></div>""")
        v = s["voice"]
        audios.append(f"""      <audio id="vo-{s['id']}" src="{v['src']}" data-start="{v['start']}" data-duration="{v['duration']}" data-track-index="5" data-volume="1"></audio>""")
    title = html.escape(data.get("title", ""))
    dur = timing["duration"]
    return f"""<!doctype html>
<!-- GENERATED by ev.py build from script.json + timing.json. Edit those, styles.css or compositions/<scene>.html, not this file. -->
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <link rel="stylesheet" href="assets/kit/ev-kit.css" />
    <script>window.EV_STYLE = {style_json(data, [s['id'] for s in timing['scenes']])};</script>
    <script src="assets/kit/ev-kit.js"></script>
    <style>
{font_faces(data)}
      :root {{ {theme_vars(data.get('theme'))} }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: var(--bg); }}
      #root {{ position: relative; width: 100%; height: 100%; font-family: "EV Sans", sans-serif; color: var(--ink); }}
      /* declared inline so the HyperFrames compiler bundles the mono face (it does not scan linked sheets) */
      .ev-code, .ev-ref, .ev-head, .ev-commit, .ev-mono {{ font-family: "JetBrains Mono", "EV Sans", monospace; }}
      /* ---- style pack '{st['name']}' ({st['label']}), layout {st['layout'] + 1}: background layers #ground / #grid / #vignette
         (decoration, never text) + component styling. Source: templates/styles/{st['name']}.css ---- */
{css.get('index', '')}
      /* ---- styles.css (shared by every scene) ---- */
{shared_css}
    </style>
  </head>
  <body class="{lay}">
    <div id="root" class="ev-s-{st['name']} {lay}" data-composition-id="main" data-start="0" data-duration="{dur}" data-width="{W}" data-height="{H}" data-fps="{FPS}">
      <div id="ground"></div>
      <div id="grid"></div>
      <div id="vignette"></div>
{chr(10).join(hosts)}
      <div id="chrome" data-composition-id="chrome" data-composition-src="compositions/chrome.html" data-start="0" data-duration="{dur}"
        data-track-index="2" data-track-kind="graphics" data-width="{W}" data-height="{H}" style="z-index: 90"></div>
      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{dur}"
        data-track-index="3" data-track-kind="captions" data-width="{W}" data-height="{H}" style="z-index: 100"></div>
{chr(10).join(audios)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      // slow camera drift of the decoration layer across the whole film (a constant move, not a loop)
      tl.fromTo("#grid", {{ x: 0, y: 0 }}, {{ x: {dx}, y: {dy}, duration: {dur}, ease: "none" }}, 0);
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


def render_chrome(data: dict, timing: dict) -> str:
    """Per-scene chapter chip + title (top), progress bar (bottom edge of the safe band)."""
    dur = timing["duration"]
    sty = data["_style"]
    ty = sty["type"]
    tin = sty.get("title_in", "blur")
    els, tw = [], []
    chapters = [sc.get("chapter", "") for sc in data["scenes"]]
    for sc, ts in zip(data["scenes"], timing["scenes"]):
        sid, t0, t1 = sc["id"], ts["start"], ts["start"] + ts["duration"]
        title = sc.get("title", "")
        hero = bool(sc.get("hero"))
        chip = cover_chip(data, sc) if t0 == 0 else sc.get("chapter", "")
        if chip:
            els.append(f'    <div id="ch-{sid}" class="chip-row"><span class="ev-chip">{em_html(chip)}</span></div>')
            if t0 == 0:  # frame 0 is the thumbnail: the first scene's chrome is already on screen
                tw.append(f'    tl.set("#ch-{sid}", {{ opacity: 1 }}, 0);')
            else:
                tw.append(f'    tl.fromTo("#ch-{sid}", {{ opacity: 0, y: -16 }}, {{ opacity: 1, y: 0, duration: 0.35, ease: "expo.out" }}, {t0 + 0.05:.3f});')
            tw.append(f'    tl.to("#ch-{sid}", {{ opacity: 0, duration: 0.2, ease: "power2.in" }}, {t1 - 0.22:.3f});')
        if title and ty.get("show_title", True) is not False:   # bold: the scene's big sentence is drawn by EVKit.punch
            size = fit_size(title, TITLE_W, int(ty.get("hero", 116)) if hero else int(ty.get("h1", 84)), 56)
            cls = "ttl hero" if hero else "ttl"
            els.append(f'    <h1 id="tt-{sid}" class="{cls}" style="font-size:{size}px">{em_html(title)}</h1>')
            if t0 == 0:
                tw.append(f'    tl.set("#tt-{sid}", {{ opacity: 1 }}, 0);')
            elif tin == "write":   # whiteboard: the title is written in left to right
                tw.append(f'    tl.fromTo("#tt-{sid}", {{ opacity: 1, clipPath: "inset(-20% 100% -40% -4%)" }}, {{ clipPath: "inset(-20% -4% -40% -4%)", duration: 0.7, ease: "power1.inOut" }}, {t0 + 0.1:.3f});')
            elif tin == "float":
                tw.append(f'    tl.fromTo("#tt-{sid}", {{ opacity: 0, y: 26 }}, {{ opacity: 1, y: 0, duration: 0.6, ease: "power3.out" }}, {t0 + 0.1:.3f});')
            elif tin == "slam":
                tw.append(f'    tl.fromTo("#tt-{sid}", {{ opacity: 0, scale: 1.45 }}, {{ opacity: 1, scale: 1, duration: 0.22, ease: "power4.out" }}, {t0 + 0.04:.3f});')
            else:
                tw.append(f'    tl.fromTo("#tt-{sid}", {{ opacity: 0, filter: "blur(10px)", y: 18 }}, {{ opacity: 1, filter: "blur(0px)", y: 0, duration: 0.4, ease: "expo.out" }}, {t0 + 0.1:.3f});')
            if tin == "slam":
                tw.append(f'    tl.to("#tt-{sid}", {{ opacity: 0, scale: 0.9, duration: 0.12, ease: "power2.in" }}, {t1 - 0.14:.3f});')
            else:
                tw.append(f'    tl.to("#tt-{sid}", {{ opacity: 0, filter: "blur(10px)", duration: 0.22, ease: "power2.in" }}, {t1 - 0.24:.3f});')
    # progress: one segment per scene, filled linearly
    segs, x, gap = [], COL_X, 8
    usable = COL_W - gap * (len(timing["scenes"]) - 1)
    for ts in timing["scenes"]:
        w = usable * ts["duration"] / dur
        segs.append((x, w, ts["start"], ts["duration"]))
        x += w + gap
    for i, (x, w, st, d) in enumerate(segs):
        els.append(f'    <div class="seg" style="left:{x:.1f}px;width:{w:.1f}px"><div id="pf-{i}" class="fill"></div></div>')
        tw.append(f'    tl.fromTo("#pf-{i}", {{ scaleX: 0 }}, {{ scaleX: 1, duration: {d:.3f}, ease: "none" }}, {st:.3f});')
    if cover_on(data):   # frame 0 is the cover: the progress bar fades in after it
        tw.append('    tl.fromTo(".seg", { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power1.out" }, 0.35);')
    return f"""<!-- GENERATED by ev.py build from script.json (scene chapter/title) + timing.json. -->
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; font-family: "EV Sans", sans-serif; }}
    .chip-row {{ position: absolute; left: {TITLE_X}px; width: {TITLE_W}px; top: 262px; display: flex; justify-content: center; opacity: 0; }}
    .ttl {{ position: absolute; left: {TITLE_X}px; width: {TITLE_W}px; top: 334px; text-align: center; font-family: "EV Title", "EV Sans", sans-serif;
      font-weight: {ty.get("title_weight", 900)}; line-height: 1.15; letter-spacing: -0.01em; color: var(--title-ink, var(--ink)); opacity: 0;
      text-shadow: var(--title-shadow, 0 6px 30px rgba(0,0,0,0.45)); white-space: nowrap; }}
    .ttl.hero {{ top: 334px; line-height: 1.12; }}
    .seg {{ position: absolute; top: {PROG_Y}px; height: 8px; border-radius: 4px; background: var(--prog-track, rgba(255,255,255,0.12)); overflow: hidden; }}
    .seg .fill {{ width: 100%; height: 100%; background: linear-gradient(90deg, var(--primary), var(--accent)); transform-origin: 0 50%; }}
    /* style pack '{sty["name"]}' (templates/styles/{sty["name"]}.css, section chrome) */
{stylelib.pack_css(sty).get("chrome", "")}
  </style>
  <div id="root" class="lay-{sty["layout"]}" data-composition-id="chrome" data-width="{W}" data-height="{H}" data-layout-allow-overlap>
{chr(10).join(els)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tw)}
    window.__timelines["chrome"] = tl;
  </script>
</template>
"""


def render_captions(data: dict, timing: dict) -> str:
    style = data.get("captions") or {}
    st = data["_style"]
    size = int(style.get("font_size", st["type"].get("caption", 60)))
    weight = int(style.get("font_weight", st["type"].get("caption_weight", 800)))
    groups, tweens = [], []
    for i, c in enumerate(timing["captions"]):
        gid = f"cap-{i}"
        groups.append(f'    <div id="{gid}" class="cap"><span>{html.escape(c["text"])}</span></div>')
        s, e = c["start"], c["end"]
        fi = round(min(0.12, max(0.02, (e - s) * 0.4)), 3)   # very short groups: the fades never overlap
        fo = round(min(0.08, max(0.02, (e - s) * 0.3)), 3)
        tweens.append(
            f'    tl.fromTo("#{gid}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: {fi}, ease: "power3.out" }}, {s});\n'
            f'    tl.to("#{gid}", {{ opacity: 0, duration: {fo}, ease: "power2.in" }}, {round(max(e - fo, s + fi), 3)});\n'
            f'    tl.set("#{gid}", {{ opacity: 0, visibility: "hidden" }}, {e});')
    return f"""<!-- GENERATED by ev.py build from timing.json. Restyle via script.json "captions", not here. -->
<template>
  <style>
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    /* caption band: just above the platforms' bottom overlay (safe bottom y {SAFE['bottom']}), x {CAP_X}..{CAP_X + CAP_W} */
    .cap {{ position: absolute; left: {CAP_X}px; width: {CAP_W}px; top: {CAP_Y}px; height: 140px;
      display: flex; align-items: center; justify-content: center; text-align: center; opacity: 0; overflow: visible; }}
    .cap span {{ font-family: "EV Caption", "EV Sans", sans-serif; font-weight: {weight}; font-size: {size}px; line-height: 1.25;
      color: {style.get('color', 'var(--cap-ink, #ffffff)')}; padding: 10px 26px; border-radius: 16px;
      background: {style.get('box', 'var(--cap-bg, rgba(8,12,26,0.72))')}; border: 2px solid var(--cap-line, rgba(255,255,255,0.10));
      box-shadow: var(--cap-shadow, 0 10px 30px rgba(0,0,0,0.35)); }}
    /* style pack '{st["name"]}' (templates/styles/{st["name"]}.css, section captions) */
{stylelib.pack_css(st).get("captions", "")}
  </style>
  <div id="root" data-composition-id="captions" data-width="{W}" data-height="{H}">
{chr(10).join(groups)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tweens)}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def render_stub(scene: dict, tscene: dict, data: dict) -> str:
    tpl = (TEMPLATES / "scene.html").read_text(encoding="utf-8")
    cues = "\n".join(f"       {k}: {v}s" for k, v in tscene["cues"].items()) or "       (no cues)"
    return (tpl.replace("__ID__", scene["id"])
               .replace("__DURATION__", str(tscene["duration"]))
               .replace("__VOICE_AT__", str(tscene["voice"]["local_start"]))
               .replace("__CUES__", cues)
               .replace("__HERO__", " hero" if scene.get("hero") else "")
               .replace("__NARRATION__", html.escape(scene["narration"]))
               .replace("__VISUAL__", html.escape(scene.get("visual", ""))))


def cmd_build(args) -> None:
    project = Path(args.dir).resolve()
    data = load_script(project)
    tp = project / "timing.json"
    if not tp.exists():
        die("timing.json missing: run ev.py voice first")
    timing = json.loads(tp.read_text(encoding="utf-8"))
    if [s["id"] for s in timing["scenes"]] != [s["id"] for s in data["scenes"]]:
        die("scenes in script.json changed since the last voice run: run ev.py voice again")
    comp = project / "compositions"
    comp.mkdir(exist_ok=True)
    for sc, ts in zip(data["scenes"], timing["scenes"]):
        f = comp / f"{sc['id']}.html"
        if not f.exists():
            f.write_text(render_stub(sc, ts, data), encoding="utf-8")
            print(f"  stub compositions/{sc['id']}.html")
    copy_kit(project)
    (comp / "captions.html").write_text(render_captions(data, timing), encoding="utf-8")
    (comp / "chrome.html").write_text(render_chrome(data, timing), encoding="utf-8")
    css = project / "styles.css"
    shared = css.read_text(encoding="utf-8") if css.exists() else ""
    (project / "index.html").write_text(render_index(data, timing, shared), encoding="utf-8")
    build_font(project, data)
    st = data["_style"]
    if fmtlib.describe(data):
        print(f"  {fmtlib.describe(data)}")
    print(f"  {stylelib.describe(st)}")
    print("  transitions: " + ", ".join(f"{k} {v}" for k, v in stylelib.scene_transitions(st, [s['id'] for s in timing['scenes']]).items())
          + "  (scenes that call EVKit.enter(tl, stage) without a kind)")
    if not isinstance(data.get("style"), (str, dict)) or not data.get("style"):
        rec, _ = stylelib.recommend(stylelib.topic_text(data))
        print(f"  (script.json has no \"style\": kept {st['name']}; for this topic the recommended pack is {rec}: \"style\": \"{rec}\")")
    for m in cover_script_issues(data):
        print(f"  ! cover frame: {m}")
    print(f"✓ index.html ({timing['duration']}s, {len(timing['scenes'])} scenes) + chrome + captions")


def cover_script_issues(data: dict) -> list[str]:
    """What frame 0 needs from script.json to work as the cover."""
    if not cover_on(data):
        return []
    sc, out = data["scenes"][0], []
    if not sc.get("hero"):
        out.append(f"the first scene '{sc['id']}' is not \"hero\": true (the cover layout: big title + main visual)")
    if not sc.get("chapter"):
        out.append(f"the first scene '{sc['id']}' has no chapter: the cover chip is 「栏目」 · 第 N 期")
    elif data.get("brand") and not data.get("episode") and "期" not in sc["chapter"]:
        out.append("no \"episode\" in script.json: the cover chip shows no 第 N 期")
    if not sc.get("title"):
        out.append(f"the first scene '{sc['id']}' has no title: the cover headline (what you get from the video) goes there")
    return out


# --------------------------------------------------------------------------- cover / render

COVER_STYLE = re.compile(r'<style id="ev-style">.*?</style>\s*<script id="ev-style-js">.*?</script>', re.S)


def cover_style(data: dict) -> str:
    """The style pack's block in cover/index.html (fonts, colours, background, components), regenerated by ev.py cover."""
    st = data["_style"]
    css = stylelib.pack_css(st)
    return (f'<style id="ev-style">\n      /* GENERATED by ev.py cover from style pack \'{st["name"]}\' ({st["label"]}); edits here are overwritten.\n'
            f'         Change the look with script.json style / theme; put your own cover CSS in the next style block. */\n'
            f'{font_faces(data)}\n      :root {{ {theme_vars(data.get("theme"))} }}\n'
            f'      #title {{ font-family: "EV Title", "EV Sans", sans-serif; font-weight: {st["type"].get("title_weight", 900)}; }}\n'
            f'{css.get("index", "")}\n{css.get("cover", "")}\n    </style>\n'
            f'    <script id="ev-style-js">window.EV_STYLE = {style_json(data, [])}; document.documentElement.classList.add("lay-{st["layout"]}");</script>')


def cmd_cover(args) -> None:
    project = Path(args.dir).resolve()
    data = load_script(project)
    out = project / "out"
    out.mkdir(exist_ok=True)
    video = out / "video.mp4"
    if not args.html and cover_on(data):
        # frame 0 is the cover: the covers for uploading separately are that same frame, so the two always match
        if not video.exists():
            die("out/video.mp4 missing: run ev.py render first (the covers are its first frame), or ev.py cover --html")
        first_frame_previews(project, video)
        shutil.copy(out / "first-frame-9x16.png", out / "cover-9x16.png")
        shutil.copy(out / "first-frame-3x4.png", out / "cover-3x4.png")
        print(f"✓ {out / 'cover-9x16.png'}\n✓ {out / 'cover-3x4.png'}  (the film's first frame; --html renders cover/index.html instead)")
        return
    build_font(project, data)
    cdir = project / "cover"
    copy_kit(cdir)
    if not (cdir / "index.html").exists():
        die("cover/index.html missing (ev.py init creates it from templates/cover.html)")
    ci = cdir / "index.html"
    src = ci.read_text(encoding="utf-8")
    block = cover_style(data)
    if COVER_STYLE.search(src):
        src = COVER_STYLE.sub(lambda _m: block, src, count=1)
    else:  # a cover from before style packs: its own <style> comes later and keeps its look
        src = src.replace("<style>", block + "\n    <style>", 1)
    ci.write_text(src, encoding="utf-8")
    tmp = cdir / ".hyperframes" / "cover.mp4"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    hf(cdir, ["render", "--quality", "delivery", "--quiet", "-o", str(tmp)])
    ff, _ = find_ffmpeg()
    full, crop = out / "cover-9x16.png", out / "cover-3x4.png"
    subprocess.run([ff, "-y", "-v", "error", "-ss", "0.5", "-i", str(tmp), "-frames:v", "1", str(full)], check=True)
    # 小红书 feed shows 3:4: crop the middle 1080x1440 band (cover.html keeps its content there)
    subprocess.run([ff, "-y", "-v", "error", "-i", str(full), "-vf", "crop=1080:1440:0:240", str(crop)], check=True)
    print(f"✓ {full}\n✓ {crop}")


def cmd_render(args) -> None:
    project = Path(args.dir).resolve()
    cmd_build(args)
    # HyperFrames' --safe-zone uses ad templates (bottom 35%); our audit below uses the organic-post area
    r = hf(project, ["check", "--json", "--safe-zone", "off"], check=False, capture=True)
    try:
        rep = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        print((r.stdout or "")[-2000:], (r.stderr or "")[-2000:])
        die("hyperframes check did not return JSON")
    found = []

    def walk(o):
        if isinstance(o, dict):
            if "code" in o and "severity" in o:
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(rep)
    uniq = {(f["severity"], f["code"], f.get("selector")): f for f in found}.values()
    errs = [f for f in uniq if f["severity"] == "error"]
    warns = [f for f in uniq if f["severity"] == "warning"]
    print(f"  check: {len(errs)} errors, {len(warns)} warnings (report: {rep.get('saved', {}).get('report', '-')})")
    for f in errs + warns:
        print(f"   - {f['severity']} {f['code']} {f.get('selector') or ''}: {(f.get('message') or '')[:160]}")
    lerr, lwarn = run_layout_audit(project)
    for m in lerr:
        print("   - error " + m)
    for m in lwarn:
        print("   - warning " + m)
    print(f"  layout audit: {len(lerr)} errors, {len(lwarn)} warnings")
    if (errs or lerr) and not args.force:
        die("fix check / layout errors first (or pass --force)")
    out = project / "out" / (args.output or "video.mp4")
    out.parent.mkdir(exist_ok=True)
    hf(project, ["render", "--quality", args.quality, "--quiet", "-o", str(out)])
    info = probe_video(out)
    timing = json.loads((project / "timing.json").read_text(encoding="utf-8"))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    dur = float(info["format"]["duration"])
    print(f"✓ {out}  {v['width']}x{v['height']}  {dur:.2f}s (expected {timing['duration']}s)  audio={'yes' if has_audio else 'NO'}")
    if (v["width"], v["height"]) != (W, H) or not has_audio or abs(dur - timing["duration"]) > 0.5:
        die("render does not match the project (size, audio or duration)")
    if cover_on(data_of(project)):
        first_frame_previews(project, out)   # the real frame 0: the cover when the film is posted without one
    finish_audio(project, out, data_of(project))


def data_of(project: Path) -> dict:
    return load_script(project)


def finish_audio(project: Path, out: Path, data: dict) -> None:
    """Rendered film (voice only) -> loudness-normalised <name>-voice-only.mp4 and, with music on, the
    music mix in <name>.mp4. The voice track is checked for glitches (pacing.glitches) either way."""
    import music
    import numpy as np
    ff, _ = find_ffmpeg()
    mc = music.cfg_of(data)
    tmp = project / ".hyperframes" / "audio"
    tmp.mkdir(parents=True, exist_ok=True)
    voice = tmp / "voice.wav"
    subprocess.run([ff, "-y", "-v", "error", "-i", str(out), "-vn", "-ac", "2", "-ar", str(music.SR), str(voice)], check=True)
    vo_wav = tmp / "voice-norm.wav"
    music.loudnorm(voice, vo_wav, ff, float(mc["lufs"]))
    g = pacing.glitches(pacing.load(vo_wav, ff), strict=False)   # the finished voice track, at its final level
    for _ in range(2):
        # the loudness trim can lift a syllable's tail over the line: repair the spot with a 60 ms fade, as per clip
        if not (g["onsets"] or g["endings"]):
            break
        print(f"  voice track: smoothing {len(g['onsets'])} onset(s) / {len(g['endings'])} ending(s) with 60 ms fades {g['onsets'] + g['endings']}")
        a = music._load(voice, ff)
        for t in g["endings"]:
            i1 = int((t + 0.01) * music.SR); i0 = max(0, i1 - int(0.06 * music.SR))
            a[i0:i1] *= np.linspace(1.0, 0.03, i1 - i0)[:, None]
        for t in g["onsets"]:
            i0 = max(0, int((t - 0.01) * music.SR)); i1 = i0 + int(0.06 * music.SR)
            a[i0:i1] *= np.linspace(0.03, 1.0, len(a[i0:i1]))[:, None]
        music._save(voice, a, ff)
        music.loudnorm(voice, vo_wav, ff, float(mc["lufs"]))
        g = pacing.glitches(pacing.load(vo_wav, ff), strict=False)
    print(f"  voice track: {g['count']} abrupt onsets/endings or digital silences" + (f"  {g}" if g["count"] else ""))

    def mux(wav: Path, dst: Path) -> None:
        # AAC encoding moves the loudness by a tenth or so: measure the finished file and trim until it reads the target
        part = dst.with_name(dst.stem + ".part.mp4")
        for _ in range(3):
            subprocess.run([ff, "-y", "-v", "error", "-i", str(out), "-i", str(wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(part)], check=True)
            got = music.measure_lufs(part, ff)   # ebur128, the meter the delivery check reports
            if abs(got - float(mc["lufs"])) < 0.05:
                break
            music.trim(wav, float(mc["lufs"]) - got, ff)
        os.replace(part, dst)

    vo = out.with_name(out.stem + "-voice-only.mp4")
    mux(vo_wav, vo)
    print(f"✓ {vo}  voice only, {music.measure_lufs(vo, ff):.1f} LUFS")
    if not mc.get("enabled", True):
        mux(vo_wav, out)
        print(f"✓ {out}  no music (music.enabled is false), {music.measure_lufs(out, ff):.1f} LUFS")
        return
    mixed, mixed_n = tmp / "mix.wav", tmp / "mix-norm.wav"
    info = music.mix(voice, mixed, mc, ff)
    music.loudnorm(mixed, mixed_n, ff, float(mc["lufs"]))
    mux(mixed_n, out)
    t = music.tracks().get(mc["track"], {})
    print(f"✓ {out}  music '{t.get('title', mc['track'])}' by {t.get('artist', '?')} ({t.get('license', 'own file')}), "
          f"measured {info['music_vs_voice_db']} dB vs the voice in pauses, {info['ducked_vs_voice_db']} dB while speaking, "
          f"{music.measure_lufs(out, ff):.1f} LUFS")


def cmd_keyframes(args) -> None:
    """One frame per scene from out/video.mp4 (just after its last cue lands) + a contact sheet."""
    project = Path(args.dir).resolve()
    video = project / "out" / "video.mp4"
    if not video.exists():
        die("out/video.mp4 missing: run ev.py render first")
    timing = json.loads((project / "timing.json").read_text(encoding="utf-8"))
    ff, _ = find_ffmpeg()
    kdir = project / "out" / "keyframes"
    kdir.mkdir(parents=True, exist_ok=True)
    for old in kdir.glob("*.png"):
        old.unlink()
    shots = []
    for i, s in enumerate(timing["scenes"], start=1):
        cues = sorted(s["cues"].values()) or [s["duration"] / 2]
        t = s["start"] + min(cues[-1] + 0.9, s["duration"] - 0.5)
        out = kdir / f"{i:02d}-{s['id']}.png"
        subprocess.run([ff, "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(out)], check=True)
        shots.append(out)
        print(f"  {out.name}  @ {t:.2f}s")
    # contact sheet: 4 per row at 1/3 size
    cols = 4
    rows = (len(shots) + cols - 1) // cols
    inputs, filt = [], []
    for k, f in enumerate(shots):
        inputs += ["-i", str(f)]
        filt.append(f"[{k}:v]scale=360:640[s{k}]")
    while len(shots) < rows * cols:  # pad with black
        k = len(shots)
        inputs += ["-f", "lavfi", "-i", "color=c=black:s=360x640:d=1"]
        filt.append(f"[{k}:v]null[s{k}]")
        shots.append(None)
    layout = "|".join(f"{(k % cols) * 360}_{(k // cols) * 640}" for k in range(rows * cols))
    filt.append("".join(f"[s{k}]" for k in range(rows * cols)) + f"xstack=inputs={rows * cols}:layout={layout}")
    sheet = project / "out" / "keyframes.jpg"
    subprocess.run([ff, "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-frames:v", "1", str(sheet)], check=True)
    print(f"✓ {kdir}\n✓ {sheet}")


AUDITION_TEXT = ("你有没有想过，新建一个 Git 分支，为什么一秒都不用？其实啊，它根本没有复制你的代码。"
                 "分支说白了就是一个指针，指着某一次提交。你切换分支的时候，Git 只是把 HEAD 挪过去而已。")


def cmd_voices(args) -> None:
    """Audition voice presets on the same paragraph -> <out>/<n>-<label>-<engine>.mp3 (post-processed)."""
    engine = args.engine or DEFAULT_ENGINE
    if engine not in ENGINES:
        die("--engine must be cosyvoice or indextts")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    text = args.text or AUDITION_TEXT
    presets = voice_presets()
    if args.presets:
        want = [x.strip() for x in args.presets.split(",")]
        bad = [x for x in want if x not in presets]
        if bad:
            die(f"unknown preset(s): {', '.join(bad)}; known: {', '.join(presets)}")
        presets = {k: presets[k] for k in want}
    conf = {"engine": engine}
    if args.instruct is not None:
        conf["instruct"] = args.instruct
    base = voice_cfg({"voice": {"engine": engine, engine: conf}}, engine)
    jobs = []
    for k, v in presets.items():
        job = {"id": k, "wav": str(out / f"{k}.raw.wav"), "words": str(out / f"{k}.words.json"),
               "prompt_wav": str(voice_wav(k)), "text": tts_text(text)}
        if engine == "cosyvoice":
            job["prompt_text"] = v["prompt_text"]
            job["instruct"] = args.instruct if args.instruct is not None else v.get("instruct", "")
        else:
            job["emo_vector"] = v.get("emo_vector", DEFAULT_EMO)
        jobs.append(job)
    _local_batch(out, base, jobs)
    ff, _ = find_ffmpeg()
    pc = post_cfg({})
    n_chars = len([c for c in text if c not in PUNCT])
    for i, (k, v) in enumerate(presets.items(), start=1):
        post_process(out / f"{k}.raw.wav", out / f"{k}.wav", pc)
        mp3 = out / f"{i}-{v['label'].split('（')[0]}-{k}-{engine}.mp3"
        subprocess.run([ff, "-y", "-v", "error", "-i", str(out / f"{k}.wav"), "-b:a", "160k", str(mp3)], check=True)
        d = probe_duration(mp3)
        print(f"  {mp3.name}  {d:.1f}s  {n_chars / d:.1f} 字/秒  ({v['source']}, {v['license']})")
    print(f"✓ auditions in {out}")


def audit_times(timing: dict) -> list[tuple[str, float]]:
    out = []
    for s in timing["scenes"]:
        cues = sorted(s["cues"].values()) or [s["duration"] / 2]
        out.append((s["id"], round(s["start"] + min(cues[-1] + 0.9, s["duration"] - 0.5), 2)))
    return out


SHOT_ID = re.compile(r"#ev-shot-f(\d+)-s(\d+)-n\d+")   # text-size probes EVKit puts on screenshots
MIN_SHOT_TEXT = 28                                    # same floor as readable text (HyperFrames check)


def run_layout_audit(project: Path) -> tuple[list[str], list[str]]:
    """Check each scene's key frame against the safe area and the fill rules:
    text inside the safe area (error); screenshot text >= 28px once rendered (error); main visual >= 70%
    of the frame width and no empty
    horizontal band taller than 15% of the frame inside the safe area (warning)."""
    timing = json.loads((project / "timing.json").read_text(encoding="utf-8"))
    times = audit_times(timing)
    cover = cover_on(load_script(project))
    el = project / ".hyperframes" / "layout-elements.json"
    snap = project / ".hyperframes" / "layout-audit"
    if el.exists():
        el.unlink()
    shutil.rmtree(snap, ignore_errors=True)
    at = ([0.0] if cover else []) + [t for _, t in times]
    r = hf(project, ["snapshot", "--at", ",".join(str(t) for t in at), "--no-end", "--elements", str(el),
                     "-o", str(snap)], check=False, capture=True)
    if not el.exists():
        return [f"snapshot failed: {(r.stderr or '')[-500:]}"], []
    data = json.loads(el.read_text(encoding="utf-8"))
    errors, warns = [], []
    frames = data["frames"]
    if cover:
        ce, cw = audit_cover_frame(frames[0], timing["scenes"][0]["id"])
        errors += ce
        warns += cw
        shots = sorted(snap.glob("frame-00-*.png"))
        if shots:   # preview of the 小红书 feed thumbnail; ev.py render replaces it with the real first frame
            first_frame_previews(project, shots[0])
        frames = frames[1:]
    for (sid, t), fr in zip(times, frames):
        Wf, Hf = fr["width"], fr["height"]
        boxes = []
        for e in fr["elements"]:
            x0, y0, x1, y1 = e["box"]
            b = (x0 * Wf, y0 * Hf, x1 * Wf, y1 * Hf)
            sel = e.get("selector") or ""
            if "#ground" in sel or "#grid" in sel or "#vignette" in sel or (b[2] - b[0] >= Wf - 2 and b[3] - b[1] >= Hf - 2):
                continue
            boxes.append((b, e, sel))
            m = SHOT_ID.search(sel)
            if m:  # screenshot text size: body px in the original x rendered width / source width
                font, src_w = int(m.group(1)), int(m.group(2))
                shown = font * (b[2] - b[0]) / max(src_w, 1)
                if shown < MIN_SHOT_TEXT - 0.5:
                    errors.append(f"{sid}@{t}s screenshot text renders at {shown:.0f}px (< {MIN_SHOT_TEXT}px): "
                                  f"a landscape screenshot is not the main visual, show a close-up (EVKit.shot / window.closeup) "
                                  f"or mark a decorative one read: false ({sel})")
            if e["kind"] == "text":
                low = b[3] > SAFE["rail_y"]
                right, left = (SAFE["right_low"], SAFE["left_low"]) if low else (SAFE["right_top"], SAFE["left"])
                if b[1] < SAFE["top"] - 2 or b[3] > SAFE["bottom"] + 2 or b[0] < left - 2 or b[2] > right + 2:
                    errors.append(f"{sid}@{t}s text outside safe area: \"{(e.get('label') or '')[:20]}\" "
                                  f"[{b[0]:.0f},{b[1]:.0f},{b[2]:.0f},{b[3]:.0f}] ({sel})")
        # main visual: anything inside a scene's stage; EVKit parts are sometimes listed by class (div.ev-callout ...)
        stage = [b for b, e, sel in boxes if "-stage" in sel or re.match(r"(div|span|svg)\.ev-(?!chip)", sel)]
        if stage:
            sx0, sx1 = min(b[0] for b in stage), max(b[2] for b in stage)
            c = (sx0 + sx1) / 2
            print(f"  centre {sid:<12} x {sx0:.0f}..{sx1:.0f}  centre {c:.0f} ({c - CENTRE_X:+.0f})")
            if abs(c - CENTRE_X) > CENTRE_TOL:
                errors.append(f"{sid}@{t}s main visual is centred at x {c:.0f}, not {CENTRE_X} (±{CENTRE_TOL}): "
                              f"centre it on the frame, keeping y >= 780 inside x {SAFE['left_low']}..{SAFE['right_low']}")
            if (sx1 - sx0) < MIN_VISUAL_W - 6:  # 680 px: the full symmetric width below the button rail
                warns.append(f"{sid}@{t}s main visual is {sx1 - sx0:.0f}px wide (< {MIN_VISUAL_W}px, 63% of the frame)")
        else:
            warns.append(f"{sid}@{t}s no main visual on the stage")
        ys = sorted((max(b[1], SAFE["top"]), min(b[3], SAFE["bottom"])) for b, _, _ in boxes if b[3] > SAFE["top"] and b[1] < SAFE["bottom"])
        cur, gap = SAFE["top"], 0.0
        for a, b in ys:
            gap = max(gap, a - cur)
            cur = max(cur, b)
        gap = max(gap, SAFE["bottom"] - cur)
        if gap > 0.15 * Hf:
            warns.append(f"{sid}@{t}s empty band of {gap:.0f}px inside the safe area (> 15% = {0.15 * Hf:.0f}px)")
    return errors, warns


def frame_boxes(fr: dict) -> list[tuple[tuple, dict, str]]:
    Wf, Hf = fr["width"], fr["height"]
    out = []
    for e in fr["elements"]:
        x0, y0, x1, y1 = e["box"]
        b = (x0 * Wf, y0 * Hf, x1 * Wf, y1 * Hf)
        sel = e.get("selector") or ""
        if "#ground" in sel or "#grid" in sel or "#vignette" in sel or (b[2] - b[0] >= Wf - 2 and b[3] - b[1] >= Hf - 2):
            continue
        out.append((b, e, sel))
    return out


def audit_cover_frame(fr: dict, sid: str) -> tuple[list[str], list[str]]:
    """Frame 0 is the cover (小红书 feed: the middle 3:4, y 240..1680): chip, title and the opening scene's main
    visual are all on screen and inside that band; no caption on it."""
    errors, warns = [], []
    boxes = frame_boxes(fr)
    lo, hi = COVER_BAND
    chip = [b for b, e, sel in boxes if sel.startswith(f"#ch-{sid}")]
    title = [b for b, e, sel in boxes if sel.startswith(f"#tt-{sid}")]
    stage = [b for b, e, sel in boxes if "-stage" in sel or re.match(r"(div|span|svg)\.ev-(?!chip)", sel)]
    caps = [sel for b, e, sel in boxes if sel.startswith("#captions") or sel.startswith("#cap-")]
    if not chip:
        errors.append("cover frame (0s): no chapter chip on screen (「栏目」 · 第 N 期 goes on the opening scene's chapter)")
    if not title:
        errors.append("cover frame (0s): no title on screen (the opening scene's title is the cover headline)")
    if not stage:
        errors.append(f"cover frame (0s): the stage is empty: the main visual of '{sid}' must be complete at frame 0 "
                      f"(use EVKit.enter(tl, stage) in that scene and do not pass cover: false)")
    else:
        sx0, sx1 = min(b[0] for b in stage), max(b[2] for b in stage)
        sy0, sy1 = min(b[1] for b in stage), max(b[3] for b in stage)
        print(f"  cover frame  main visual x {sx0:.0f}..{sx1:.0f}  y {sy0:.0f}..{sy1:.0f}  (3:4 band y {lo}..{hi})")
        if sx1 - sx0 < MIN_VISUAL_W * 0.75:
            warns.append(f"cover frame (0s): the main visual is only {sx1 - sx0:.0f}px wide: at frame 0 most of it is still hidden")
        if sy0 < lo - 2 or sy1 > hi + 2:
            errors.append(f"cover frame (0s): the main visual spans y {sy0:.0f}..{sy1:.0f}, outside the 3:4 band y {lo}..{hi}")
    if caps:
        errors.append("cover frame (0s): a caption is on screen at frame 0 (start the first line after 0.1s)")
    for b, e, sel in boxes:
        if e["kind"] == "text" and (b[1] < lo - 2 or b[3] > hi + 2):
            errors.append(f"cover frame (0s): text outside the 3:4 band y {lo}..{hi}: \"{(e.get('label') or '')[:20]}\" ({sel})")
    return errors, warns


def first_frame_previews(project: Path, src: Path) -> None:
    """out/first-frame-9x16.png (what a Douyin / full-screen viewer sees first) and out/first-frame-3x4.png
    (the 小红书 feed thumbnail: the middle 1080x1440). src: the rendered film or a snapshot PNG at 0s."""
    ff, _ = find_ffmpeg()
    out = project / "out"
    out.mkdir(exist_ok=True)
    full, crop = out / "first-frame-9x16.png", out / "first-frame-3x4.png"
    subprocess.run([ff, "-y", "-v", "error", "-i", str(src), "-frames:v", "1", "-vf", f"scale={W}:{H}", "-update", "1", str(full)], check=True)
    subprocess.run([ff, "-y", "-v", "error", "-i", str(full), "-vf", f"crop={W}:{COVER_BAND[1] - COVER_BAND[0]}:0:{COVER_BAND[0]}",
                    "-update", "1", str(crop)], check=True)
    print(f"  first frame = cover: {crop}")


def cmd_layout(args) -> None:
    project = Path(args.dir).resolve()
    errors, warns = run_layout_audit(project)
    for m in errors:
        print("  ✗ " + m)
    for m in warns:
        print("  ! " + m)
    print(f"{'✓' if not errors else '✗'} layout audit: {len(errors)} errors, {len(warns)} warnings")
    sys.exit(1 if errors else 0)


COPY_TITLE_MAX = 22     # 小红书 20 字 / 抖音 30 字 的共同口径按最严算：每个字符（汉字、字母、数字、标点、空格、emoji）都算 1 个
COPY_TOPIC_MAX = 5
COPY_SECTIONS = ("标题", "正文", "话题")


def copy_sections(text: str) -> dict:
    """copy.md -> {'标题': ..., '正文': ..., '话题': ...} (the `## ` sections, stripped)."""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def check_copy(path: Path, label: str = "", episode=None) -> tuple[list[str], list[str], dict]:
    """Rules for the one copy.md shared by 小红书 and 抖音 (references/cover-and-copy.md). -> (errors, warnings, stats)"""
    errors, warns = [], []
    if not path.exists():
        return [f"{path} not found"], [], {}
    sec = copy_sections(path.read_text(encoding="utf-8-sig"))
    for k in COPY_SECTIONS:
        if not sec.get(k):
            errors.append(f"missing or empty section `## {k}`")
    title, body, tags = sec.get("标题", ""), sec.get("正文", ""), sec.get("话题", "")
    if "\n" in title:
        errors.append("标题 must be one line")
    n = len(title)      # code points: a compound emoji (ZWJ / variation selector) counts more than 1, which is the strict side
    if n > COPY_TITLE_MAX:
        errors.append(f"标题 is {n} characters (max {COPY_TITLE_MAX}, every character counts 1): {title}")
    if label and label not in title.replace(" ", "") and label.replace(" ", "") not in title.replace(" ", ""):
        errors.append(f"标题 must carry the format name '{label}': {title}")
    if episode and not re.search(rf"(?<!\d)0?{int(episode)}(?!\d)", title):
        errors.append(f"标题 must carry the episode number ({int(episode):02d}): {title}")
    topics = re.findall(r"#[^\s#]+", tags)
    rest = re.sub(r"#[^\s#]+", "", tags).strip()
    if rest:
        errors.append(f"话题 must hold only #topics on one line, found extra text: {rest[:30]}")
    if "\n" in tags:
        errors.append("话题 must be one line (`#词 #词`)")
    if len(topics) > COPY_TOPIC_MAX:
        errors.append(f"{len(topics)} topics (max {COPY_TOPIC_MAX}): {' '.join(topics)}")
    if not topics:
        errors.append("no #topics")
    if len(set(topics)) != len(topics):
        errors.append(f"duplicate topics: {' '.join(topics)}")
    if re.search(r"(?<![\w/])#[^\s#]+", body):
        errors.append("正文 has #topics: put every topic in `## 话题` (they all count toward the 5)")
    if not re.search(r"下一?期", body):
        warns.append("正文 has no 下一期 preview")
    if "关注" not in body:
        warns.append("正文 has no 关注 line")
    total = len(title) + len(body) + len(tags)
    if total > 1000:
        warns.append(f"标题 + 正文 + 话题 is {total} characters (both platforms cap the note around 1000)")
    return errors, warns, {"title": title, "title_len": n, "topics": len(topics), "body_len": len(body)}


def cmd_copy(args) -> None:
    p = Path(args.path).resolve()
    label, episode = args.label or "", args.episode
    if p.is_dir():
        if (p / "script.json").exists():
            data = load_script(p)
            label = label or (data.get("_format") or {}).get("label", "")
            episode = episode or data.get("episode")
            if data.get("_format") and not episode:
                print("  warn: no \"episode\" in script.json: the 期数 in 标题 is not checked (pass --episode N)")
        for old in ("xiaohongshu.md", "douyin.md"):
            if (p / "out" / old).exists():
                print(f"  note: out/{old} is from the old two-file copy; the delivery is out/copy.md only")
        p = p / "out" / "copy.md"
    errors, warns, st = check_copy(p, label, episode)
    if st:
        print(f"copy {p.name}: 标题 {st['title_len']}/{COPY_TITLE_MAX} 字，话题 {st['topics']}/{COPY_TOPIC_MAX} 个，正文 {st['body_len']} 字  —  {st['title']}")
    for w in warns:
        print(f"  warn: {w}")
    for e in errors:
        print(f"  ✗ {e}")
    if not errors:
        print("✓ copy ok")
    sys.exit(1 if errors else 0)


def cmd_hf(args) -> None:
    project = Path(args.dir).resolve()
    rest = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
    sys.exit(hf(project, rest, check=False).returncode)


def main() -> None:
    ap = argparse.ArgumentParser(prog="ev.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--title")
    p.add_argument("--style", help="style pack: tech | fresh | whiteboard | bold (default: recommended from the title)")
    p.add_argument("--brand", help="brand layer in brands/ (account colours, fonts, cover, voice), e.g. zhijing-xingzhe")
    p.add_argument("--format", help="format (栏目) in formats/, e.g. one-minute"); p.set_defaults(fn=cmd_init)
    p = sp.add_parser("formats"); p.add_argument("topic", nargs="*"); p.set_defaults(fn=cmd_formats)
    p = sp.add_parser("styles"); p.add_argument("topic", nargs="*"); p.set_defaults(fn=cmd_styles)
    p = sp.add_parser("voice"); p.add_argument("dir"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_voice)
    p = sp.add_parser("build"); p.add_argument("dir"); p.set_defaults(fn=cmd_build)
    p = sp.add_parser("cover"); p.add_argument("dir")
    p.add_argument("--html", action="store_true", help="render cover/index.html instead of taking the film's first frame")
    p.set_defaults(fn=cmd_cover)
    p = sp.add_parser("render"); p.add_argument("dir")
    p.add_argument("--quality", default="delivery", choices=["draft", "looks", "delivery"])
    p.add_argument("-o", "--output"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_render)
    p = sp.add_parser("voices"); p.add_argument("--out", default="voice-auditions"); p.add_argument("--text")
    p.add_argument("--engine", choices=["cosyvoice", "indextts"]); p.add_argument("--presets", help="comma-separated preset names (default: all)")
    p.add_argument("--instruct", help="CosyVoice style instruction, e.g. 用活泼亲切、带点笑意的语气说"); p.set_defaults(fn=cmd_voices)
    p = sp.add_parser("pace"); p.add_argument("dir"); p.add_argument("--scene", required=True)
    p.add_argument("--targets", default="4.6,4.8,5.0", help="film rates in 字/秒 (pauses included)"); p.add_argument("--out")
    p.set_defaults(fn=cmd_pace)
    p = sp.add_parser("layout"); p.add_argument("dir"); p.set_defaults(fn=cmd_layout)
    p = sp.add_parser("keyframes"); p.add_argument("dir"); p.set_defaults(fn=cmd_keyframes)
    p = sp.add_parser("copy"); p.add_argument("path", help="project dir (checks out/copy.md) or a copy.md file")
    p.add_argument("--label", help="format name the title must carry (default: script.json format)")
    p.add_argument("--episode", type=int, help="episode number the title must carry (default: script.json episode)")
    p.set_defaults(fn=cmd_copy)
    p = sp.add_parser("hf"); p.add_argument("dir"); p.add_argument("rest", nargs=argparse.REMAINDER); p.set_defaults(fn=cmd_hf)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
