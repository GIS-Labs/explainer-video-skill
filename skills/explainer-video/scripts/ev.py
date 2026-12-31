#!/usr/bin/env python3
"""explainer-video pipeline helper.

The creative parts (script, storyboard, scene HTML, platform copy) are written
by the agent. This script does the deterministic plumbing around HyperFrames:

  ev.py doctor                 check Node / FFmpeg / edge-tts / fonttools / Chinese font
  ev.py init <dir> --title T   scaffold a 1080x1920 project
  ev.py voice <dir>            edge-tts voice per scene + word timings -> timing.json
  ev.py build <dir>            index.html, captions, scene stubs, Chinese font subset
  ev.py cover <dir>            render cover.html -> out/cover-9x16.png + out/cover-3x4.png
  ev.py render <dir>           build + hyperframes check + render -> out/video.mp4
  ev.py hf <dir> -- <args>     run the pinned HyperFrames CLI inside the project

Only the Python standard library is needed, plus `edge-tts` (voice) and
`fonttools` + `brotli` (font subset).
"""
from __future__ import annotations

import argparse
import asyncio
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

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
HF_VERSION = os.environ.get("HYPERFRAMES_VERSION", "0.10.84")
DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
W, H, FPS = 1080, 1920, 30
FONT_FAMILY = "EV Sans"
NOTO_URL = "https://github.com/google/fonts/raw/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
CACHE = Path(os.environ.get("EV_CACHE", Path.home() / ".cache" / "explainer-video"))

# Caption phrase breaks. Trailing punctuation is dropped from what is shown.
BREAK_CHARS = "，。！？；：、,.!?;:\n"
STRIP_CHARS = "，。！？；：、,.!?;:“”\"'‘’（）() \n\t"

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
    return data


def voice_cfg(data: dict) -> dict:
    v = data.get("voice") or {}
    return {"name": v.get("name", DEFAULT_VOICE), "rate": v.get("rate", "+0%"),
            "pitch": v.get("pitch", "+0Hz"), "volume": v.get("volume", "+0%")}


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
    src = find_cjk_font(download=False)
    row("中文字体", True, str(src) if src else "none local; first build downloads Noto Sans SC (~17 MB)")
    print(f"  HyperFrames  pinned {HF_VERSION} (npx downloads it on first use; Chrome on first render)")
    sys.exit(0 if ok else 1)


# --------------------------------------------------------------------------- init

SCRIPT_TEMPLATE = {
    "title": "",
    "topic": "",
    "audience": "刚入门的开发者",
    "voice": {"name": DEFAULT_VOICE, "rate": "+8%", "pitch": "+0Hz"},
    "theme": {"bg": "#0e1116", "panel": "#171b22", "ink": "#f4f1ea",
              "muted": "#8b929c", "accent": "#ff7a45", "accent2": "#4cc2ff"},
    "timing": {"lead_in": 0.3, "gap": 0.25, "tail": 1.2},
    "scenes": [
        {"id": "hook", "narration": "一句话抛出问题或反常识结论。", "cues": [],
         "visual": "画面：……"},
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
        sp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cover = project / "cover" / "index.html"   # its own mini project: one root composition per folder
    if not cover.exists():
        cover.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TEMPLATES / "cover.html", cover)
        (project / "cover" / "hyperframes.json").write_text(json.dumps({"name": "cover"}) + "\n", encoding="utf-8")
    gi = project / ".gitignore"
    if not gi.exists():
        gi.write_text(".hyperframes/\ncover/.hyperframes/\ncover/assets/\nrenders/\nnode_modules/\nout/*.mp4\nassets/voice/*.mp3\n", encoding="utf-8")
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


def char_times(narration: str, words: list[dict]) -> tuple[list[tuple[float, float]], set[int]]:
    """Map every narration character to the (start, end) of the spoken word covering it.

    Also returns the char indices where a spoken word starts: captions only break there,
    so a word like 提交 is never split across two caption groups."""
    times: list[tuple[float, float] | None] = [None] * len(narration)
    starts: set[int] = set()
    low = narration.lower()
    pos = 0
    for w in words:
        t = w["text"].strip().lower()
        if not t:
            continue
        idx = low.find(t, pos)
        if idx < 0 or idx - pos > 12:   # lost sync: skip this word
            continue
        n = len(t)
        starts.add(idx)
        starts.add(idx + n)
        for k in range(n):
            a = w["start"] + (w["end"] - w["start"]) * k / n
            b = w["start"] + (w["end"] - w["start"]) * (k + 1) / n
            times[idx + k] = (a, b)
        pos = idx + n
    # fill gaps (punctuation, unmatched chars) from neighbours
    last = (0.0, 0.0)
    for i, t in enumerate(times):
        if t is None:
            times[i] = (last[1], last[1])
        else:
            last = t
    return times, starts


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
    for i, ch in enumerate(narration):
        if ch in BREAK_CHARS:
            if i > start:
                spans.append((start, i))
            start = i + 1
    if start < len(narration):
        spans.append((start, len(narration)))
    out = []
    for a, b in spans:
        # trim spaces
        while a < b and narration[a] in STRIP_CHARS:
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


def cmd_voice(args) -> None:
    project = Path(args.dir).resolve()
    data = load_script(project)
    cfg = voice_cfg(data)
    tm = {"lead_in": 0.3, "gap": 0.25, "tail": 1.2, **(data.get("timing") or {})}
    max_units = float(data.get("caption_max_chars", 10))
    vdir = project / "assets" / "voice"
    vdir.mkdir(parents=True, exist_ok=True)

    scenes_out, captions, cursor = [], [], 0.0
    n = len(data["scenes"])
    for i, sc in enumerate(data["scenes"]):
        # "|" in narration forces a caption break there; it is spoken as a short pause
        text = sc["narration"].strip().replace("|", "\n")
        key = hashlib.sha1(json.dumps([text, cfg], ensure_ascii=False).encode()).hexdigest()[:12]
        mp3, wj = vdir / f"{sc['id']}.mp3", vdir / f"{sc['id']}.words.json"
        cached = wj.exists() and mp3.exists() and json.loads(wj.read_text(encoding="utf-8")).get("key") == key
        if cached and not args.force:
            words = json.loads(wj.read_text(encoding="utf-8"))["words"]
        else:
            print(f"  tts {sc['id']} ({len(text)} chars)", flush=True)
            for attempt in range(3):
                try:
                    words = asyncio.run(_tts(text, cfg, mp3))
                    break
                except Exception as e:  # network hiccups are common
                    if attempt == 2:
                        die(f"edge-tts failed for {sc['id']}: {e}")
            wj.write_text(json.dumps({"key": key, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
        dur = probe_duration(mp3)
        scene_start = cursor
        audio_start = scene_start + (tm["lead_in"] if i == 0 else 0.1)
        audio_end = audio_start + dur
        scene_end = audio_end + (tm["tail"] if i == n - 1 else tm["gap"])
        cursor = scene_end
        offset = audio_start - scene_start   # scene-local time of the voice's 0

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
                           "voice": {"src": f"assets/voice/{sc['id']}.mp3",
                                     "start": round(audio_start, 3), "duration": round(dur, 3),
                                     "local_start": round(offset, 3)},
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
    timing = {"width": W, "height": H, "fps": FPS, "duration": total,
              "voice": cfg, "scenes": scenes_out, "captions": captions}
    (project / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ timing.json: {n} scenes, {len(captions)} caption groups, {total:.1f}s")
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
    dst = CACHE / "fonts" / "NotoSansSC-VF.ttf"
    dst.parent.mkdir(parents=True, exist_ok=True)
    print(f"  downloading Noto Sans SC (OFL) -> {dst}", flush=True)
    urllib.request.urlretrieve(NOTO_URL, dst)
    return dst


def collect_text(project: Path) -> str:
    parts = [json.dumps(json.loads((project / "script.json").read_text(encoding="utf-8")), ensure_ascii=False)]
    for f in list((project / "compositions").glob("*.html")) + [project / "cover" / "index.html", project / "styles.css"]:
        if f.exists():
            parts.append(html.unescape(f.read_text(encoding="utf-8")))
    return "".join(parts)


def build_font(project: Path) -> None:
    try:
        from fontTools import subset
    except ImportError:
        die("pip install fonttools brotli")
    src = find_cjk_font()
    chars = set(collect_text(project))
    chars |= set(chr(c) for c in range(0x20, 0x7F))
    chars |= set("，。！？；：、“”‘’（）《》【】—…·%+-×÷→←↑↓✓✗")
    out = project / "assets" / "fonts" / "zh.woff2"
    out.parent.mkdir(parents=True, exist_ok=True)
    stamp = out.with_suffix(".chars")
    sig = hashlib.sha1(("".join(sorted(chars)) + str(src)).encode()).hexdigest()
    cover_font = project / "cover" / "assets" / "fonts" / "zh.woff2"
    if out.exists() and stamp.exists() and stamp.read_text() == sig and             (cover_font.exists() or not (project / "cover").is_dir()):
        return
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
    if (project / "cover").is_dir():
        (project / "cover" / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
        shutil.copy(out, project / "cover" / "assets" / "fonts" / "zh.woff2")
    print(f"  font subset: {len(chars)} glyphs from {src.name} -> assets/fonts/zh.woff2 ({out.stat().st_size // 1024} KB)")


# --------------------------------------------------------------------------- build

def theme_css(theme: dict) -> str:
    keys = {"bg": "#0e1116", "panel": "#171b22", "ink": "#f4f1ea", "muted": "#8b929c",
            "accent": "#ff7a45", "accent2": "#4cc2ff", **(theme or {})}
    return "\n".join(f"        --{k}: {v};" for k, v in keys.items())


def font_face() -> str:
    return (f"@font-face {{ font-family: \"{FONT_FAMILY}\"; src: url(\"assets/fonts/zh.woff2\") format(\"woff2\");"
            " font-weight: 100 900; font-display: block; }")


def render_index(data: dict, timing: dict, shared_css: str = "") -> str:
    hosts, audios = [], []
    for z, s in enumerate(timing["scenes"], start=1):
        hosts.append(f"""      <div
        id="{s['id']}"
        data-composition-id="{s['id']}"
        data-composition-src="compositions/{s['id']}.html"
        data-start="{s['start']}"
        data-duration="{s['duration']}"
        data-track-index="1"
        data-track-kind="graphics"
        data-width="{W}"
        data-height="{H}"
        style="z-index: {z}"
      ></div>""")
        v = s["voice"]
        audios.append(f"""      <audio id="vo-{s['id']}" src="{v['src']}" data-start="{v['start']}" data-duration="{v['duration']}" data-track-index="5" data-volume="1"></audio>""")
    title = html.escape(data.get("title", ""))
    return f"""<!doctype html>
<!-- GENERATED by ev.py build from script.json + timing.json. Edit those, or compositions/*.html, not this file. -->
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={W}, height={H}" />
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      {font_face()}
      :root {{
{theme_css(data.get('theme'))}
        --font: "{FONT_FAMILY}", sans-serif;
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: var(--bg); }}
      #root {{ position: relative; width: 100%; height: 100%; font-family: var(--font); color: var(--ink); }}
      #ground {{ position: absolute; inset: 0; background: var(--bg); z-index: 0; }}
      /* ---- styles.css (shared by every scene) ---- */
{shared_css}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{timing['duration']}"
      data-width="{W}"
      data-height="{H}"
      data-fps="{FPS}"
    >
      <div id="ground"></div>
{chr(10).join(hosts)}
      <div
        id="captions"
        data-composition-id="captions"
        data-composition-src="compositions/captions.html"
        data-start="0"
        data-duration="{timing['duration']}"
        data-track-index="2"
        data-track-kind="captions"
        data-width="{W}"
        data-height="{H}"
        style="z-index: 100"
      ></div>
{chr(10).join(audios)}
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""


def render_captions(data: dict, timing: dict) -> str:
    style = data.get("captions") or {}
    size = int(style.get("font_size", 60))
    groups, tweens = [], []
    for i, c in enumerate(timing["captions"]):
        gid = f"cap-{i}"
        groups.append(f'    <div id="{gid}" class="cap"><span>{html.escape(c["text"])}</span></div>')
        s, e = c["start"], c["end"]
        tweens.append(
            f'    tl.fromTo("#{gid}", {{ opacity: 0, y: 14 }}, {{ opacity: 1, y: 0, duration: 0.14, ease: "power3.out" }}, {s});\n'
            f'    tl.to("#{gid}", {{ opacity: 0, duration: 0.08, ease: "power2.in" }}, {round(e - 0.08, 3)});\n'
            f'    tl.set("#{gid}", {{ opacity: 0, visibility: "hidden" }}, {e});')
    return f"""<!-- GENERATED by ev.py build from timing.json. Restyle via script.json "captions", not here. -->
<template>
  <style>
    {font_face()}
    #root {{ position: absolute; inset: 0; pointer-events: none; }}
    /* caption band: inside every 9:16 safe area (bottom edge at y=1248, x 120..780) */
    .cap {{
      position: absolute; left: 120px; width: 660px; top: 1100px; height: 148px;
      display: flex; align-items: flex-end; justify-content: center; text-align: center;
      opacity: 0; overflow: visible;
    }}
    .cap span {{
      font-family: "{FONT_FAMILY}", sans-serif; font-weight: 700; font-size: {size}px; line-height: 1.25;
      color: {style.get('color', '#ffffff')};
      background: {style.get('box', 'rgba(0,0,0,0.55)')}; padding: 8px 22px; border-radius: 14px;
      -webkit-box-decoration-break: clone; box-decoration-break: clone;
    }}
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
    (comp / "captions.html").write_text(render_captions(data, timing), encoding="utf-8")
    css = project / "styles.css"
    shared = css.read_text(encoding="utf-8") if css.exists() else ""
    (project / "index.html").write_text(render_index(data, timing, shared), encoding="utf-8")
    build_font(project)
    print(f"✓ index.html ({timing['duration']}s, {len(timing['scenes'])} scenes) + compositions/captions.html")


# --------------------------------------------------------------------------- cover / render

def cmd_cover(args) -> None:
    project = Path(args.dir).resolve()
    build_font(project)
    out = project / "out"
    out.mkdir(exist_ok=True)
    cdir = project / "cover"
    if not (cdir / "index.html").exists():
        die("cover/index.html missing (ev.py init creates it from templates/cover.html)")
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
    r = hf(project, ["check", "--json"], check=False, capture=True)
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
    if errs and not args.force:
        die("fix check errors first (or pass --force)")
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


def cmd_hf(args) -> None:
    project = Path(args.dir).resolve()
    rest = args.rest[1:] if args.rest[:1] == ["--"] else args.rest
    sys.exit(hf(project, rest, check=False).returncode)


def main() -> None:
    ap = argparse.ArgumentParser(prog="ev.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--title"); p.set_defaults(fn=cmd_init)
    p = sp.add_parser("voice"); p.add_argument("dir"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_voice)
    p = sp.add_parser("build"); p.add_argument("dir"); p.set_defaults(fn=cmd_build)
    p = sp.add_parser("cover"); p.add_argument("dir"); p.set_defaults(fn=cmd_cover)
    p = sp.add_parser("render"); p.add_argument("dir")
    p.add_argument("--quality", default="delivery", choices=["draft", "looks", "delivery"])
    p.add_argument("-o", "--output"); p.add_argument("--force", action="store_true"); p.set_defaults(fn=cmd_render)
    p = sp.add_parser("hf"); p.add_argument("dir"); p.add_argument("rest", nargs=argparse.REMAINDER); p.set_defaults(fn=cmd_hf)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
