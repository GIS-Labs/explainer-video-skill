"""Style packs (风格包): colours + background, fonts, chrome and component styling, transitions and motion,
background music, bundled per look. The voice (preset, rate) is not part of a pack: it comes from script.json's
top-level "voice" only (default bright-female, 6.0 字/秒). See references/styles.md.

    assets/styles/styles.json        one entry per pack (tech, fresh, whiteboard, bold)
    templates/styles/<name>.css      the pack's CSS, in sections: index (background + components),
                                     chrome (chip, title, progress), captions, cover
    assets/fonts/fonts.json          fonts the packs use (all free for commercial use, licence + SHA-256);
                                     downloaded on first use from the GitHub release fonts-v1

script.json:
    "style": "fresh"                                       a pack by name (or its Chinese label)
    "style": "auto"                                        recommended from title / topic / one_idea
    "style": {"name": "fresh", "accent": 2, "layout": 1, "transitions": 3, "track": 2,
              "theme": {...}, "fonts": {"title": "zcool-kuaile"}, "type": {...}, "reveal": "pop",
              "title_in": "blur", "transition_list": ["float", "bloom"]}
  accent / layout / transitions / track   1-based pick inside the pack; left out = rotated per video
                                          (from a hash of the title), so two videos in one pack differ
  top-level "theme" and "music" still override the pack's values key by key.
A script.json without "style" keeps the original look (tech).

    python styles.py                     list the packs
    python styles.py "<topic>"           recommend a pack for a topic
    python styles.py --fonts             fetch / check every font
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import voices  # noqa: E402  (sha256 + verified download)

ROOT = HERE.parent
STYLES = ROOT / "assets" / "styles" / "styles.json"
STYLE_CSS = ROOT / "templates" / "styles"
FONTS = ROOT / "assets" / "fonts" / "fonts.json"
CACHE = Path(os.environ.get("EV_CACHE", Path.home() / ".cache" / "explainer-video")) / "fonts"
DEFAULT = "tech"            # a script.json without "style" keeps the original look
TIE_ORDER = ["bold", "fresh", "whiteboard", "tech"]  # equal scores: the more specific look wins
AXES = ("accent", "layout", "transitions", "track")


class StyleError(RuntimeError):
    pass


def packs() -> dict:
    return json.loads(STYLES.read_text(encoding="utf-8"))


def fonts() -> dict:
    return json.loads(FONTS.read_text(encoding="utf-8"))


def canonical(name: str) -> str:
    allp = packs()
    if name in allp:
        return name
    for k, v in allp.items():
        if name in (v.get("label"), v.get("label", "").replace(" ", "")):
            return k
    raise StyleError(f"unknown style '{name}': " + ", ".join(f"{k} ({v['label']})" for k, v in allp.items()))


def recommend(text: str) -> tuple[str, dict]:
    """Best pack for a topic: keyword hits (list / listicle patterns count 3) -> (name, {name: [hits]})."""
    t = (text or "").lower()
    hits = {}
    for k, v in packs().items():
        h = [w for w in v.get("keywords", []) if w.lower() in t]
        h += [m.group(0) for p in v.get("patterns", []) for m in [re.search(p, t)] if m] * 3
        hits[k] = h
    best = max(TIE_ORDER, key=lambda k: (len(hits.get(k, [])), -TIE_ORDER.index(k)))
    return (best if hits.get(best) else DEFAULT), hits


def topic_text(data: dict) -> str:
    return " ".join(str(data.get(k) or "") for k in ("title", "topic", "one_idea"))


def _seed(data: dict) -> bytes:
    return hashlib.sha1((data.get("title") or data.get("topic") or "video").encode("utf-8")).digest()


def resolve(data: dict) -> dict:
    """The effective pack for a script: every value a pack sets, variants picked, overrides applied."""
    raw = data.get("style")
    o = raw if isinstance(raw, dict) else {"name": raw} if raw else {}
    name = o.get("name") or DEFAULT
    auto = name == "auto"
    if auto:
        name, _ = recommend(topic_text(data))
    name = canonical(name)
    p = packs()[name]
    var = p.get("variants", {})
    seed = _seed(data)
    opts = {"accent": var.get("accent") or [{}], "layout": var.get("layout") or [{}],
            "transitions": var.get("transitions") or [["zoom"]], "track": (p.get("music") or {}).get("tracks") or ["keeping-cool"]}
    picks = {}
    for i, ax in enumerate(AXES):
        n = len(opts[ax])
        want = o.get(ax)
        if want is not None:
            k = int(want) - 1
            if not 0 <= k < n:
                raise StyleError(f"style.{ax} = {want}: pack '{name}' has {n} (1..{n})")
        elif not raw:
            k = 0          # no "style" in script.json: exactly the look (and music) from before style packs
        else:
            k = seed[i] % n
        picks[ax] = k
    accent = {k: v for k, v in opts["accent"][picks["accent"]].items() if k != "name"}
    theme = {**p["theme"], **accent, **(o.get("theme") or {}), **(data.get("theme") or {})}
    music = {k: v for k, v in (p.get("music") or {}).items() if k != "tracks"}
    music["track"] = opts["track"][picks["track"]]
    return {
        "name": name, "label": p["label"], "auto": auto, "picks": picks,
        "pick_names": {"accent": opts["accent"][picks["accent"]].get("name", ""), "layout": opts["layout"][picks["layout"]].get("name", ""),
                       "transitions": " / ".join(opts["transitions"][picks["transitions"]]), "track": music["track"]},
        "counts": {ax: len(opts[ax]) for ax in AXES},
        "theme": theme,
        "fonts": {**p["fonts"], **(o.get("fonts") or {})},
        "type": {**p["type"], **(o.get("type") or {})},
        "background": o.get("background", p["background"]),
        "drift": o.get("drift", p.get("drift", [0, 0])),
        "reveal": o.get("reveal", p.get("reveal", "pop")),
        "title_in": o.get("title_in", p.get("title_in", "blur")),
        "sketch": bool(o.get("sketch", p.get("sketch", False))),     # hand-drawn outlines + pen (whiteboard)
        "paper": bool(o.get("paper", p.get("paper", False))),        # stacked paper cards, tape, sticker (fresh)
        "transitions": o.get("transition_list") or opts["transitions"][picks["transitions"]],
        "layout": picks["layout"],
        "music": music,
        "css": o.get("css"),          # extra CSS file (same @section format) appended to the pack's, e.g. a brand's
    }


def apply(data: dict) -> dict:
    """script.json -> the same dict with the pack's defaults under the explicit values, plus data["_style"]."""
    st = resolve(data)
    out = dict(data)
    out["_style"] = st
    out["theme"] = st["theme"]
    # the voice is not part of a pack: every pack uses the top-level voice (default bright-female, 6.0 字/秒)
    m = data.get("music")
    if m is not False:
        out["music"] = {**st["music"], **(m or {})}
    return out


def scene_transitions(st: dict, scene_ids: list[str]) -> dict:
    """{scene id: transition kind}: the pack's rotation, one kind per scene, neighbours differ."""
    seq = st["transitions"]
    return {sid: seq[i % len(seq)] for i, sid in enumerate(scene_ids)}


def for_layout(css: str, layout: int) -> str:
    """Resolve layout variants at build time: a selector starting with `.lay-N ` is kept (prefix removed) when N is
    the picked layout and dropped otherwise. HyperFrames scopes sub-composition CSS to the composition root, so
    rules keyed off a class on that root would not apply (check error subcomposition_root_styled_by_class)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        keep = []
        for part in sel.split(","):
            part = part.strip()
            m = re.match(r"\.lay-(\d+)\s+(.*)$", part, re.S)
            if m:
                if int(m.group(1)) == layout:
                    keep.append(m.group(2).strip())
            elif part:
                keep.append(part)
        if keep:
            out.append(f"      {', '.join(keep)} {{{body.rstrip()} }}")
    return "\n".join(out)


def css_sections(name: str, layout: int | None = None, extra: str | None = None) -> dict:
    """templates/styles/<name>.css split at `/* @section <id> */` lines -> {id: css}; with `layout`, variants resolved.
    `extra`: another CSS file in the same format (a brand's brand.css) whose sections are appended after the pack's."""
    f = STYLE_CSS / f"{name}.css"
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    if extra:
        ef = Path(extra)
        if not ef.exists():
            raise StyleError(f"style.css: {ef} not found")
        text += "\n/* @section index */\n" + ef.read_text(encoding="utf-8")
    if not text:
        return {}
    out, cur = {}, "index"
    for line in text.splitlines():
        m = re.match(r"\s*/\*\s*@section\s+(\w+)\s*\*/", line)
        if m:
            cur = m.group(1)
            continue
        out.setdefault(cur, []).append(line)
    res = {k: "\n".join(v) for k, v in out.items()}
    return {k: for_layout(v, layout) for k, v in res.items()} if layout is not None else res


def pack_css(st: dict) -> dict:
    """The resolved style's CSS sections: the pack's, then style.css (a brand's) if any, layout variants resolved."""
    return css_sections(st["name"], st["layout"], st.get("css"))


# --------------------------------------------------------------------------- fonts

def font_path(fid: str, download: bool = True, quiet: bool = False) -> Path | None:
    """A local copy of font `fid` from fonts.json: env EV_FONT (body font only), system fonts, the cache,
    then the release download (checked against its SHA-256)."""
    allf = fonts()
    if fid not in allf:
        raise StyleError(f"unknown font '{fid}': {', '.join(allf)}")
    f = allf[fid]
    env = os.environ.get("EV_FONT")
    if fid == "noto-sans-sc" and env and Path(env).exists():
        return Path(env)
    cands = []
    names = f.get("system") or []
    if os.name == "nt":
        for d in (Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
                  Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"):
            cands += [d / n for n in names]
    else:
        for d in ("/usr/share/fonts", str(Path.home() / "Library/Fonts"), "/Library/Fonts", str(Path.home() / ".fonts")):
            for n in names:
                cands += list(Path(d).glob(f"**/{n}")) if Path(d).is_dir() else []
    for c in cands:
        if c.is_file():
            return c
    dst = CACHE / f["file"]
    if dst.is_file() and voices.sha256(dst) == f["sha256"]:
        return dst
    if not download:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    errors = []
    for u in [x for x in (f.get("url"), f.get("mirror")) if x]:
        if not quiet:
            print(f"  downloading font '{fid}' ({f['license']}) <- {u}", file=sys.stderr, flush=True)
        try:
            voices._download(u, dst, f["sha256"])
            return dst
        except Exception as e:  # noqa: BLE001 - next URL
            errors.append(f"{u}: {e}")
    raise StyleError(f"font '{fid}' could not be downloaded:\n" + "".join(f"    {e}\n" for e in errors)
                     + f"  fix: download {f['file']} from {f.get('source_url')} and put it at {dst} (SHA-256 {f['sha256']})")


def describe(st: dict) -> str:
    pk, cn, nm = st["picks"], st["counts"], st["pick_names"]
    return (f"style {st['name']} ({st['label']}{', 推荐' if st['auto'] else ''}) · accent {pk['accent'] + 1}/{cn['accent']} {nm['accent']}"
            f" · layout {pk['layout'] + 1}/{cn['layout']} {nm['layout']} · transitions {pk['transitions'] + 1}/{cn['transitions']} ({nm['transitions']})"
            f" · track {pk['track'] + 1}/{cn['track']} {nm['track']}")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if args[:1] == ["--fonts"]:
        bad = 0
        for fid, f in fonts().items():
            try:
                print(f"✓ {fid:<16} {f['license']:<8} {font_path(fid)}")
            except StyleError as e:
                bad += 1
                print(f"✗ {fid:<16} {e}")
        sys.exit(1 if bad else 0)
    if args:
        name, hits = recommend(" ".join(args))
        print(f"推荐: {name} ({packs()[name]['label']})")
        for k, h in hits.items():
            print(f"  {k:<11} {len(h)}  {' '.join(dict.fromkeys(h))}")
        return
    for k, v in packs().items():
        print(f"{k:<11} {v['label']}  适合：{v['fits']}  音乐 {', '.join(v['music']['tracks'])}")


if __name__ == "__main__":
    main()
