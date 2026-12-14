#!/usr/bin/env python3
"""Rebuild the Envision Connect email templates (Email Template Customizer, viwec_template posts 17124-17136).

Input: a JSON dump of the live templates (post id -> {subject, status, type, structure}), written by the
dump step of apply_templates.php. Output: the same ids with a new subject, status and viwec structure.

Every template gets one layout, in the style of Amazon and TikTok Shop order emails:
  logo | status label, headline, intro, key facts, main button | live block (progress, bank, refund, note)
  | items | order summary (payment, delivery, your note, totals) | order meta (VAT number) | invoice button
  | billing and delivery address | help | navy footer (company block, filled by envision-store-fixes.php)

Copy holds facts only. Anything that depends on the order is a [[env:name]] marker, filled at send time by
envision-email-blocks.php: progress, bank, refund, note, invoice. Placeholders in {braces} are viwec's own.
No delivery times, tracking numbers or refund timings are promised: the store records none of them.

Usage: python build_email_templates.py <live_dump.json> <out.json>
Prints one receipt line.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

NAVY = "#162447"
INK = "#0f172a"
BODY = "#334155"
MUTED = "#64748b"
TEAL = "#0f766e"
PANEL = "#f1f5f9"
SITE = "https://envision-connect.com"
ADMIN_ORDER = SITE + "/wp-admin/admin.php?page=wc-orders&action=edit&id={order_number}"
ACCOUNT = SITE + "/my-account/"
ORDERS = SITE + "/my-account/orders/"
RETURNS = SITE + "/returns-policy/"
TERMS = SITE + "/terms-and-conditions-of-sale/"
PRIVACY = SITE + "/privacy-policy/"

ORDER_TYPES = {
    "new_order", "cancelled_order", "failed_order", "customer_on_hold_order", "customer_processing_order",
    "customer_completed_order", "customer_refunded_order", "customer_partially_refunded_order",
    "customer_invoice", "customer_invoice_pending", "customer_note",
}
ADMIN_TYPES = {"new_order", "cancelled_order", "failed_order"}

# ---------------------------------------------------------------- copy, one entry per template type

FACTS = "Order number: <strong>#{order_number}</strong><br>Order date: <strong>{order_date}</strong><br>Order total: <strong>{order_total}</strong>"

COPY: dict[str, dict] = {
    "new_order": {
        "subject": "[Envision Connect] New order #{order_number} from {customer_name}",
        "label": "New order",
        "headline": "New order #{order_number}",
        "intro": "{customer_name} placed an order on {order_date_time}. Payment: {payment_method}. Delivery: {shipping_method}.",
        "facts": FACTS,
        "button": ("Open the order", ADMIN_ORDER),
        "blocks": ["note"],
    },
    "cancelled_order": {
        "subject": "[Envision Connect] Order #{order_number} cancelled ({customer_name})",
        "label": "Order cancelled",
        "headline": "Order #{order_number} has been cancelled",
        "intro": "The order from {customer_name}, placed on {order_date}, is now cancelled. Check whether a payment needs refunding and whether a supplier order needs stopping.",
        "facts": FACTS,
        "button": ("Open the order", ADMIN_ORDER),
        "blocks": [],
    },
    "failed_order": {
        "subject": "[Envision Connect] Payment failed for order #{order_number} ({customer_name})",
        "label": "Payment failed",
        "headline": "Payment failed for order #{order_number}",
        "intro": "The {payment_method} payment from {customer_name} did not go through, so the order is marked as failed. The customer has been emailed to try again.",
        "facts": FACTS,
        "button": ("Open the order", ADMIN_ORDER),
        "blocks": [],
    },
    "customer_on_hold_order": {
        "subject": "Order #{order_number} received: awaiting your payment",
        "label": "Awaiting payment",
        "headline": "Thanks, {first_name}. Your order is reserved",
        "intro": "We've received order #{order_number}. It is on hold until your payment of {order_total} arrives. As soon as it does, we'll confirm by email and start preparing your order.",
        "facts": FACTS,
        "button": ("View your order", ORDERS),
        "blocks": ["progress", "bank"],
    },
    "customer_processing_order": {
        "subject": "Your Envision Connect order #{order_number} is confirmed",
        "label": "Order confirmed",
        "headline": "Thanks for your order, {first_name}",
        "intro": "We've received your payment and order #{order_number} is confirmed. We're preparing it now and will email you when it has been dispatched.",
        "facts": FACTS,
        "button": ("View your order", ORDERS),
        "blocks": ["progress"],
    },
    "customer_completed_order": {
        "subject": "Your Envision Connect order #{order_number} has been dispatched",
        "label": "Dispatched",
        "headline": "Your order is on its way, {first_name}",
        "intro": "Good news: order #{order_number} has been dispatched (delivery service: {shipping_method}). If your delivery has a tracking number, we'll send it to you in an order update.",
        "facts": FACTS,
        "button": ("View your order", ORDERS),
        "blocks": ["progress"],
    },
    "customer_refunded_order": {
        "subject": "Refund issued for your order #{order_number}",
        "label": "Refund issued",
        "headline": "We've refunded your order",
        "intro": "Hi {first_name}, we've recorded a full refund on order #{order_number}. Refunds are handled as set out in our Returns &amp; RMA policy. If you have a question about your refund, reply to this email.",
        "facts": "Order number: <strong>#{order_number}</strong><br>Order date: <strong>{order_date}</strong><br>Refunded: <strong>[[env:refund]]</strong>",
        "button": ("View your order", ORDERS),
        "blocks": [],
    },
    "customer_partially_refunded_order": {
        "subject": "Partial refund issued for your order #{order_number}",
        "label": "Partial refund",
        "headline": "We've refunded part of your order",
        "intro": "Hi {first_name}, we've recorded a partial refund on order #{order_number}. Refunds are handled as set out in our Returns &amp; RMA policy. If you have a question about your refund, reply to this email.",
        "facts": "Order number: <strong>#{order_number}</strong><br>Order date: <strong>{order_date}</strong><br>This refund: <strong>[[env:refund]]</strong>",
        "button": ("View your order", ORDERS),
        "blocks": [],
    },
    "customer_invoice": {
        "subject": "Your invoice for Envision Connect order #{order_number}",
        "label": "Invoice",
        "headline": "Your invoice for order #{order_number}",
        "intro": "Hi {first_name}, here are the details of your order placed on {order_date}. To open, print or save your invoice, use the invoice button under the order summary.",
        "facts": FACTS,
        "button": ("View your order", ORDERS),
        "blocks": [],
    },
    "customer_invoice_pending": {
        "subject": "Payment needed for Envision Connect order #{order_number}",
        "label": "Payment needed",
        "headline": "Your order is ready for payment",
        "intro": "Hi {first_name}, order #{order_number} for {order_total} is waiting for payment. Use the button below to pay securely online. We'll start preparing your order as soon as payment is complete.",
        "facts": FACTS,
        "button": ("Pay for this order", "{payment_url}"),
        "blocks": [],
    },
    "customer_note": {
        "subject": "An update on your Envision Connect order #{order_number}",
        "label": "Order update",
        "headline": "An update on your order",
        "intro": "Hi {first_name}, we've added a note to order #{order_number}:",
        "facts": None,
        "button": ("View your order", ORDERS),
        "blocks": ["order_note"],
    },
    "customer_reset_password": {
        "subject": "Reset your Envision Connect password",
        "label": "Account security",
        "headline": "Reset your password",
        "intro": "Hi {user_login}, we received a request to reset the password for your Envision Connect account. Use the button below to choose a new one.",
        "facts": None,
        "button": ("Reset your password", "{reset_password_url}"),
        "after": "If you didn't ask for this, you can ignore this email. Your password stays the same until you choose a new one.",
        "blocks": [],
    },
    "customer_new_account": {
        "subject": "Welcome to Envision Connect: your trade account is ready",
        "label": "Welcome",
        "headline": "Welcome to Envision Connect",
        "intro": "Hi {user_login}, your trade account is ready. Sign in to place orders, follow them from your account, download VAT invoices and manage your delivery addresses.",
        "facts": "Username: <strong>{user_login}</strong><br>Email: <strong>{user_email}</strong>",
        "button": ("Go to your account", ACCOUNT),
        "after": "Forgotten your password? Use \"Lost your password?\" on the sign-in page.",
        "blocks": [],
    },
}

# ---------------------------------------------------------------- element builders

BORDERLESS = {
    "background-image": "none", "border-left-width": "0px", "border-top-width": "0px", "border-right-width": "0px",
    "border-bottom-width": "0px", "border-radius": "0px", "border-color": "#444444",
}


def text_el(html: str, width: int = 530, padding: str = "0px", line_height: str = "24px", bg: str = "transparent") -> dict:
    return {
        "type": "html/text",
        "style": {"width": f"{width}px", "line-height": line_height, "background-color": bg, "padding": padding, **BORDERLESS},
        "content": {"text": html}, "attrs": {}, "childStyle": {},
    }


def button_el(label: str, href: str) -> dict:
    return {
        "type": "html/button",
        "style": {"width": "530px", "font-size": "16px", "font-weight": "700", "color": "#ffffff", "line-height": "46px",
                  "text-align": "center", "padding": "22px 0px 0px"},
        "content": {"text": label}, "attrs": {"href": href},
        "childStyle": {"a": {"border-width": "0px", "border-radius": "6px", "border-color": NAVY, "border-style": "solid",
                             "background-color": NAVY, "width": "260px"}},
    }


def col(width: int, elements: list[dict]) -> dict:
    return {"props": {"style": {"padding": "0px", "background-color": "transparent", **BORDERLESS, "width": f"{width}px"}},
            "elements": {str(i): e for i, e in enumerate(elements)}}


def row(cols: list[dict], bg: str = "#ffffff", padding: str = "0px 35px") -> dict:
    return {"props": {"style_outer": {"padding": padding, "background-color": bg, **BORDERLESS, "width": "600px"},
                      "type": f"layout/grid{len(cols)}cols", "dataCols": str(len(cols))},
            "cols": {str(i): c for i, c in enumerate(cols)}}


def heading(text: str, width: int = 530) -> dict:
    return text_el(f'<p style="margin: 0;"><span style="font-size: 17px; color: {INK};"><strong>{text}</strong></span></p>',
                   width=width, padding="22px 0px 0px")


def marker(name: str) -> dict:
    return text_el(f"<p>[[env:{name}]]</p>", padding="0px")


def hero(c: dict) -> list[dict]:
    els = [
        text_el(f'<p style="margin: 0;"><span style="font-size: 12px; color: {TEAL}; letter-spacing: 1.5px;"><strong>{c["label"].upper()}</strong></span></p>',
                padding="6px 0px 0px", line_height="18px"),
        text_el(f'<p style="margin: 0;"><span style="font-size: 26px; color: {INK};"><strong>{c["headline"]}</strong></span></p>',
                padding="8px 0px 0px", line_height="34px"),
        text_el(f'<p style="margin: 0;"><span style="font-size: 16px; color: {BODY};">{c["intro"]}</span></p>',
                padding="14px 0px 0px", line_height="25px"),
    ]
    if "order_note" in c["blocks"]:
        els.append(marker("order_note"))
    if c.get("facts"):
        els.append(text_el(f'<p style="margin: 0;"><span style="font-size: 15px; color: {BODY};">{c["facts"]}</span></p>',
                           padding="16px 18px", line_height="26px", bg="#ffffff"))
    els.append(button_el(*c["button"]))
    if c.get("after"):
        els.append(text_el(f'<p style="margin: 0;"><span style="font-size: 14px; color: {MUTED};">{c["after"]}</span></p>',
                           padding="18px 0px 0px", line_height="22px"))
    for name in ("progress", "bank"):
        if name in c["blocks"]:
            els.append(marker(name))
    return els


def help_row(kind: str) -> dict:
    if kind == "admin":
        html = (f'<p style="margin: 0;"><span style="font-size: 14px; color: {BODY};">Sent to the store team. The customer\'s '
                f'contact details are in the billing address above.</span></p>')
    elif kind == "order":
        html = (f'<p style="margin: 0 0 6px;"><span style="font-size: 16px; color: {INK};"><strong>Need help with this order?</strong></span></p>'
                f'<p style="margin: 0;"><span style="font-size: 14px; color: {BODY};">Reply to this email, or contact '
                f'<a style="color: {TEAL};" href="mailto:sales@envision-connect.com">sales@envision-connect.com</a> '
                f'quoting order #{{order_number}}. '
                f'<a style="color: {TEAL};" href="{RETURNS}">Returns &amp; RMA policy</a> &middot; '
                f'<a style="color: {TEAL};" href="{TERMS}">Terms of sale</a> &middot; '
                f'<a style="color: {TEAL};" href="{PRIVACY}">Privacy policy</a></span></p>')
    else:
        html = (f'<p style="margin: 0;"><span style="font-size: 14px; color: {BODY};">Questions? Reply to this email or contact '
                f'<a style="color: {TEAL};" href="mailto:sales@envision-connect.com">sales@envision-connect.com</a>. '
                f'<a style="color: {TEAL};" href="{PRIVACY}">Privacy policy</a></span></p>')
    return row([col(530, [text_el(html, line_height="22px")])], bg=PANEL, padding="24px 35px")


def vals(x) -> list:
    """viwec stores rows, cols and elements as JSON objects keyed "0".."n"; a PHP round trip turns them into lists."""
    return list(x.values()) if isinstance(x, dict) else list(x or [])


def order_rows(live: dict, admin: bool) -> list[dict]:
    """Items, summary, order meta, invoice and addresses, reusing the live order elements so their own styles stay."""
    els = {}
    for r in vals(live["rows"]):
        for c in vals(r.get("cols")):
            for e in vals(c.get("elements")):
                els.setdefault(e["type"], e)
    detail = copy.deepcopy(els["html/order_detail"])
    detail["attrs"]["data-template"] = "3"
    subtotal = copy.deepcopy(els["html/order_subtotal"])
    subtotal["content"].update({"subtotal": "Items", "shipping": "Delivery", "refund-full": "Refunded in full", "refund-part": "Refunded"})
    total = copy.deepcopy(els["html/order_total"])
    total["content"]["order_total"] = "Order total"
    billing = copy.deepcopy(els["html/billing_address"])
    shipping = copy.deepcopy(els["html/shipping_address"])
    for e in (billing, shipping):
        e["style"]["padding"] = "8px 0px 0px"
    hook = {
        "type": "html/wc_hook", "style": {"width": "530px"}, "content": {}, "attrs": {"data-wc-hook": "woocommerce_email_order_meta"},
        "childStyle": {"h2": {"font-size": "17px", "font-weight": "700", "line-height": "22px", "color": INK, "background-color": "transparent", "padding": "6px 0px"},
                       ".td": {"font-size": "14px", "line-height": "22px", "padding": "4px 0px"}},
    }
    small = f'<p style="margin: 0;"><span style="font-size: 15px; color: {BODY};">{{}}</span></p>'
    left = [
        heading("Payment", 265), text_el(small.format("{payment_method}"), width=265, padding="4px 0px 0px", line_height="22px"),
        heading("Delivery", 265), text_el(small.format("{shipping_method}"), width=265, padding="4px 0px 0px", line_height="22px"),
    ]
    right = [heading("Order summary", 265), subtotal, total]
    rows = [
        row([col(530, [heading("Items in this order"), detail])], padding="10px 35px 0px"),
        row([col(265, left), col(265, right)], padding="10px 35px 0px"),
        row([col(530, [marker("note"), hook] + ([] if admin else [marker("invoice")]))], padding="0px 35px"),
        row([col(265, [heading("Billing address", 265), billing]), col(265, [heading("Delivery address", 265), shipping])],
            padding="0px 35px 30px"),
    ]
    return rows


def build(tid: str, live: dict) -> dict:
    kind = live["type"]
    c = COPY[kind]
    s = live["structure"]
    rows = vals(s["rows"])
    first = vals(rows[0]["cols"])[0]
    logo = row([col(530, copy.deepcopy(vals(first["elements"])))], bg="#ffffff", padding="20px 35px 10px")
    footer = copy.deepcopy(rows[-1])
    footer["cols"] = {"0": vals(footer["cols"])[0]}
    footer_els = [e for e in vals(footer["cols"]["0"]["elements"])
                  if e["type"] == "html/social" or "Get in Touch" in e.get("content", {}).get("text", "")]
    footer["cols"]["0"]["elements"] = {str(i): e for i, e in enumerate(footer_els)}
    footer["props"]["style_outer"]["padding"] = "28px 35px"
    out_rows = [logo, row([col(530, hero(c))], bg="#f8fafc", padding="30px 35px 34px")]
    if kind in ORDER_TYPES:
        out_rows += order_rows(s, kind in ADMIN_TYPES)
    out_rows += [help_row("admin" if kind in ADMIN_TYPES else "order" if kind in ORDER_TYPES else "account"), footer]
    structure = {"style_container": {"background-color": "#eef2f6", "background-image": "none"},
                 "rows": {str(i): r for i, r in enumerate(out_rows)}}
    for k, v in s.items():
        if k not in structure:
            structure[k] = v
    # The structure travels as JSON text so PHP stores it byte for byte: a decode and re-encode in PHP would turn
    # the "0".."n" objects the editor writes into lists.
    return {"subject": c["subject"], "status": "publish", "type": kind,
            "structure_json": json.dumps(structure, ensure_ascii=False, separators=(",", ":"))}


def main() -> int:
    live = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["templates"]
    out = {}
    for tid, t in live.items():
        t = dict(t)
        t["structure"] = json.loads(t["structure"]) if isinstance(t["structure"], str) else t["structure"]
        if not isinstance(t["structure"], dict):
            continue
        if t["type"] in COPY:
            out[tid] = build(tid, t)
    Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"built": len(out), "skipped": sorted(set(live) - set(out)), "out": sys.argv[2]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
