"""Brands (品牌层) and formats (栏目层). See references/formats.md.

Two layers on top of the generic skeleton (flow, design system, EVKit, style packs):

    brands/<id>/brand.json     one account: colours (a style pack + theme overrides), fonts, cover template,
                               voice, music, outro card. The same in every video of that account.
    brands/<id>/brand.css      optional extra CSS (same `/* @section <id> */` format as templates/styles/*.css),
                               appended after the style pack's CSS in the video and the cover
    brands/<id>/cover.html     optional cover template; `ev.py init --brand <id>` copies it instead of the default
    formats/<id>/meta.json     one recurring column (栏目): status draft / candidate / stable / retired, version,
                               changelog, videos made with it, keywords used to match a topic
    formats/<id>/format.md     what fits, scene-by-scene script structure, length, pacing, cover title, platform copy
    formats/<id>/example/script.json   a sample script

script.json:
    "brand": "zhijing-xingzhe"     brand defaults go under the script's own values (script wins key by key):
                                   style (name, accent, layout, theme, fonts ...), voice, music
    "format": "one-minute"         which column this video follows (checked to exist; printed by build)
Neither field: everything works exactly as before.

    python formats.py                     list brands and formats (status, version, videos)
    python formats.py "<topic>"           match a topic against candidate / stable formats
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BRANDS = ROOT / "brands"
FORMATS = ROOT / "formats"
STATUSES = ("draft", "candidate", "stable", "retired")
MATCHABLE = ("candidate", "stable")   # a new topic is matched only against these; drafts wait for review
MAX_LIVE = 5                          # 起号阶段：栏目总数（不含 retired）不超过 5 个


class FormatError(RuntimeError):
    pass


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise FormatError(f"{p}: {e}")


# --------------------------------------------------------------------------- brands

def brands() -> dict:
    if not BRANDS.is_dir():
        return {}
    return {d.name: _read(d / "brand.json") for d in sorted(BRANDS.iterdir()) if (d / "brand.json").exists()}


def brand(bid: str) -> dict:
    allb = brands()
    for k, v in allb.items():
        if bid in (k, v.get("name")):
            return {**v, "id": k, "dir": str(BRANDS / k)}
    raise FormatError(f"unknown brand '{bid}': " + (", ".join(f"{k} ({v.get('name', '')})" for k, v in allb.items()) or "none in brands/"))


# --------------------------------------------------------------------------- formats

def formats() -> dict:
    if not FORMATS.is_dir():
        return {}
    out = {}
    for d in sorted(FORMATS.iterdir()):
        if (d / "meta.json").exists():
            m = _read(d / "meta.json")
            if m.get("status") not in STATUSES:
                raise FormatError(f"{d / 'meta.json'}: status must be one of {', '.join(STATUSES)}")
            out[d.name] = m
    return out


def fmt(fid: str) -> dict:
    allf = formats()
    for k, v in allf.items():
        if fid in (k, v.get("label")):
            return {**v, "id": k, "dir": str(FORMATS / k)}
    raise FormatError(f"unknown format '{fid}': " + (", ".join(f"{k} ({v.get('label', '')})" for k, v in allf.items()) or "none in formats/"))


def match(text: str) -> list[tuple[str, int, list[str]]]:
    """Formats ranked by keyword hits in `text` -> [(id, score, hits)], all statuses (caller filters by status)."""
    t = text.lower()
    res = []
    for k, v in formats().items():
        hits = [w for w in v.get("keywords", []) if w.lower() in t]
        res.append((k, len(hits), hits))
    return sorted(res, key=lambda r: -r[1])


def live_count() -> int:
    return sum(1 for v in formats().values() if v["status"] != "retired")


# --------------------------------------------------------------------------- script.json

def apply(data: dict) -> dict:
    """Brand defaults under the script's own values; `_brand` / `_format` added. No brand/format: returned unchanged."""
    out = dict(data)
    bid, fid = data.get("brand"), data.get("format")
    if fid:
        f = fmt(fid)
        out["_format"] = {"id": f["id"], "label": f.get("label", ""), "status": f["status"], "version": f.get("version", "")}
    if not bid:
        return out
    b = brand(bid)
    bs = dict(b.get("style") or {})
    css = Path(b["dir"]) / "brand.css"
    if css.exists():
        bs.setdefault("css", str(css))
    raw = data.get("style")
    mine = raw if isinstance(raw, dict) else {"name": raw} if raw else {}
    style = {**bs, **mine}
    if "theme" in bs and "theme" in mine:
        style["theme"] = {**bs["theme"], **mine["theme"]}
    if "fonts" in bs and "fonts" in mine:
        style["fonts"] = {**bs["fonts"], **mine["fonts"]}
    out["style"] = style
    if b.get("voice"):
        out["voice"] = {**b["voice"], **(data.get("voice") or {})}
    m = data.get("music")
    if b.get("music") and m is not False:
        out["music"] = {**b["music"], **(m or {})}
    out["_brand"] = {"id": b["id"], "name": b.get("name", b["id"]), "handle": b.get("handle", ""),
                     "cover": str(Path(b["dir"]) / "cover.html") if (Path(b["dir"]) / "cover.html").exists() else ""}
    return out


def describe(data: dict) -> str:
    parts = []
    if data.get("_brand"):
        parts.append(f"brand {data['_brand']['id']} ({data['_brand']['name']})")
    if data.get("_format"):
        f = data["_format"]
        parts.append(f"format {f['id']} ({f['label']}, {f['status']}, v{f['version']})")
    return " · ".join(parts)


def listing(topic: str = "") -> str:
    lines = []
    bs = brands()
    lines.append(f"品牌（brands/）{len(bs)} 个")
    for k, v in bs.items():
        st = v.get("style") or {}
        lines.append(f"  {k:<18} {v.get('name', '')}  风格包 {st.get('name', '-')} · 音色 {(v.get('voice') or {}).get('preset', '默认')}")
    fs = formats()
    live = live_count()
    lines.append(f"栏目（formats/）{len(fs)} 个，其中在用 {live} 个（不含 retired，上限 {MAX_LIVE}）" + ("  ✗ 超过上限" if live > MAX_LIVE else ""))
    for k, v in fs.items():
        lines.append(f"  {k:<18} {v.get('label', ''):<10} {v['status']:<9} v{v.get('version', '')}  用过 {len(v.get('videos', []))} 次  适合：{v.get('fits', '')}")
    if topic:
        lines.append(f"\n“{topic}”")
        ranked = [r for r in match(topic) if r[1]]
        ok = [r for r in ranked if fs[r[0]]["status"] in MATCHABLE]
        if ok:
            k, n, h = ok[0]
            lines.append(f"  → 匹配栏目 {k}（{fs[k].get('label', '')}，{fs[k]['status']}），命中 {n}：{' '.join(h)}")
        else:
            lines.append("  → 没有匹配的 candidate / stable 栏目：设计新版式，建 formats/<新名>/（status=draft），交付时说明")
        for k, n, h in ranked:
            if fs[k]["status"] not in MATCHABLE:
                lines.append(f"  （{k} 命中 {n}，但 status={fs[k]['status']}，不参与自动匹配；任务点名这个栏目时照样用）")
    return "\n".join(lines)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(listing(" ".join(sys.argv[1:])))
    except FormatError as e:
        sys.exit(f"✗ {e}")


if __name__ == "__main__":
    main()
