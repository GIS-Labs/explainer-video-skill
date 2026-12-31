"""Reference voices for the local TTS engines (CosyVoice / IndexTTS).

The presets live in assets/voices/voices.json: one entry per voice with its file name, SHA-256 and download
URLs. The .wav files ship with the git repo, but a skill copied without its binary files (e.g. imported as text
only) has just voices.json, so a missing or damaged voice is downloaded on first use:

  1. assets/voices/<file>                 (inside the skill, if the checksum matches)
  2. $EV_CACHE/voices/<file>              (default ~/.cache/explainer-video/voices)
  3. download from "url", then "mirror"   -> into assets/voices if writable, else the cache; checked again

    python voices.py [preset ...]         fetch / check presets (all when none given)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOICES = HERE.parent / "assets" / "voices"
CACHE = Path(os.environ.get("EV_CACHE", Path.home() / ".cache" / "explainer-video")) / "voices"


class VoiceError(RuntimeError):
    pass


def presets() -> dict:
    f = VOICES / "voices.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _good(p: Path, want: str) -> bool:
    return p.is_file() and (not want or sha256(p) == want)


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=d, prefix=".w-", delete=True):
            pass
        return True
    except OSError:
        return False


def locate(name: str, pr: dict | None = None) -> Path | None:
    """Local copy of preset `name` whose checksum matches, or None."""
    pr = pr or presets().get(name) or {}
    want = pr.get("sha256", "")
    for p in (VOICES / pr.get("file", ""), CACHE / pr.get("file", "")):
        if pr.get("file") and _good(p, want):
            return p
    return None


def _download(url: str, dst: Path, want: str) -> None:
    tmp = dst.with_name(dst.name + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "explainer-video"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        while chunk := r.read(1 << 16):
            f.write(chunk)
    got = sha256(tmp)
    if want and got != want:
        tmp.unlink(missing_ok=True)
        raise VoiceError(f"checksum mismatch (got {got[:12]}…, want {want[:12]}…)")
    os.replace(tmp, dst)


def ensure(name: str, quiet: bool = False) -> Path:
    """Path to a verified copy of preset `name`; downloads it when missing or damaged."""
    allp = presets()
    if name not in allp:
        raise VoiceError(f"unknown voice preset '{name}': {', '.join(allp) or 'assets/voices/voices.json missing'}")
    pr = allp[name]
    hit = locate(name, pr)
    if hit:
        return hit
    urls = [u for u in (pr.get("url"), pr.get("mirror")) if u]
    dest_dir = VOICES if _writable(VOICES) else CACHE
    dest_dir.mkdir(parents=True, exist_ok=True)
    dst = dest_dir / pr["file"]
    errors = []
    for u in urls:
        if not quiet:
            print(f"  downloading voice '{name}' <- {u}", file=sys.stderr, flush=True)
        try:
            _download(u, dst, pr.get("sha256", ""))
            return dst
        except Exception as e:  # noqa: BLE001 - network, HTTP, disk or checksum: try the next URL
            errors.append(f"{u}: {e}")
    raise VoiceError(
        f"voice '{name}' ({pr['file']}) is missing and could not be downloaded:\n"
        + "".join(f"    {e}\n" for e in errors or ["no download URL in voices.json"])
        + f"  fix: download it by hand from {urls[0] if urls else 'the GitHub repo GIS-Labs/explainer-video-skill'}\n"
        + f"       and put it at {VOICES / pr['file']}  (or {CACHE / pr['file']})\n"
        + (f"       SHA-256 must be {pr['sha256']}" if pr.get("sha256") else ""))


def ensure_all(names=None, quiet: bool = False) -> dict:
    """{name: Path or VoiceError} for every preset (or the given ones)."""
    out = {}
    for n in names or presets():
        try:
            out[n] = ensure(n, quiet)
        except VoiceError as e:
            out[n] = e
    return out


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    res = ensure_all(sys.argv[1:] or None)
    bad = 0
    for n, r in res.items():
        if isinstance(r, Path):
            print(f"✓ {n:<14} {r}")
        else:
            bad += 1
            print(f"✗ {n:<14} {r}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
