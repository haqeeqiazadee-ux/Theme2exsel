"""Snapshot every uncommitted localisation artefact to a zip OUTSIDE the repo (Lane 0).

Pod work never lives on the pod: all inference results land in these local paths. This snapshot
protects them against repo cleanups until Codex commits. One receipt line.
Usage: python scripts/localisation/snapshot_localisation.py [--dest DIR]
"""
import argparse, hashlib, os, pathlib, sys, time, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATHS = [
    "research/localisation", "scripts/localisation", "scripts/icecat_audit", "scripts/storefront_guard",
    "scripts/runpod", "staging/polylang-spike", "roadmap/phase2/amazon_own/theme2exsel",
    "roadmap/phase2/amazon_own/prototype/scripts/package_theme.py", "roadmap/phase2/amazon_own/ff-amz-region.php",
    "config/exsel_region_contract.json", "config/exsel_destination_commerce_contract.json", "config/ollama_pod.json",
    "scripts/oneshot/check_destination_commerce_contract.py", "scripts/oneshot/check_region_contract_drift.py",
    "scripts/oneshot/generate_region_contract.py", "scripts/oneshot/ranked_to_woo.py",
    "tests/test_destination_commerce_contract.py", "tests/test_region_bootstrap_contract.py",
    "tests/test_region_bootstrap_behavior.py", "tests/test_storefront_amazon_allowlist.py",
    "tests/fixtures/destination_commerce_golden.json", "tests/php_harness/run_region_case.php",
    ".control-room/cards", ".control-room/founder-actions", ".control-room/checkpoints", ".control-room/ledger.jsonl",
    "dist/theme2exsel-1.1.0-dev.zip", "dist/theme2exsel-1.1.0-dev.receipt.json",
]
SKIP_DIRS = {"__pycache__", "node_modules", ".git", "cache", "db_data", "wp_data", "mysql", "html"}
SKIP_EXT = {".pyc"}
import re
SECRET_RE = re.compile(rb"rpa_[A-Za-z0-9]{20,}|ICECAT_(?:API|CONTENT)_ACCESS_TOKEN=\S{10,}|ICECAT_USERNAME=\S{3,}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=None)
    a = ap.parse_args()
    dest = pathlib.Path(a.dest) if a.dest else (pathlib.Path("E:/backups") if pathlib.Path("E:/").exists() else pathlib.Path.home() / "Projects" / "backups")
    dest.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = dest / f"nl-loc-snapshot-{stamp}.zip"
    n = 0
    skipped_secret = []
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in PATHS:
            p = ROOT / rel
            if not p.exists():
                continue
            files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
            for f in files:
                if any(part in SKIP_DIRS for part in f.relative_to(ROOT).parts) or f.suffix in SKIP_EXT:
                    continue
                if f.stat().st_size > 300 * 1024 * 1024:
                    continue
                head = f.read_bytes()[:200000] if f.suffix in {".py", ".json", ".md", ".log", ".txt", ".csv", ".php", ".yml", ".yaml", ".env"} else b""
                if SECRET_RE.search(head):
                    skipped_secret.append(str(f.relative_to(ROOT)))
                    continue
                z.write(f, f.relative_to(ROOT).as_posix())
                n += 1
    sha = hashlib.sha256(out.read_bytes()).hexdigest()[:16]
    print(f"receipt: SNAPSHOT {out} files={n} bytes={out.stat().st_size} sha={sha} secret_skips={len(skipped_secret)}")
    if skipped_secret:
        print("  skipped (secret marker):", ", ".join(skipped_secret[:5]))


if __name__ == "__main__":
    main()
