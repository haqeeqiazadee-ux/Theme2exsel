"""All 11 WooCommerce emails on the localhost clone, read from its mail sink. Planted cost values must never appear."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from clone_harness import HOME, HOME_MU, clone_clear_orders, clone_install_mu, clone_php

REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins"
PLANTED = ("73519.37", "73519,37", "61842.19", "61842,19")
CASE = r"""
$buyer = get_user_by( 'login', 't2xbuyer' );
$product = null;
foreach ( wc_get_products( array( 'status' => 'publish', 'type' => 'simple', 'limit' => 40, 'orderby' => 'ID' ) ) as $p ) { if ( (float) $p->get_price() > 0 ) { $product = $p; break; } }
// Planted figures: if any template read cost-like meta, these would show up in the sink.
$product->update_meta_data( '_real_supplier_price', '73519.37' ); $product->update_meta_data( 'ff_moq', '7' ); $product->update_meta_data( '_net_gp', '61842.19' ); $product->save();
$order = wc_create_order( array( 'customer_id' => $buyer->ID, 'status' => 'pending' ) );
$order->add_product( $product, 8 );
$order->set_address( array( 'first_name' => 'T2X', 'last_name' => 'Buyer', 'email' => 't2xbuyer@example.test', 'country' => 'GB', 'postcode' => 'IP33 3YB', 'city' => 'Bury St Edmunds', 'address_1' => 'Dettingen Way' ), 'billing' );
$order->set_address( array( 'first_name' => 'T2X', 'last_name' => 'Buyer', 'country' => 'GB', 'postcode' => 'IP33 3YB', 'city' => 'Bury St Edmunds', 'address_1' => 'Dettingen Way' ), 'shipping' );
$order->update_meta_data( '_real_supplier_price', '73519.37' ); $order->calculate_totals(); $order->set_payment_method( 'cod' ); $order->save();
$oid = $order->get_id();
foreach ( $order->get_items() as $it ) { $it->add_meta_data( '_net_gp', '61842.19' ); $it->save(); }
WC()->mailer();
$emails = WC()->mailer()->get_emails();
$sent = array();
foreach ( array( 'WC_Email_New_Order', 'WC_Email_Cancelled_Order', 'WC_Email_Failed_Order', 'WC_Email_Customer_On_Hold_Order', 'WC_Email_Customer_Processing_Order', 'WC_Email_Customer_Completed_Order', 'WC_Email_Customer_Invoice' ) as $cls ) {
	$e = $emails[ $cls ]; $e->enabled = 'yes'; $e->trigger( $oid, wc_get_order( $oid ) ); $sent[] = $cls;
}
$refund = wc_create_refund( array( 'order_id' => $oid, 'amount' => 1, 'reason' => 'test' ) );
$r = $emails['WC_Email_Customer_Refunded_Order']; $r->enabled = 'yes'; $r->trigger( $oid, false, is_wp_error( $refund ) ? 0 : $refund->get_id() ); $sent[] = 'WC_Email_Customer_Refunded_Order';
$n = $emails['WC_Email_Customer_Note']; $n->enabled = 'yes'; $n->trigger( array( 'order_id' => $oid, 'customer_note' => 'A note for you' ) ); $sent[] = 'WC_Email_Customer_Note';
$pw = $emails['WC_Email_Customer_Reset_Password']; $pw->enabled = 'yes'; $pw->trigger( $buyer->user_login, 'reset-key-test' ); $sent[] = 'WC_Email_Customer_Reset_Password';
$na = $emails['WC_Email_Customer_New_Account']; $na->enabled = 'yes'; $na->trigger( $buyer->ID, '', false ); $sent[] = 'WC_Email_Customer_New_Account';
$product->delete_meta_data( '_real_supplier_price' ); $product->delete_meta_data( '_net_gp' ); $product->delete_meta_data( 'ff_moq' ); $product->save();
wc_get_order( $oid )->delete( true );
echo wp_json_encode( array( 'sent' => $sent, 'from' => get_option( 'woocommerce_email_from_address' ), 'order' => $oid ) ), "\n";
"""


@pytest.fixture(scope="module")
def sink():
    shutil.rmtree(HOME / "mail-sink", ignore_errors=True)
    (HOME / "mail-sink").mkdir(parents=True)
    shutil.rmtree(HOME_MU / "envision-emails", ignore_errors=True)
    clone_install_mu(MU / "envision-emails.php")
    out = clone_php(CASE, timeout=300)
    mails = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HOME / "mail-sink").glob("*.json"))]
    clone_clear_orders()
    return out, mails


def test_all_eleven_emails_fire(sink):
    out, mails = sink
    assert len(out["sent"]) == 11
    assert len(mails) >= 11, [m["subject"] for m in mails]


def test_from_address_is_envision(sink):
    assert sink[0]["from"] == "sales@envision-connect.com"


def test_no_planted_cost_figure_in_any_email(sink):
    for mail in sink[1]:
        text = json.dumps(mail, ensure_ascii=False)
        for value in PLANTED:
            assert value not in text, mail["subject"]


def test_order_emails_show_the_real_figures_and_the_notes(sink):
    processing = [m for m in sink[1] if "t2xbuyer@example.test" in json.dumps(m["to"]) and "order" in str(m["subject"]).lower()]
    assert processing
    body = processing[0]["message"]
    assert "Minimum order: 7 units." in body
    assert "priced by quote" in body
    assert "£" in body or "&pound;" in body or "&#163;" in body


def test_wordmark_is_the_serving_host_and_no_other_store_leaks(sink):
    for mail in sink[1]:
        text = json.dumps(mail, ensure_ascii=False).lower()
        assert "fairfields" not in text and "exsel.shop" not in text and "shop.exsel.ai" not in text, mail["subject"]
