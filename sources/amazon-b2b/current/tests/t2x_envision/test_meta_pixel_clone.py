"""The Meta pixel mu-plugin (envision-meta-pixel.php) on the localhost clone: the public item ID (UPI M13b).

Contract docs/upi-v5/UPI-CONSUMER-CONTRACT.md section 6: the public item ID is the listing's Woo SKU, else the Woo product
ID, and it must never change after first publication. The Meta catalogue feed (ads_engine meta_row) must send the same ID,
so these tests pin the pixel side exactly: the SKU verbatim (no case folding, no prefix), the product ID when the SKU is
empty, and no internal identifier (Universal ID, GTIN stamp) in what the page sends to Meta.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from clone_harness import HOME_MU, PHP, clone_clear_orders, clone_install_mu, clone_php, clone_required

REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-meta-pixel.php"
MIXED_SKU = "T2X-Meta-Mixed-Sku 7"
CANARY_UID = "T2XUIDCANARY000000000000000000M13B"
CANARY_GTIN = "09999999999993"


def test_plugin_is_valid_php():
    try:
        done = subprocess.run([PHP, "-l", str(MU)], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    except FileNotFoundError:
        pytest.skip("php is not installed on this machine")
    assert done.returncode == 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")


@pytest.fixture(scope="module")
def clone():
    clone_required()
    target = HOME_MU / MU.name
    before = target.read_bytes() if target.exists() else None
    clone_install_mu(MU)
    try:
        yield
    finally:
        if before is None:
            target.unlink(missing_ok=True)
        else:
            target.write_bytes(before)


# One PHP run per case: create throwaway products, read what the pixel would send, then force-delete them again.
CASE = r"""
$made = array();
try {
  $with = new WC_Product_Simple(); $with->set_name('T2X M13b with SKU'); $with->set_status('publish');
  $with->set_regular_price('10'); $with->set_sku(%(sku)s); $with->save(); $made[] = $with->get_id();
  update_post_meta($with->get_id(), 'exsel_universal_id', '%(uid)s');
  update_post_meta($with->get_id(), 'envision_gtin14', '%(gtin)s');
  $bare = new WC_Product_Simple(); $bare->set_name('T2X M13b no SKU'); $bare->set_status('publish');
  $bare->set_regular_price('10'); $bare->save(); $made[] = $bare->get_id();
  $view = array();
  foreach (array($with, $bare) as $p) {
    $GLOBALS['wp_query'] = new WP_Query(array('post_type' => 'product', 'p' => $p->get_id()));
    $GLOBALS['wp_the_query'] = $GLOBALS['wp_query'];
    $GLOBALS['wp_query']->get_queried_object();
    $view[] = envision_meta_pixel_page_events();
  }
  echo wp_json_encode(array(
    'with_pid' => $with->get_id(), 'bare_pid' => $bare->get_id(),
    'with_id' => envision_meta_pixel_content_id(wc_get_product($with->get_id())),
    'bare_id' => envision_meta_pixel_content_id(wc_get_product($bare->get_id())),
    'none_id' => envision_meta_pixel_content_id(null),
    'view' => $view,
  )), "\n";
} finally {
  foreach ($made as $id) { wp_delete_post($id, true); }
}
"""


@pytest.fixture(scope="module")
def got(clone) -> dict:
    # A busy PC can take over 90 s just to load WordPress, so allow more than the harness's 120 s default.
    return clone_php(CASE % {"sku": json.dumps(MIXED_SKU), "uid": CANARY_UID, "gtin": CANARY_GTIN}, timeout=600)


def test_item_id_is_the_woo_sku_verbatim(got):
    assert got["with_id"] == MIXED_SKU, "the SKU must go to Meta exactly as stored: no case folding, trimming or prefix"


def test_item_id_falls_back_to_the_woo_product_id_when_the_sku_is_empty(got):
    assert got["bare_id"] == str(got["bare_pid"]), "an empty SKU must fall back to the bare Woo product ID (never wc-<id>)"
    assert got["none_id"] == ""


def test_view_content_sends_the_same_id_and_no_internal_identifier(got):
    with_events, bare_events = got["view"]
    assert [e[0] for e in with_events] == ["ViewContent"], "the product page must queue exactly one ViewContent"
    assert with_events[0][1]["content_ids"] == [MIXED_SKU]
    assert bare_events[0][1]["content_ids"] == [str(got["bare_pid"])]
    sent = repr(got["view"])
    assert CANARY_UID not in sent and CANARY_GTIN not in sent, "internal identifiers must never reach Meta"


# Purchase on the thank-you page, after products in the order are gone (UPI M13b, contract section 6). WooCommerce's
# get_product_id() reports 0 for any missing product, but the line's stored _product_id survives both a WooCommerce
# force-delete and a raw database delete, so those lines fall back to that Woo product ID (never '' and never wc-<id>).
# A line with no stored ID at all is left out of content_ids rather than sent as '' or '0', which match no catalogue item.
PURCHASE = r"""
$made = array(); $oid = 0; $raw_id = 0;
try {
  $u = get_users(array('role' => 'administrator', 'number' => 1, 'fields' => 'ID')); wp_set_current_user((int) $u[0]);
  $mk = function ($name, $sku) use (&$made) {
    $p = new WC_Product_Simple(); $p->set_name($name); $p->set_status('publish'); $p->set_regular_price('10');
    if ('' !== $sku) { $p->set_sku($sku); }
    $p->save(); $made[] = $p->get_id(); return $p->get_id();
  };
  $live_id = $mk('T2X M13b order live', %(sku)s);
  $raw_id  = $mk('T2X M13b order raw-deleted', 'T2X-M13B-RAW');
  $wc_id   = $mk('T2X M13b order wc-deleted', 'T2X-M13B-WC');
  $o = wc_create_order(); $oid = $o->get_id();
  $orphan_id = $mk('T2X M13b order orphan line', 'T2X-M13B-ORPHAN');
  $o->add_product(wc_get_product($live_id), 2); $o->add_product(wc_get_product($raw_id), 1); $o->add_product(wc_get_product($wc_id), 4);
  $orphan_item = $o->add_product(wc_get_product($orphan_id), 3);
  $o->calculate_totals(false); $o->set_status('processing'); $o->save();
  wp_delete_post($orphan_id, true); wc_delete_order_item_meta($orphan_item, '_product_id');
  wp_delete_post($wc_id, true);
  global $wpdb;
  wp_delete_object_term_relationships($raw_id, get_object_taxonomies('product'));
  $wpdb->delete($wpdb->prefix . 'wc_product_meta_lookup', array('product_id' => $raw_id));
  $wpdb->delete($wpdb->postmeta, array('post_id' => $raw_id));
  $wpdb->delete($wpdb->posts, array('ID' => $raw_id));
  clean_post_cache($raw_id);
  $o = wc_get_order($oid);
  $lines = array(); foreach ($o->get_items() as $it) { $lines[] = array((int) wc_get_order_item_meta($it->get_id(), '_product_id', true), (bool) $it->get_product()); }
  $GLOBALS['wp']->query_vars['order-received'] = (string) $oid; set_query_var('order-received', (string) $oid);
  $_GET['key'] = $o->get_order_key();
  echo wp_json_encode(array('raw_id' => $raw_id, 'wc_id' => $wc_id, 'lines' => $lines, 'ev' => envision_meta_pixel_purchase_event())), "\n";
} finally {
  if ($oid) { $x = wc_get_order($oid); if ($x) { $x->delete(true); } }
  foreach ($made as $id) { wp_delete_post($id, true); }
}
"""
COUNT_ORDERS = r"""echo wp_json_encode(array('n' => count(wc_get_orders(array('limit' => -1, 'type' => 'shop_order'))))), "\n";"""


def test_purchase_lines_for_deleted_products_never_send_an_empty_id(clone):
    if clone_php(COUNT_ORDERS, timeout=600)["n"] != 0:
        pytest.fail("the clone must start with no orders: the teardown clears orders, so it would destroy other data")
    try:
        got = clone_php(PURCHASE % {"sku": json.dumps(MIXED_SKU)}, timeout=600)
    finally:
        clone_clear_orders()
    live, raw, wc, orphan = got["lines"]
    assert live[1] is True and raw == [got["raw_id"], False] and wc == [got["wc_id"], False] and orphan == [0, False], (
        "the premise: one live line, two deleted products that keep their stored ID, one line with no stored ID")
    name, params = got["ev"][0], got["ev"][1]
    assert name == "Purchase"
    assert params["content_ids"] == [MIXED_SKU, str(got["raw_id"]), str(got["wc_id"])], "gone products fall back to the Woo product ID"
    assert all(i not in ("", "0") and not i.startswith("wc-") for i in params["content_ids"])
    assert [c["id"] for c in params["contents"]] == params["content_ids"] and params["num_items"] == 7
