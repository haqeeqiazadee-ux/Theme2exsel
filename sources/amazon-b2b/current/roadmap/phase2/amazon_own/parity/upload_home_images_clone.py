"""WP-N: ship the localised homepage image variants to the DEV CLONE.

Root cause this closes
----------------------
`rewrite_home_images.py` rewrote the homepage markup to serve every tile/card
image from ``/wp-content/uploads/ff-home/<key>-<w>.<ext>``. The variants it
depends on are generated into a MACHINE-LOCAL cache. No deploy tool in this
repo ships ``wp-content/uploads/`` -- ``deploy_clone.py`` / ``deploy_live.py``
are both hardcoded to ``wp-content/themes/electro-child``. So the markup went
out and the pixels never did: every tile image 404s and the reader sees the
``--tileground`` pastel through a broken <img>, i.e. "empty coloured blocks".

This is the missing step. It is delivery-only: same images, same keys, same
markup. Nothing about product data, taxonomy, or publication is touched.

Dev clone only, by construction: every remote path goes through DevSSH's
dev-docroot guard, which raises on anything that resolves outside
``dev.fairfields.shop``. There is deliberately no production target here.

Idempotent: a variant whose remote sha256 already equals the local one is
skipped, so re-running is cheap and safe.

Usage:
    python upload_home_images_clone.py --plan     # inventory only, no writes
    python upload_home_images_clone.py --upload   # upload missing/changed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import posixpath
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devssh import DevSSH  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]
MANIFEST = REPO / "roadmap/phase2/homepage_build/assets/home-image-manifest.json"
CACHE = pathlib.Path(
    r"E:\claude-codex-state\claude-temp\C--Users-PC-skill-webhook"
    r"\b1bbfbbe-296c-45b6-8504-bb5c04b1bb1e\scratchpad\ff-home-images"
)
VARIANTS = CACHE / "variants"
REMOTE_REL = "wp-content/uploads/ff-home"


def _sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _expected() -> list[pathlib.Path]:
    """Every file the manifest claims, resolved on disk. Manifest is the contract."""
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    entries = man.get("images") or man.get("entries") or []
    if not entries:
        entries = [v for v in man.values() if isinstance(v, dict) and "variants" in v]
    wanted: set[str] = set()
    for e in entries:
        # manifest schema: variants is a LIST of {w,h,file,bytes}; fallback a dict
        for v in e.get("variants") or []:
            name = v.get("file") if isinstance(v, dict) else v
            if name:
                wanted.add(pathlib.Path(str(name)).name)
        fb = e.get("fallback")
        if isinstance(fb, dict):
            fb = fb.get("file")
        if fb:
            wanted.add(pathlib.Path(str(fb)).name)
    on_disk = {p.name: p for p in VARIANTS.iterdir() if p.is_file()}
    # Union: manifest is authoritative, but never silently drop a generated file.
    names = sorted(wanted | set(on_disk))
    missing = [n for n in names if n not in on_disk]
    if missing:
        raise SystemExit(
            f"BLOCKED: {len(missing)} manifest variant(s) absent from the local cache, "
            f"e.g. {missing[:5]}. Re-run localise_home_images.py --fetch first."
        )
    return [on_disk[n] for n in names]


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan", action="store_true", help="inventory only, no writes")
    g.add_argument("--upload", action="store_true", help="upload missing/changed")
    args = ap.parse_args()

    if not VARIANTS.is_dir():
        raise SystemExit(f"BLOCKED: variant cache not found at {VARIANTS}")
    files = _expected()
    total = sum(f.stat().st_size for f in files)
    print(f"variants={len(files)} bytes={total} ({total/1048576:.2f} MiB) -> {REMOTE_REL}")

    if args.plan:
        print("PLAN ONLY - no remote writes performed.")
        return 0

    uploaded = skipped = 0
    with DevSSH() as ssh:
        # One cheap round-trip for the whole remote inventory beats 228 stat calls.
        rc, out, _ = ssh.sh(f"sha256sum {ssh.rpath(REMOTE_REL)}/* 2>/dev/null || true")
        remote = {}
        for line in out.splitlines():
            parts = line.split()
            if len(parts) == 2:
                remote[posixpath.basename(parts[1])] = parts[0]

        for f in files:
            rel = f"{REMOTE_REL}/{f.name}"
            if remote.get(f.name) == _sha256(f):
                skipped += 1
                continue
            ssh.put(f, rel)
            uploaded += 1

        rc, out, _ = ssh.sh(f"ls -1 {ssh.rpath(REMOTE_REL)} | wc -l")
        remote_count = out.strip()

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"uploaded={uploaded} skipped={skipped} remote_files={remote_count} at={stamp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
