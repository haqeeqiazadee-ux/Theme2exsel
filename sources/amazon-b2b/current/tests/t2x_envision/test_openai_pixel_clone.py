"""The OpenAI Ads pixel mu-plugin (envision-openai-pixel.php) on the localhost clone, with controls.

The setup script must appear once per front-end page, parked behind marketing consent when Exsel Consent is
installed. order_created must fire only on the thank-you page, only for the buyer holding the order key and only
for paid / processing / completed / on-hold orders, with amounts in the currency's minor unit.
"""
from __future__ import annotations

import base64
import subprocess
import sys
from pathlib import Path

import pytest
from clone_harness import HOME_MU, PHP, clone_clear_orders, clone_install_mu, clone_php, clone_required

REPO = Path(__file__).resolve().parents[2]
MU = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-openai-pixel.php"
CONSENT_MU = REPO / "security/exsel-consent/mu/exsel-consent.php"
PIXEL_ID = "6Uv3q2cFLRe3YALM1i7shf"
SKU = "T2X-OAI-SKU-1"


def test_plugin_is_valid_php():
    try:
        done = subprocess.run([PHP, "-l", str(MU)], capture_output=True, stdin=subprocess.DEVNULL, timeout=60)
    except FileNotFoundError:
        pytest.skip("php is not installed on this machine")
    assert done.returncode == 0, done.stdout.decode("utf-8", "replace") + done.stderr.decode("utf-8", "replace")


def test_fail_closed_consent_offline_suite():
    """Ruling R2 (B15): no consent function, or one that throws, prints nothing; consent denied / granted / withdrawn only
    ever print parked scripts. The suite stubs WordPress, so it needs no clone."""
    suite = REPO / "qa/envision-connect/test_openai_pixel.php"
    try:
        done = subprocess.run([PHP, str(suite)], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    except FileNotFoundError:
        pytest.skip("php is not installed on this machine")
    out = done.stdout.decode("utf-8", "replace")
    assert done.returncode == 0 and out.startswith("OK "), out + done.stderr.decode("utf-8", "replace")


def test_browser_consent_proof_denied_granted_withdrawn():
    """Ruling R2 (B15), in a real browser with the real Exsel Consent plugin: nothing reaches OpenAI before opt-in, after refusal
    or after withdrawal; accepting loads the SDK once and queues init + page_viewed (+ order_created on an order page)."""
    pytest.importorskip("playwright.sync_api")
    proof = REPO / "qa/envision-connect/openai_pixel_browser_proof.py"
    for channel in ("chrome", "msedge"):
        try:
            done = subprocess.run(
                [sys.executable, str(proof), "--php", PHP, "--browser", channel],
                capture_output=True, stdin=subprocess.DEVNULL, timeout=300,
            )
        except FileNotFoundError:
            pytest.skip("php is not installed on this machine")
        out = done.stdout.decode("utf-8", "replace")
        if done.returncode == 0:
            assert '"failed": []' in out, out
            return
        if "Executable doesn't exist" in done.stderr.decode("utf-8", "replace") or "not found" in done.stderr.decode("utf-8", "replace"):
            continue  # this browser channel is not installed; try the next
        raise AssertionError(out + done.stderr.decode("utf-8", "replace")[-1500:])
    pytest.skip("no chrome or msedge browser is installed on this machine")


@pytest.fixture(scope="module")
def clone():
    clone_required()
    orders = clone_php("echo wp_json_encode(array('n' => count(wc_get_orders(array('limit' => -1, 'type' => 'shop_order'))))), \"\\n\";")
    if orders["n"] != 0:
        pytest.fail("the clone must start with no orders: the teardown clears orders, so it would destroy other data")
    saved = {}
    for src in (MU, CONSENT_MU):
        target = HOME_MU / src.name
        saved[target] = target.read_bytes() if target.exists() else None
    # Ruling R2: the pixel prints only when Exsel Consent works, so the clone runs the real consent mu-plugin beside it.
    clone_install_mu(MU)
    clone_install_mu(CONSENT_MU)
    try:
        yield
    finally:
        try:
            clone_clear_orders()
        finally:
            for target, before in saved.items():
                if before is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(before)


HEAD = r"""
ob_start(); do_action('wp_head'); $html = ob_get_clean();
echo wp_json_encode(array(
  'init' => substr_count($html, 'oaiq("init"'),
  'id' => substr_count($html, '"pixelId":"' . ENVISION_OPENAI_PIXEL_ID . '"'),
  'debug_off' => substr_count($html, '"debug":false'),
  'sdk' => substr_count($html, 'https://bzrcdn.openai.com/sdk/oaiq.min.js'),
  'parked' => substr_count($html, '<script type="text/plain" data-xs-consent="marketing">!function(w,d,s,u){if(w.oaiq)'),
  'plain' => substr_count($html, '<script>!function(w,d,s,u){if(w.oaiq)'),
  'consent' => function_exists('exsel_consent_allows'),
  'measure' => substr_count($html, 'order_created'),
  'page_viewed' => substr_count($html, 'oaiq("init",{"pixelId":"' . ENVISION_OPENAI_PIXEL_ID . '","debug":' . (ENVISION_OPENAI_PIXEL_DEBUG ? 'true' : 'false') . '});oaiq("measure","page_viewed",{"type":"contents"});'),
)), "\n";
"""


def test_setup_script_once_per_page_and_gated_like_the_meta_pixel(clone):
    got = clone_php(HEAD)
    assert got["init"] == 1 and got["id"] == 1 and got["sdk"] == 1
    assert got["debug_off"] == 1, "debug must be off on live pages (board S2, 2026-12-02)"
    assert got["page_viewed"] == 1, "page_viewed must be measured once, straight after init, inside the gated script"
    assert got["consent"], "the clone must run Exsel Consent, or this test proves nothing"
    assert got["parked"] == 1 and got["plain"] == 0, "the pixel must wait for marketing consent"
    assert got["measure"] == 0, "order_created must not fire outside the thank-you page"


def test_without_exsel_consent_the_pixel_prints_nothing(clone):
    """Ruling R2 (fail-closed): a missing consent function means no. The page loads the plugin again with Exsel Consent
    taken away, so this is the real WordPress boot, not a stub."""
    gone = HOME_MU / CONSENT_MU.name
    keep = gone.read_bytes()
    gone.unlink()
    try:
        got = clone_php(HEAD)
    finally:
        gone.write_bytes(keep)
    assert got["consent"] is False, "Exsel Consent must really be absent, or this test proves nothing"
    assert got["init"] == 0 and got["id"] == 0 and got["sdk"] == 0 and got["page_viewed"] == 0
    assert got["parked"] == 0 and got["plain"] == 0 and got["measure"] == 0


def test_admin_requests_get_no_pixel(clone):
    body = "$admin = is_admin();\n" + HEAD.replace("echo wp_json_encode(array(", "echo wp_json_encode(array('admin' => $admin, ", 1)
    got = clone_php(body, defines={"WP_ADMIN": True})
    assert got["admin"] is True, "the request must really be an admin request, or this test proves nothing"
    assert got["init"] == 0 and got["measure"] == 0 and got["page_viewed"] == 0


ORDER = r"""
$p = new WC_Product_Simple(); $p->set_name('OAI pixel test item'); $p->set_sku('%(sku)s'); $p->set_regular_price('25.99'); $p->set_status('publish');
$pid = $p->save();
$o = wc_create_order(); $o->add_product(wc_get_product($pid), 3); $o->set_currency('%(cur)s'); $o->calculate_totals(false); $o->set_status('%(status)s'); $o->save();
foreach ($o->get_items() as $it) { $it->set_name(base64_decode('%(name)s')); $it->save(); }
$o = wc_get_order($o->get_id());
$GLOBALS['wp']->query_vars['order-received'] = (string) $o->get_id(); set_query_var('order-received', (string) $o->get_id());
$_GET['key'] = %(key)s;
$ev = envision_openai_pixel_order_event();
ob_start(); do_action('wp_head'); $html = ob_get_clean();
$total = (float) $o->get_total(); $oid = $o->get_id();
$o->delete(true); wp_delete_post($pid, true);
$at = strpos($html, 'oaiq("measure","order_created"');
$inner = false === $at ? '' : substr($html, $at, strpos($html, '</script>', $at) - $at);
echo wp_json_encode(array('ev' => $ev, 'total' => $total, 'oid' => $oid, 'pid' => $pid, 'measure' => substr_count($html, 'oaiq("measure","order_created"'),
  'inner' => $inner, 'opens' => substr_count($html, '<script'), 'closes' => substr_count($html, '</script>'))), "\n";
"""
HOSTILE = '</script><script>alert(1)</script><!--<script> & "q" \'a\''


def order_case(
    *, status: str = "processing", key: str = "$o->get_order_key()", cur: str = "EUR",
    name: str = "OAI pixel test item", sku: str = SKU,
) -> dict:
    encoded = base64.b64encode(name.encode("utf-8")).decode("ascii")
    return clone_php(ORDER % {"sku": sku, "status": status, "key": key, "cur": cur, "name": encoded})


def test_item_id_falls_back_to_the_woo_product_id_when_the_sku_is_empty(clone):
    """UPI contract section 6 (M13): the public item ID is the Woo SKU, else the Woo product ID, never 'wc-<id>'.
    The SKU half is pinned by the order_created test below; this pins the fallback, matching the Meta pixel."""
    got = order_case(sku="")
    assert got["measure"] == 1, "the event must fire, or this test proves nothing"
    [line] = got["ev"]["data"]["contents"]
    assert line["id"] == str(got["pid"]), (line["id"], got["pid"])
    assert not line["id"].startswith("wc-")


def test_product_name_cannot_break_out_of_the_order_script(clone):
    got = order_case(name=HOSTILE)
    assert got["measure"] == 1, "the event must fire, or this test proves nothing"
    assert got["ev"]["data"]["contents"][0]["name"] == HOSTILE, "the name must still reach OpenAI unchanged"
    assert "<" not in got["inner"] and ">" not in got["inner"], got["inner"][:300]
    assert got["opens"] == got["closes"]


def test_order_created_fires_for_the_key_holder_with_minor_unit_amounts(clone):
    got = order_case()
    ev = got["ev"]
    assert ev is not None and got["measure"] == 1
    assert ev["event_id"] == f"order-{got['oid']}"
    assert ev["data"]["type"] == "contents" and ev["data"]["currency"] == "EUR"
    assert ev["data"]["amount"] == round(got["total"] * 100)
    [line] = ev["data"]["contents"]
    assert line["id"] == SKU and line["quantity"] == 3 and line["content_type"] == "product"
    assert line["amount"] == 2599


@pytest.mark.parametrize("status", ["completed", "on-hold"])
def test_other_counted_statuses_fire(clone, status):
    assert order_case(status=status)["ev"] is not None


def test_wrong_order_key_gets_no_event(clone):
    got = order_case(key="'wc_order_not_the_key'")
    assert got["ev"] is None and got["measure"] == 0


@pytest.mark.parametrize("status", ["pending", "failed", "cancelled"])
def test_unpaid_orders_get_no_event(clone, status):
    got = order_case(status=status)
    assert got["ev"] is None and got["measure"] == 0


def test_minor_unit_helper(clone):
    got = clone_php(r"""
echo wp_json_encode(array(envision_openai_pixel_minor('25.99','EUR'), envision_openai_pixel_minor(1250,'jpy'), envision_openai_pixel_minor(0.1+0.2,'GBP'))), "\n";
""")
    assert got == [2599, 1250, 30]
