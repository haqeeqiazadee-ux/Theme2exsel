"""Draft set 3: WooCommerce transactional email subjects/headings.

Grep evidence (2026-09-25): no file matching *email* under
roadmap/phase2/amazon_own/theme2exsel/, and no `woocommerce_email` hook anywhere in
the theme. theme2exsel adds no custom transactional email content and overrides no
WooCommerce email template - confirmed, not assumed.

Per the task card: "if none beyond core, say so and produce the nl_NL list of the
core email types with the official pack's Dutch names for the reviewer to confirm."
This module is deterministic (no pod call): the 11 WC core email type ids and their
English default titles are WooCommerce's own fixed catalogue
(WC_Emails::init_transactional_emails), and the proposed nl_NL names are recalled
from the WooCommerce Dutch language pack (translate.wordpress.org), not re-fetched
live this run - every proposed name is labelled [R] and must be confirmed by the
reviewer against the current official nl_NL.po before use.
"""
from __future__ import annotations

import pathlib

EVIDENCE_NOTE = (
    "No custom email content found in theme2exsel: no *email* file under "
    "roadmap/phase2/amazon_own/theme2exsel/, and no `woocommerce_email` hook in the theme "
    "(checked 2026-09-25 by grep). The list below is WooCommerce's own core email catalogue, "
    "for the reviewer to confirm against the live nl_NL language pack before launch."
)

# id, English default subject/heading (WooCommerce core defaults), proposed nl_NL name [R]
CORE_EMAILS = [
    ("new_order", "New order", "Nieuwe bestelling"),
    ("cancelled_order", "Cancelled order", "Geannuleerde bestelling"),
    ("failed_order", "Failed order", "Mislukte bestelling"),
    ("customer_on_hold_order", "Order on-hold", "Bestelling in de wacht"),
    ("customer_processing_order", "Processing order", "Bestelling in verwerking"),
    ("customer_completed_order", "Completed order", "Voltooide bestelling"),
    ("customer_refunded_order", "Refunded order", "Terugbetaalde bestelling"),
    ("customer_invoice", "Customer invoice / Order details", "Factuur / bestelgegevens klant"),
    ("customer_note", "Customer note", "Notitie voor klant"),
    ("customer_reset_password", "Reset password", "Wachtwoord opnieuw instellen"),
    ("customer_new_account", "New account", "Nieuw account"),
]


def render_markdown() -> str:
    lines = [
        "# WooCommerce transactional emails - nl_NL",
        "",
        "> **DRAFT - requires native + legal review.** Not for publication.",
        "",
        f"{EVIDENCE_NOTE}",
        "",
        "| id | EN default | Proposed nl_NL name | Label |",
        "|---|---|---|---|",
    ]
    for email_id, en, nl in CORE_EMAILS:
        lines.append(f"| `{email_id}` | {en} | {nl} | [R] not re-verified live this run - confirm against translate.wordpress.org WooCommerce nl_NL |")
    lines.append("")
    lines.append("No email subject-line or heading COPY is drafted here (there is no bespoke source string to translate); "
                  "WooCommerce ships its own nl_NL strings for these titles via its core language pack once installed. "
                  "This table exists so the reviewer can confirm theme2exsel introduces no divergent English-only email copy.")
    return "\n".join(lines)


def run(out_dir: pathlib.Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "email-types.nl_NL.draft.md"
    out_path.write_text(render_markdown(), encoding="utf-8")
    return {"path": str(out_path), "count": len(CORE_EMAILS), "custom_email_copy_found": False}
