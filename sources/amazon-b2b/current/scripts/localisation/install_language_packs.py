"""Print (or explicitly execute) WP-CLI language-pack installation commands.

Registry-only planned locales are omitted.  The default mode is read-only and is the mode
documented in the handover; ``--execute`` is available for an operator on the WordPress host.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel" / "docs" / "locale-registry.json"


def commands() -> list[list[str]]:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    locales = [locale for locale, row in registry.items() if row["launch_state"] != "planned"]
    result: list[list[str]] = []
    for locale in locales:
        result.append(["wp", "language", "core", "install", locale])
        result.append(["wp", "language", "plugin", "install", "woocommerce", locale])
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="run commands instead of printing them")
    args = parser.parse_args()
    rows = commands()
    if not args.execute:
        for command in rows:
            print(" ".join(command))
        print(f"[language-packs] commands={len(rows)} mode=print-only")
        return 0
    for command in rows:
        subprocess.run(command, check=True)
    print(f"[language-packs] commands={len(rows)} mode=executed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
