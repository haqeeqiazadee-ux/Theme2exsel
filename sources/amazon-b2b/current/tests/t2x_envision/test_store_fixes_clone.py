"""The Envision store fixes on the localhost clone, each with a control showing the behaviour without the fix."""
from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from clone_harness import HOME, HOME_MU, clone_install_mu, clone_php, clone_required

requests = pytest.importorskip("requests")
REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-store-fixes.php"
ENQUIRIES = MU.with_name("envision-enquiries.php")
THEME = REPO / "roadmap/phase2/amazon_own/theme2exsel"
LIVE_THEME = HOME / "site/wp-content/themes/theme2exsel"
EDITED = ("inc/dmcc.php", "inc/template-tags.php", "search.php")
GATED_NAME = "Lenovo Digital Pen 2"
SKU = "T2X-GATED-SKU-1"


@pytest.fixture(scope="module")
def clone():
    info = clone_required()
    saved = {rel: (LIVE_THEME / rel).read_bytes() for rel in EDITED}
    enquiries = HOME_MU / ENQUIRIES.name
    enquiries_before = enquiries.read_bytes() if enquiries.exists() else None
    for rel in EDITED:
        shutil.copyfile(THEME / rel, LIVE_THEME / rel)
    clone_install_mu(MU)
    clone_install_mu(ENQUIRIES)
    yield f"http://127.0.0.1:{info['port']}"
    for rel, data in saved.items():
        (LIVE_THEME / rel).write_bytes(data)
    (HOME_MU / MU.name).unlink(missing_ok=True)
    if enquiries_before is None:
        enquiries.unlink(missing_ok=True)
    else:
        enquiries.write_bytes(enquiries_before)


def test_gated_title_is_listed_under_its_sku_and_never_by_name(clone):
    got = clone_php(f"""
$p = new WC_Product_Simple();
$p->set_name({GATED_NAME!r}); $p->set_sku({SKU!r}); $p->set_regular_price('10'); $p->set_status('publish');
$id = $p->save(); $p = wc_get_product($id);
$with = theme2exsel_row_card_html($p, 1);
remove_all_filters('theme2exsel_list_gated_titles');
$without = theme2exsel_row_card_html($p, 1);
$listable = theme2exsel_product_listable($p);
wp_delete_post($id, true);
echo wp_json_encode(array('ok'=>theme2exsel_product_title_ok($p),'with_len'=>strlen($with),'has_sku'=>strpos($with,{SKU!r})!==false,'has_name'=>stripos($with,{GATED_NAME!r})!==false,'without'=>$without,'listable_without'=>$listable)), "\\n";
""")
    assert got["ok"] is False, "the control name must fail the gate, or this test proves nothing"
    assert got["with_len"] > 0 and got["has_sku"] is True
    assert got["has_name"] is False
    assert got["without"] == "" and got["listable_without"] is False


def test_enquiry_form_shows_the_safe_name_for_a_gated_title(clone):
    got = clone_php(f"""
$p = new WC_Product_Simple();
$p->set_name({GATED_NAME!r}); $p->set_sku({SKU!r}); $p->set_regular_price('10'); $p->set_status('publish');
$id = $p->save();
$c = envision_public_product_context($id);
$good = new WC_Product_Simple();
$good->set_name('Plain Office Chair'); $good->set_sku('T2X-PLAIN-1'); $good->set_regular_price('10'); $good->set_status('publish');
$gid = $good->save();
$g = envision_public_product_context($gid);
wp_delete_post($id, true); wp_delete_post($gid, true);
echo wp_json_encode(array('name'=>$c['name'],'sku'=>$c['sku'],'plain'=>$g['name'])), "\\n";
""")
    assert got["name"] == SKU and got["sku"] == SKU
    assert got["plain"] == "Plain Office Chair", "a clean title must still show"


def test_no_alternate_tags_for_pages_that_do_not_exist(clone):
    html = requests.get(clone + "/", timeout=180).text
    assert "hreflang=" not in html
    assert "<title" in html
    without = clone_php("""
echo wp_json_encode(array('still_hooked'=>(bool) has_action('wp_head','theme2exsel_locale_hreflang_tags'),'function_exists'=>function_exists('theme2exsel_locale_hreflang_tags'))), "\\n";
""")
    assert without["function_exists"] is True and without["still_hooked"] is False


def test_only_the_product_archive_leaves_the_sitemap(clone):
    got = clone_php("""
echo wp_json_encode(array('product'=>apply_filters('wpseo_sitemap_post_type_archive_link','http://x/shop/','product'),'other'=>apply_filters('wpseo_sitemap_post_type_archive_link','http://x/news/','news'))), "\\n";
""")
    assert got["product"] is False
    assert got["other"] == "http://x/news/"


def test_blank_display_name_is_never_stored(clone):
    got = clone_php("""
$tag =strtolower(wp_generate_password(8, false));
$ids = array();
try {
    $named = $ids[] = wp_insert_user(array('user_login'=>"t2xnamed$tag",'user_pass'=>wp_generate_password(),'user_email'=>"named$tag@example.test",'first_name'=>'Ann','last_name'=>'Lee'));
    $bare = $ids[] = wp_insert_user(array('user_login'=>"t2xbare$tag",'user_pass'=>wp_generate_password(),'user_email'=>"bare$tag@example.test"));
    $kept = $ids[] = wp_insert_user(array('user_login'=>"t2xkept$tag",'user_pass'=>wp_generate_password(),'user_email'=>"kept$tag@example.test",'display_name'=>'Kept Name'));
    foreach (array($named,$bare) as $id) { wp_update_user(array('ID'=>$id,'display_name'=>' ')); clean_user_cache($id); }
    $out = array('named'=>get_userdata($named)->display_name,'bare'=>get_userdata($bare)->display_name,'kept'=>get_userdata($kept)->display_name,'login'=>"t2xbare$tag");
} finally {
    // Not wp_delete_user: it trashes pages whose author id matches, and the clone's new users can reuse a seeded page author's id.
    global $wpdb;
    foreach ($ids as $id) { if (is_int($id)) { $wpdb->delete($wpdb->usermeta, array('user_id'=>$id)); $wpdb->delete($wpdb->users, array('ID'=>$id)); clean_user_cache($id); } }
}
echo wp_json_encode($out), "\\n";
""")
    assert got["bare"] == got["login"]
    assert got["named"] == "Ann Lee" and got["kept"] == "Kept Name"


def test_stock_managed_products_take_no_backorders(clone):
    """Founder 2026-11-11 replaced the 2026-11-06 'backorders on every product' ruling: a product that tracks stock is capped at its stock."""
    got = clone_php("""
$p = new WC_Product_Simple();
$p->set_name('Plain Office Chair'); $p->set_regular_price('10'); $p->set_status('publish'); $p->set_manage_stock(true); $p->set_stock_quantity(0); $p->set_backorders('no');
$id = $p->save(); $p = wc_get_product($id);
$out = array('stored'=>$p->get_backorders('edit'),'view'=>$p->get_backorders(),'allowed'=>$p->backorders_allowed(),'enough'=>$p->has_enough_stock(5));
wp_delete_post($id, true);
echo wp_json_encode($out), "\\n";
""")
    assert got == {"stored": "no", "view": "no", "allowed": False, "enough": False}


def test_quantity_box_starts_at_the_minimum_order(clone):
    got = clone_php("""
$p = new WC_Product_Simple();
$p->set_name('Plain Office Chair'); $p->set_regular_price('10'); $p->set_status('publish'); $p->update_meta_data('ff_moq','7');
$id = $p->save(); $p = wc_get_product($id);
$with = apply_filters('woocommerce_quantity_input_args', array('min_value'=>1,'input_value'=>1), $p);
$raised = apply_filters('woocommerce_quantity_input_args', array('min_value'=>1,'input_value'=>20), $p);
$p->delete_meta_data('ff_moq'); $p->save();
$without = apply_filters('woocommerce_quantity_input_args', array('min_value'=>1,'input_value'=>1), wc_get_product($id));
wp_delete_post($id, true);
echo wp_json_encode(array($with['min_value'],$with['input_value'],$raised['input_value'],$without['min_value'],$without['input_value'])), "\\n";
""")
    assert got == [7, 7, 20, 1, 1]


def test_order_emails_carry_the_logo_company_details_and_bank_details(clone):
    got = clone_php(r"""
$html = '<html><body><img src="https://x/envision-2.png" width="150"><p align="center"><span style="a">Get in Touch</span></p><a href="#"><img alt="facebook" src="f.png"></a></body></html>';
$order = new WC_Order(); $order->set_payment_method('bacs'); $order->set_status('on-hold'); $order->save();
update_option('t2x_bacs_before', get_option('woocommerce_bacs_accounts'));
update_option('woocommerce_bacs_accounts', array(array('account_name'=>'T2X Name $1','iban'=>'NL00TEST0000000000')));
$mail = new stdClass(); $mail->object = $order;
$paid = apply_filters('woocommerce_mail_callback_params', array('a@example.test','s',$html,'',array()), $mail)[2];
$card = new WC_Order(); $card->set_payment_method('stripe'); $card->set_status('processing'); $card->save();
$mail2 = new stdClass(); $mail2->object = $card;
$other = apply_filters('woocommerce_mail_callback_params', array('a@example.test','s',$html,'',array()), $mail2)[2];
$noslot = apply_filters('woocommerce_mail_callback_params', array('a@example.test','s','<html><body>x</body></html>','',array()), $mail2)[2];
update_option('woocommerce_bacs_accounts', get_option('t2x_bacs_before')); delete_option('t2x_bacs_before');
$order->delete(true); $card->delete(true);
echo wp_json_encode(array('logo'=>strpos($paid,'envision-connect-logo-new-cropped.png')!==false,'old_logo'=>strpos($paid,'envision-2.png')!==false,'company'=>strpos($paid,'KvK 42063966')!==false,'vat'=>strpos($paid,'NL869541894B01')!==false,'iban'=>strpos($paid,'NL00TEST0000000000')!==false,'dollar_kept'=>strpos($paid,'T2X Name $1')!==false,'heading_gone'=>strpos($paid,'Get in Touch')===false,'social_gone'=>strpos($paid,'facebook')===false,'card_has_iban'=>strpos($other,'NL00TEST')!==false,'card_company'=>strpos($other,'KvK 42063966')!==false,'noslot_company'=>strpos($noslot,'KvK 42063966')<strpos($noslot,'</body>'))), "\n";
""")
    assert got == {"logo": True, "old_logo": False, "company": True, "vat": True, "iban": True, "dollar_kept": True, "heading_gone": True, "social_gone": True, "card_has_iban": False, "card_company": True, "noslot_company": True}


def test_account_grid_style_only_on_the_account_page(clone):
    style = "envision-account-grid"
    assert style in requests.get(clone + "/my-account/", timeout=180).text
    assert style not in requests.get(clone + "/", timeout=180).text
