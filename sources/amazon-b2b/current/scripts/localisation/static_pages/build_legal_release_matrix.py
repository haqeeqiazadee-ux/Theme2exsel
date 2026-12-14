"""Separate language readiness from legal approval for every configured locale."""
from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"
OUTPUT = ROOT / "docs/legal/qa/LEGAL_LOCALE_RELEASE_MATRIX_20260929.json"
MARKDOWN = OUTPUT.with_suffix(".md")


def main() -> None:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    rows = []
    for locale, row in registry.items():
        rows.append({
            "locale": locale,
            "route": "/" if row["slug"] == "en" else "/" + row["slug"] + "/",
            "destination": row["default_destination"],
            "theme_language_state": row["launch_state"],
            "legal_schedule_approval": row["legal_schedule_approval"],
            "review_draft_pages": len(row["legal_review_pages"]),
            "final_policy_pages": len(row["legal_pages"]),
            "paid_order_legal_release": False,
        })
    destinations = sorted({row["destination"] for row in rows})
    if len(rows) != 31 or len(destinations) != 29 or sum(row["review_draft_pages"] for row in rows) != 279:
        raise SystemExit("Unexpected locale, destination or policy count")
    result = {
        "as_of": "2026-09-29",
        "basis": "No counsel-approved destination schedule is evidenced in the reviewed pack; this is an evidence state, not proof no approval exists elsewhere.",
        "locale_count": len(rows),
        "destination_count": len(destinations),
        "approved_destinations_evidenced": 0,
        "rows": rows,
    }
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Exsel legal and language release matrix — 2026-09-29",
        "",
        result["basis"],
        "",
        "| Locale | Route | Destination | Theme language | Legal schedule | Review drafts | Paid-order legal release |",
        "| --- | --- | --- | --- | --- | ---: | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['locale']} | `{row['route']}` | {row['destination']} | {row['theme_language_state']} | "
            f"{row['legal_schedule_approval']} | {row['review_draft_pages']} | No evidenced approval |"
        )
    lines += ["", "A public draft is not a signed country schedule. Do not infer payment or shipment readiness from a language route.", ""]
    MARKDOWN.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(rows)} locales, {len(destinations)} destinations, 279 draft paths, zero evidenced approvals")


if __name__ == "__main__":
    main()
