"""Read-only sales history of the E5 seller-enablement packages (2026-10-27), as internal pricing evidence.

On itsprime.co.uk (the site that took the orders; digital-mindset.co holds a copy of the same history) it groups
WooCommerce order lines by product: orders, quantity, gross revenue, min/max unit price, paid vs unpaid status
counts, first and last order date. Aggregates only: no customer, address or order-level record leaves the server.

USAGE
    python research/merchandising/pricing/e5_sales_history.py
Output: research/merchandising/pricing/e5_sales_history_2026-10-27.json (+ one receipt line).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import paramiko

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local, need  # noqa: E402

OUT = Path(__file__).resolve().parent / "e5_sales_history_2026-10-27.json"
WP_EVAL = r"""<?php
global $wpdb;
$p = $wpdb->prefix;
$rows = $wpdb->get_results("
  SELECT l.product_id pid,
         COALESCE(MAX(po.post_title), MAX(oi.order_item_name)) name,
         COUNT(DISTINCT l.order_id) orders,
         SUM(l.product_qty) qty,
         ROUND(SUM(l.product_gross_revenue), 2) gross,
         ROUND(MIN(l.product_gross_revenue / NULLIF(l.product_qty, 0)), 2) min_unit,
         ROUND(MAX(l.product_gross_revenue / NULLIF(l.product_qty, 0)), 2) max_unit,
         SUM(o.status IN ('wc-processing','wc-completed')) paid_lines,
         SUM(o.status IN ('wc-on-hold','wc-pending')) unpaid_lines,
         SUM(o.status IN ('wc-cancelled','wc-failed','wc-refunded')) lost_lines,
         ROUND(SUM(CASE WHEN o.status IN ('wc-processing','wc-completed') THEN l.product_gross_revenue ELSE 0 END), 2) paid_gross,
         MIN(DATE(o.date_created_gmt)) first_order, MAX(DATE(o.date_created_gmt)) last_order
  FROM {$p}wc_order_product_lookup l
  JOIN {$p}wc_orders o ON o.id = l.order_id AND o.type = 'shop_order'
  LEFT JOIN {$p}posts po ON po.ID = l.product_id
  LEFT JOIN {$p}woocommerce_order_items oi ON oi.order_item_id = l.order_item_id
  GROUP BY l.product_id ORDER BY paid_gross DESC, orders DESC", ARRAY_A);
$tot = $wpdb->get_row("SELECT COUNT(*) n, ROUND(SUM(total_amount),2) total, MAX(currency) cur FROM {$p}wc_orders WHERE type='shop_order' AND status IN ('wc-processing','wc-completed')", ARRAY_A);
echo json_encode(array('products' => $rows, 'paid_orders' => $tot));
"""


def main() -> int:
    env = load_env_local()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(need(env, "WP_SSH_HOST"), port=int(env.get("WP_SSH_PORT", "22")), username=need(env, "WP_SSH_USER"),
              password=need(env, "WP_SSH_PASSWORD_ENVISION"), timeout=40, look_for_keys=False, allow_agent=False)
    cmd = f"cd ~/domains/itsprime.co.uk/public_html && wp eval-file - --skip-themes 2>/dev/null <<'PHPEOF'\n{WP_EVAL}\nPHPEOF"
    _i, o, _e = c.exec_command(cmd, timeout=600)
    lines = [ln for ln in o.read().decode("utf-8", errors="replace").splitlines() if ln.strip()]
    c.close()
    decoder = json.JSONDecoder()
    data = None
    for line in reversed(lines):
        try:
            data, _ = decoder.raw_decode(line.lstrip())
            break
        except json.JSONDecodeError:
            continue
    if data is None:
        raise SystemExit(f"no JSON from wp eval: {lines[-2:]!r}")
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[sales-history] {len(data['products'])} products, paid orders {data['paid_orders']} -> {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
