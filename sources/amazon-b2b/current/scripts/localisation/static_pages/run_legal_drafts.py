"""Translate policy review drafts through the site's stored DeepL connection, privately."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"
SOURCE = Path(__file__).with_name("legal_source.json")
REMOTE_DIR = "domains/shop.exsel.ai/theme2exsel-handover-20260926"


def run(cmd: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(f"exit={proc.returncode}: {proc.stderr[-800:]} {proc.stdout[-800:]}")
    return proc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ssh-key", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--locales", help="Comma-separated locale slugs for this run")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    expected_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    selected = set(args.locales.split(",")) if args.locales else None
    for key, row in registry.items():
        if key in ("en_GB", "en_US"):
            continue
        slug = row["slug"]
        if selected is not None and slug not in selected:
            continue
        local = args.out / f"{slug}.json"
        if not local.exists():
            remote_cmd = (
                "cd domains/shop.exsel.ai/public_html && "
                f"wp --user=1 eval-file ../theme2exsel-handover-20260926/translate_legal_drafts.php {slug}"
            )
            run(["ssh", "-i", str(args.ssh_key), "-p", "65002", "-o", "BatchMode=yes", args.remote, remote_cmd])
            run([
                "scp", "-i", str(args.ssh_key), "-P", "65002",
                f"{args.remote}:{REMOTE_DIR}/legal-drafts-v2/{slug}.json", str(local),
            ])
        draft = json.loads(local.read_text(encoding="utf-8"))
        if draft["locale"] != slug or draft["source_sha256"] != expected_hash or set(draft["pages"]) != set(source):
            raise RuntimeError(f"{slug}: draft identity mismatch")
        for name, content in draft["pages"].items():
            original = source[name]["content"]
            if (content["headings"] != original.count("<h2>")
                    or "Fairfields" in content["content"] or "Qogita" in content["content"]
                    or ("admin@shop.exsel.ai" in original and not content["preserves_email"])
                    or ("Exsel AI Inc." in original and not content["preserves_entity"])):
                raise RuntimeError(f"{slug}/{name}: source fact or structure mismatch")
        print(f"{slug}: {len(source)} private legal drafts verified", flush=True)


if __name__ == "__main__":
    main()
