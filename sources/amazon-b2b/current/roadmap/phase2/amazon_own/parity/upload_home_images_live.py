"""Signature-gated, additive-only live upload for homepage image variants.

The signed manifest is reports/qa/ff-home-upload-manifest-2026-08-17.json.
This command refuses to proceed if the target ff-home directory already exists.

Usage:
    python upload_home_images_live.py --digest
    DEPLOY_SIGNATURE=<signature> python upload_home_images_live.py --deploy
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[3]
RECEIPT = REPO / "reports/qa/ff-home-upload-manifest-2026-08-17.json"
REMOTE_DIR = "wp-content/uploads/ff-home"
BASE_URL = "https://fairfields.shop"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0 Safari/537.36"
)

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from livessh import LiveGuardError, LiveSSH  # noqa: E402
import deploy_signing  # noqa: E402


def _env() -> dict[str, str]:
    values: dict[str, str] = {}
    env_file = REPO / ".env.local"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip()
    values.update({k: v for k, v in os.environ.items() if k.startswith("WP_SSH")})
    return values


def _manifest() -> tuple[list[dict], list[tuple[str, str]]]:
    data = json.loads(RECEIPT.read_text(encoding="utf-8"))
    entries = data["manifest"]
    if len(entries) != 228 or data.get("files") != 228:
        raise SystemExit(f"BLOCKED: expected 228 receipt entries, got {len(entries)}")
    if sum(int(e["bytes"]) for e in entries) != 1_083_340:
        raise SystemExit("BLOCKED: receipt byte total is not 1,083,340")

    seen: set[str] = set()
    for entry in entries:
        local = pathlib.Path(entry["local"])
        remote = entry["remote"]
        if not local.is_file():
            raise SystemExit(f"BLOCKED: missing local variant {local}")
        if remote in seen or not remote.startswith(REMOTE_DIR + "/"):
            raise SystemExit(f"BLOCKED: duplicate or out-of-scope remote path {remote}")
        if "/" in remote[len(REMOTE_DIR) + 1 :]:
            raise SystemExit(f"BLOCKED: nested remote path {remote}")
        seen.add(remote)
        content = local.read_bytes()
        if len(content) != entry["bytes"]:
            raise SystemExit(f"BLOCKED: byte mismatch for {local.name}")
        if hashlib.sha256(content).hexdigest() != entry["sha256"]:
            raise SystemExit(f"BLOCKED: sha256 mismatch for {local.name}")

    files = [(e["local"], e["remote"]) for e in entries]
    return entries, files


def _curl(*args: str) -> str:
    result = subprocess.run(
        ["curl.exe", "-sS", "--compressed", "-A", USER_AGENT, *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def _homepage_urls() -> tuple[str, list[str]]:
    html = _curl(BASE_URL + "/")
    paths = sorted(set(re.findall(
        r'''(?:src|data-src)=["'](https?://shop\.exsel\.ai)?(/wp-content/uploads/ff-home/[^"'\s,]+)''',
        html,
        flags=re.IGNORECASE,
    )))
    urls = [BASE_URL + path for _host, path in paths]
    if len(urls) != 44:
        raise RuntimeError(f"homepage path drift: expected 44 tile src URLs, got {len(urls)}")
    return html, urls


def _probe(urls: list[str]) -> list[dict[str, str]]:
    results = []
    for url in urls:
        fields = _curl("-o", "NUL", "-w", "%{http_code}\t%{content_type}", url).split("\t", 1)
        results.append({"url": url, "status": fields[0], "content_type": fields[1]})
    return results


def _summarise(label: str, results: list[dict[str, str]]) -> None:
    ok = sum(r["status"] == "200" and r["content_type"].startswith("image/") for r in results)
    statuses: dict[str, int] = {}
    for result in results:
        statuses[result["status"]] = statuses.get(result["status"], 0) + 1
    print(f"{label}: image_200={ok}/{len(results)} statuses={statuses}")


def main() -> int:
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--digest", action="store_true")
    action.add_argument("--deploy", action="store_true")
    parser.add_argument("--docroot", default="~/domains/fairfields.shop/public_html")
    args = parser.parse_args()

    entries, files = _manifest()
    digest = deploy_signing.manifest_digest(files)
    print(f"files={len(entries)} bytes={sum(e['bytes'] for e in entries)}")
    print(f"digest={digest}")
    if args.digest:
        return 0

    signature = os.environ.get("DEPLOY_SIGNATURE", "").strip()

    ssh = LiveSSH(_env(), args.docroot, files, signature, REPO)
    print(f"manifest: {ssh.digest}")
    ssh.connect()
    uploaded: list[dict] = []
    created = False
    try:
        target = ssh._resolve(REMOTE_DIR)  # guarded absolute path for the exact card scope
        exists = ssh.sh(f"test -e '{target}' && echo EXISTS || echo ABSENT")
        if exists != "ABSENT":
            raise RuntimeError(f"unexpected existing target directory: {REMOTE_DIR}")

        _html_before, urls = _homepage_urls()
        before = _probe(urls)
        _summarise("before", before)

        ssh.sh(f"mkdir -p '{target}'", write=True)
        created = True
        for entry in entries:
            uploaded.append(ssh.put(pathlib.Path(entry["local"]), entry["remote"]))
        remote_count = ssh.sh(f"find '{target}' -maxdepth 1 -type f | wc -l")
        remote_bytes = ssh.sh(f"find '{target}' -maxdepth 1 -type f -printf '%s\\n' | awk '{{s+=$1}} END {{print s+0}}'")
        if remote_count != "228" or remote_bytes != "1083340":
            raise RuntimeError(f"remote inventory mismatch files={remote_count} bytes={remote_bytes}")

        purge = ssh.purge_cache()
        print("purge:", purge.replace("\n", " | "))
        html_after, urls_after = _homepage_urls()
        if urls_after != urls or not all("/wp-content/uploads/ff-home/" in u for u in urls_after):
            raise RuntimeError("homepage asset references changed during deploy")
        after = _probe(urls_after)
        _summarise("after", after)
        if not all(r["status"] == "200" and r["content_type"].startswith("image/") for r in after):
            raise RuntimeError("one or more live tile asset probes failed")
        if "/wp-content/uploads/ff-home/" not in html_after:
            raise RuntimeError("homepage no longer references ff-home assets")

        print(json.dumps({
            "verdict": "PASS", "digest": digest, "uploaded": len(uploaded),
            "bytes": 1_083_340, "before": before, "after": after,
        }, indent=2))
        return 0
    except Exception:
        if created:
            target = ssh._resolve(REMOTE_DIR)
            ssh.sh(f"rm -rf -- '{target}'", write=True)
            ssh.purge_cache()
        raise
    finally:
        ssh.close()


if __name__ == "__main__":
    raise SystemExit(main())
