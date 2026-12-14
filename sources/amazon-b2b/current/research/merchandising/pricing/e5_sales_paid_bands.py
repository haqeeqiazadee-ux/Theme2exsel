"""Read-only PAID-ONLY price bands for the E5 packages on itsprime.co.uk (2026-10-27, Codex QA F03/F07/F11).

e5_sales_history.py reports all-status min/max prices, which cannot show what buyers actually paid. This companion
reports, per product, only order lines whose order status is paid (wc-processing, wc-completed):
- line counts, split into positive-value lines and zero-or-test lines (unit price <= 1.00);
- distinct paid orders;
- the sorted list of positive paid unit prices (prices only; no order, customer or date per price).
It also reports estate totals (distinct orders by status class, distinct paying customers as a COUNT only) and
order counts by payment method x status class. Aggregates only: no customer, address or order-level record leaves
the server.

USAGE
    python research/merchandising/pricing/e5_sales_paid_bands.py
Output: research/merchandising/pricing/e5_sales_paid_bands_2026-10-27.json (+ one receipt line).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import paramiko

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local, need  # noqa: E402

OUT = Path(__file__).resolve().parent / "e5_sales_paid_bands_2026-10-27.json"
WP_EVAL = r"""<?php
global $wpdb;
$p = $wpdb->prefix;
$wpdb->query("SET SESSION group_concat_max_len = 100000");
$paid = "o.status IN ('wc-processing','wc-completed')";
$unit = "l.product_gross_revenue / NULLIF(l.product_qty, 0)";
$rows = $wpdb->get_results("
  SELECT l.product_id pid,
         COALESCE(MAX(po.post_title), MAX(oi.order_item_name)) name,
         COUNT(*) paid_lines,
         SUM($unit > 1) paid_positive_lines,
         SUM(COALESCE($unit, 0) <= 1) paid_zero_or_test_lines,
         COUNT(DISTINCT l.order_id) paid_orders,
         ROUND(SUM(l.product_gross_revenue), 2) paid_gross,
         GROUP_CONCAT(CASE WHEN $unit > 1 THEN ROUND($unit, 2) END ORDER BY $unit SEPARATOR ',') paid_positive_units
  FROM {$p}wc_order_product_lookup l
  JOIN {$p}wc_orders o ON o.id = l.order_id AND o.type = 'shop_order'
  LEFT JOIN {$p}posts po ON po.ID = l.product_id
  LEFT JOIN {$p}woocommerce_order_items oi ON oi.order_item_id = l.order_item_id
  WHERE $paid
  GROUP BY l.product_id ORDER BY paid_gross DESC", ARRAY_A);
$cls = "CASE WHEN status IN ('wc-processing','wc-completed') THEN 'paid'
             WHEN status IN ('wc-on-hold','wc-pending') THEN 'unpaid'
             WHEN status IN ('wc-cancelled','wc-failed','wc-refunded') THEN 'lost' ELSE 'other' END";
$orders = $wpdb->get_results("SELECT $cls cls, COUNT(*) n, ROUND(SUM(total_amount),2) total
  FROM {$p}wc_orders WHERE type='shop_order' GROUP BY cls", ARRAY_A);
$customers = $wpdb->get_row("SELECT COUNT(DISTINCT NULLIF(billing_email,'')) all_status,
  COUNT(DISTINCT CASE WHEN status IN ('wc-processing','wc-completed') THEN NULLIF(billing_email,'') END) paying
  FROM {$p}wc_orders WHERE type='shop_order'", ARRAY_A);
$methods = $wpdb->get_results("SELECT COALESCE(NULLIF(payment_method,''),'(none)') method, $cls cls, COUNT(*) n
  FROM {$p}wc_orders WHERE type='shop_order' GROUP BY method, cls ORDER BY method, cls", ARRAY_A);
echo "\n" . json_encode(array('paid_status_rule' => "wc-processing or wc-completed; test/zero = unit price <= 1.00",
  'products' => $rows, 'orders_by_status_class' => $orders, 'distinct_customers' => $customers,
  'orders_by_payment_method' => $methods));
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
    print(f"[paid-bands] {len(data['products'])} paid products, orders {data['orders_by_status_class']} "
          f"-> {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
