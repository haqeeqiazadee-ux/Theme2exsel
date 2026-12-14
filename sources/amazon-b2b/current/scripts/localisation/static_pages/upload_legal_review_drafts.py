"""Upload the verified 31-locale suite to the account-private WordPress handover."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(__file__).with_name("legal_source.json")
IMPORTER = Path(__file__).with_name("import_legal_review_drafts.php")
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"
REMOTE_DIR = "domains/shop.exsel.ai/theme2exsel-handover-20260926"
WP_DIR = "domains/shop.exsel.ai/public_html"


def run(command: list[str]) -> str:
    proc = subprocess.run(command, capture_output=True, text=True, timeout=900)
    if proc.returncode:
        raise RuntimeError(f"Command failed: {command[0]}: {proc.stderr[-600:]} {proc.stdout[-600:]}")
    return proc.stdout


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--drafts", type=Path, required=True)
    parser.add_argument("--ssh-key", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--import-drafts", action="store_true")
    args = parser.parse_args()
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    slugs = [row["slug"] for row in registry.values() if row["slug"] != "en"]
    if len(registry) != 31 or len(slugs) != 30 or any(not re.fullmatch(r"[a-z0-9-]+", slug) for slug in slugs):
        raise RuntimeError("Unexpected locale registry")
    files = [args.drafts / f"{slug}.json" for slug in slugs]
    for slug, path in zip(slugs, files):
        draft = json.loads(path.read_text(encoding="utf-8"))
        if draft.get("source_sha256") != source_hash or draft.get("locale") != slug or set(draft.get("pages", {})) != set(source):
            raise RuntimeError(f"Unverified draft: {slug}")
    run(["scp", "-i", str(args.ssh_key), "-P", "65002", *map(str, files), f"{args.remote}:{REMOTE_DIR}/legal-drafts-v2/"])
    run(["scp", "-i", str(args.ssh_key), "-P", "65002", str(IMPORTER), f"{args.remote}:{REMOTE_DIR}/import_legal_review_drafts.php"])
    base = ["ssh", "-i", str(args.ssh_key), "-p", "65002", "-o", "BatchMode=yes", args.remote]
    validate = f"cd {WP_DIR} && wp --user=1 eval-file ../theme2exsel-handover-20260926/import_legal_review_drafts.php validate-only"
    print(run(base + [validate]).strip(), flush=True)
    if args.import_drafts:
        command = f"cd {WP_DIR} && wp --user=1 eval-file ../theme2exsel-handover-20260926/import_legal_review_drafts.php"
        print(run(base + [command]).strip(), flush=True)


if __name__ == "__main__":
    main()
