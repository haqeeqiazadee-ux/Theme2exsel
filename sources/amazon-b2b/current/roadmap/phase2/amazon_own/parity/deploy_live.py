"""Live deploy to fairfields.shop.

    python deploy_live.py --dry-run          # show what would ship
    python deploy_live.py

Order of operations, and why it is this order:
  1. Build the exact manifest digest for the batch.
  2. LINT every PHP file remotely BEFORE probing. A parse error caught here is
     a rollback; caught by a customer it is a white screen.
  3. PROBE the real routes. `functions.php` is nothing but requires, so the only
     honest proof is a page that renders.
  4. ROLL BACK THE WHOLE BATCH if any probe fails. Partial deploys are how a
     theme half-loads.

The staging rehearsal on dev.fairfields.shop already caught one fault this way
(an unguarded `require` of an unshipped email file that white-screened every
WooCommerce page). Everything below assumes that will happen again eventually.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from livessh import LiveGuardError, LiveSSH  # noqa: E402

PROBES = ("/", "/shop/", "/cart/", "/my-account/")
MARKER = "ffo-"          # the own-shell marker every themed route emits
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/127.0 Safari/537.36"
)


def _env() -> dict:
    out = {}
    p = REPO / ".env.local"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, _, v = line.partition("=")
                out[k.strip()] = v.strip()
    out.update({k: v for k, v in os.environ.items() if k.startswith("WP_SSH")})
    return out


def _manifest() -> list[tuple[str, str]]:
    sys.path.insert(0, str(REPO / "roadmap" / "phase2" / "amazon_own"))
    from deploy_amazon_own import FILES
    return [tuple(f) for f in FILES]


def _assets_manifest(path: pathlib.Path | None) -> list[tuple[str, str]]:
    if path is None:
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"BLOCKED: invalid --assets-manifest {path}: {exc}") from None
    if not isinstance(raw, list):
        raise SystemExit("BLOCKED: --assets-manifest must be JSON [[local, remote], ...]")
    files: list[tuple[str, str]] = []
    remotes: set[str] = set()
    for index, item in enumerate(raw):
        if (not isinstance(item, list) or len(item) != 2
                or not all(isinstance(value, str) and value for value in item)):
            raise SystemExit(
                f"BLOCKED: --assets-manifest entry {index} must be [local, remote]")
        local, remote = item
        local_path = pathlib.PurePath(local)
        remote_path = pathlib.PurePosixPath(remote)
        if local_path.is_absolute() or ".." in local_path.parts:
            raise SystemExit(
                f"BLOCKED: asset local path must stay inside the repository: {local!r}")
        if ("\\" in remote or remote_path.is_absolute() or ".." in remote_path.parts
                or remote_path.parts[:2] != ("wp-content", "uploads")):
            raise SystemExit(
                "BLOCKED: asset remote path must stay under "
                f"wp-content/uploads/: {remote!r}")
        if remote in remotes:
            raise SystemExit(f"BLOCKED: duplicate asset remote path: {remote!r}")
        remotes.add(remote)
        files.append((local, remote))
    return files


class _ImageReferences(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.urls: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "img":
            for name in ("src", "data-src", "data-lazy-src"):
                self._add(values.get(name))
        if tag in {"img", "source"}:
            for name in ("srcset", "data-srcset", "data-lazy-srcset"):
                srcset = values.get(name) or ""
                if not srcset.startswith("data:"):
                    for candidate in srcset.split(","):
                        self._add(candidate.strip().split(" ", 1)[0])
        for match in re.findall(r"url\(['\"]?([^)'\"]+)", values.get("style") or ""):
            self._add(match)

    def _add(self, value: str | None) -> None:
        if value and not value.startswith(("data:", "blob:")):
            self.urls.add(value)


def _image_urls(base_url: str, pages: list[tuple[str, str]]) -> list[str]:
    found: set[str] = set()
    for path, body in pages:
        parser = _ImageReferences()
        parser.feed(body)
        page_url = urljoin(f"{base_url.rstrip('/')}/", path.lstrip("/"))
        for value in parser.urls:
            url = urljoin(page_url, value)
            if urlparse(url).scheme in {"http", "https"}:
                found.add(url)
    return sorted(found)


def _probe_image(url: str) -> tuple[int, str]:
    marker = "__B13_HTTP__"
    result = subprocess.run(
        ["curl", "--silent", "--show-error", "--location", "--compressed",
         "--user-agent", BROWSER_UA, "--output", os.devnull,
         "--write-out", f"{marker}%{{http_code}}|%{{content_type}}", url],
        capture_output=True, text=True, timeout=30, check=False,
    )
    tail = result.stdout.rsplit(marker, 1)[-1] if marker in result.stdout else "0|"
    code_text, _, content_type = tail.partition("|")
    try:
        code = int(code_text)
    except ValueError:
        code = 0
    return code, content_type.strip().lower()


def _probe(base: str, path: str) -> tuple[int, int, str]:
    url = f"{base.rstrip('/')}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "exsel-deploy-probe"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode("utf-8", "replace")
            return r.status, len(body), body
    except Exception as exc:                       # noqa: BLE001
        return 0, 0, str(exc)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--docroot", default=os.environ.get(
        "DEPLOY_DOCROOT", "~/domains/fairfields.shop/public_html"))
    ap.add_argument("--base-url", default=os.environ.get(
        "DEPLOY_BASE_URL", "https://fairfields.shop"))
    ap.add_argument("--assets-manifest", type=pathlib.Path,
                    help="JSON [[local, wp-content/uploads/...)], ...")
    args = ap.parse_args()

    theme_files = _manifest()
    asset_files = _assets_manifest(args.assets_manifest)
    files = theme_files + asset_files
    sig = os.environ.get("DEPLOY_SIGNATURE", "").strip()

    theme_rel = "wp-content/themes/electro-child"
    try:
        ssh = LiveSSH(_env(), args.docroot, files, sig, REPO)
    except LiveGuardError as exc:
        raise SystemExit(str(exc)) from None
    print(f"manifest  : {ssh.digest[:16]}...")
    print(f"target    : {args.docroot}  ({len(files)} files)")

    if args.dry_run:
        for local, remote in theme_files:
            print(f"   would ship {local} -> {theme_rel}/{remote}")
        for local, remote in asset_files:
            print(f"   would ship {local} -> {remote}")
        return 0

    ssh.connect()
    receipts: list[dict] = []
    try:
        print(f"backup    : {ssh.begin_backup()}")
        for local, remote in theme_files:
            src = REPO / local
            receipts.append(ssh.put(src, f"{theme_rel}/{remote}"))
        for local, remote in asset_files:
            src = REPO / local
            receipts.append(ssh.put(src, remote))
        print(f"uploaded  : {len(receipts)} files, all hash-verified")

        print("lint      :", end=" ")
        bad = []
        for _local, remote in theme_files:
            out = ssh.lint_php(f"{theme_rel}/{remote}")
            if out not in ("n/a", "") and "No syntax errors" not in out:
                bad.append(f"{remote}: {out[:80]}")
        print("clean" if not bad else f"FAILED\n   " + "\n   ".join(bad))
        if bad:
            raise RuntimeError("remote php -l failed")

        print("purge     :", ssh.purge_cache().splitlines()[-1] if ssh.purge_cache() else "ok")

        print("probes    :")
        failures = []
        pages: list[tuple[str, str]] = []
        for path in PROBES:
            code, size, body = _probe(args.base_url, path)
            ok = code == 200 and size > 5000 and "fatal error" not in body.lower()
            print(f"   {'OK ' if ok else 'FAIL'} {code} {path:<16} {size}B")
            if not ok:
                failures.append(path)
            else:
                pages.append((path, body))
        image_urls = _image_urls(args.base_url, pages)
        print(f"assets    : {len(image_urls)} markup-referenced images")
        for url in image_urls:
            code, content_type = _probe_image(url)
            ok = code == 200 and content_type.startswith("image/")
            print(f"   {'OK ' if ok else 'FAIL'} {code} {content_type or '-':<24} {url}")
            if not ok:
                failures.append(url)
        if failures:
            raise RuntimeError(f"probe failure on {failures}")

    except Exception as exc:                       # noqa: BLE001
        print(f"\nDEPLOY FAILED: {exc}\nROLLING BACK THE WHOLE BATCH")
        for line in ssh.rollback(receipts):
            print(f"   {line}")
        ssh.purge_cache()
        ssh.close()
        return 1

    print(json.dumps({"digest": ssh.digest, "files": len(receipts),
                      "backup": ssh.backup_dir}, indent=1))
    ssh.close()
    print("\nLIVE DEPLOY COMPLETE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
