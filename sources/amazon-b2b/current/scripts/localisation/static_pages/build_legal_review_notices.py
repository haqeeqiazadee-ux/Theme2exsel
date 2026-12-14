"""Generate the theme's legal-review warning map from the translation receipt."""
from __future__ import annotations

import json
from html import unescape
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs/legal/qa/LEGAL_NOTICE_TRANSLATIONS_20260929.json"
DEST = ROOT / "roadmap/phase2/amazon_own/theme2exsel/inc/legal-review-notices.php"
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8-sig"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    expected = {row["slug"] for row in registry.values()}
    if set(data["rows"]) != expected or len(expected) != 31:
        raise SystemExit("Legal notice translations do not match the 31 configured slugs")
    if any(not row["text"].strip() for row in data["rows"].values()):
        raise SystemExit("Empty legal review warning")
    payload = json.dumps({slug: unescape(data["rows"][slug]["text"]) for slug in sorted(expected)}, ensure_ascii=False)
    if "LEGAL_NOTICE_JSON" in payload:
        raise SystemExit("Unexpected nowdoc terminator")
    DEST.write_text(
        "<?php\n/** Generated review-warning copy. Source: docs/legal/qa/LEGAL_NOTICE_TRANSLATIONS_20260929.json. */\n"
        "defined( 'ABSPATH' ) || exit;\n\n"
        "function theme2exsel_legal_review_notice( $slug ) {\n"
        "\t$messages = json_decode( <<<'LEGAL_NOTICE_JSON'\n"
        + payload + "\nLEGAL_NOTICE_JSON\n, true );\n"
        "\treturn (string) ( $messages[ $slug ] ?? $messages['en'] );\n"
        "}\n",
        encoding="utf-8",
    )
    print(f"Generated {DEST.relative_to(ROOT)} with {len(expected)} locales")


if __name__ == "__main__":
    main()
