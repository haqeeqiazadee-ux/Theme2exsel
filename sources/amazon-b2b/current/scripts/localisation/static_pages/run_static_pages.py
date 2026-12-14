"""Resumable, one-locale-at-a-time WP-CLI runner for Exsel's generic pages."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"
REMOTE_SCRIPT = "../theme2exsel-handover-20260926/sync_static_pages.php"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ssh-key", type=Path, required=True)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    slugs = [row["slug"] for key, row in registry.items() if key != "en_GB"]
    for slug in slugs:
        receipt_path = args.out / f"generic-pages-{slug}.json"
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            if len(receipt.get("results", [])) == 3 and receipt.get("targets_restored"):
                print(f"{slug}: prior receipt verified", flush=True)
                continue
        cmd = [
            "ssh", "-i", str(args.ssh_key), "-p", "65002", "-o", "BatchMode=yes",
            args.remote,
            f"cd domains/shop.exsel.ai/public_html && wp --user=1 eval-file {REMOTE_SCRIPT} {slug}",
        ]
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=180)
        lines = [line for line in proc.stdout.splitlines() if line.lstrip().startswith("{")]
        if proc.returncode or not lines:
            raise RuntimeError(f"{slug}: exit={proc.returncode}; {proc.stderr[-800:]} {proc.stdout[-800:]}")
        receipt = json.loads(lines[-1])
        if receipt.get("locale") != slug or len(receipt.get("results", [])) != 3 or not receipt.get("targets_restored"):
            raise RuntimeError(f"{slug}: invalid receipt {receipt}")
        receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{slug}: 3 linked published generic pages", flush=True)


if __name__ == "__main__":
    main()
