"""R44 Merchant feed endpoint: the feed price is the page's JSON-LD price by construction (php harness), and a feed that takes a price from any other path fails."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MU = ROOT / "roadmap" / "phase2" / "amazon_own" / "envision-connect" / "mu-plugins"
FEED = MU / "envision-merchant-feed.php"
SEO = MU / "envision-seo.php"
HARNESS = ROOT / "tests" / "seo" / "envision_merchant_feed_harness.php"
PHP = shutil.which("php")
needs_php = pytest.mark.skipif(PHP is None, reason="php CLI not installed")


def php_cmd():
    """php, plus mbstring from the sibling ext dir when this PHP does not load it (a Windows install)."""
    cmd = [PHP]
    mods = subprocess.run([PHP, "-m"], capture_output=True, text=True, timeout=60).stdout.lower()
    ext = Path(PHP).parent / "ext"
    if "mbstring" not in mods and ext.is_dir():
        cmd += ["-d", f"extension_dir={ext}", "-d", "extension=mbstring"]
    return cmd


def run_harness(feed: Path):
    return subprocess.run(php_cmd() + [str(HARNESS), str(feed), str(SEO)], capture_output=True, text=True, timeout=180)


@needs_php
def test_harness_passes_with_negative_controls():
    cp = run_harness(FEED)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert cp.stdout.strip().splitlines()[-1].startswith("OK "), cp.stdout
    assert cp.stdout.count("NEGATIVE CONTROL") >= 3


@needs_php
@pytest.mark.parametrize("f", [FEED, SEO])
def test_php_lints(f):
    cp = subprocess.run([PHP, "-l", str(f)], capture_output=True, text=True, timeout=60)
    assert cp.returncode == 0, cp.stdout + cp.stderr


# A feed that reaches a price by any other path must FAIL the harness: each mutation is applied once and the harness must go red.
MUTATIONS = {
    "epoch re-check after the build removed": ("if ( envision_feed_epoch() !== $epoch ) {", "if ( false ) {"),
    "raw theme node (no page price chain)": (
        "$node = envision_seo_product_node_for( $node, $product );",
        "// mutated: page chain skipped",
    ),
    "price from WooCommerce get_price()": (
        "$price = isset( $offer['price'] ) ? (string) $offer['price'] : '';",
        "$price = number_format( (float) $product->get_price(), 2, '.', '' );",
    ),
    "price recomputed (1% off)": (
        "$price = isset( $offer['price'] ) ? (string) $offer['price'] : '';",
        "$price = number_format( (float) ( $offer['price'] ?? 0 ) * 0.99, 2, '.', '' );",
    ),
    "lot check dropped (unit price listed for a lot)": (
        "if ( $moq > 1 && (int) ( $spec['referenceQuantity']['value'] ?? 0 ) !== $moq ) {",
        "if ( false ) {",
    ),
    "canary completeness dropped": (
        "$complete = 'canary' !== $set || count( $rows ) === count( ENVISION_FEED_CANARY );",
        "$complete = true;",
    ),
    "destination guard dropped": (
        "if ( ! envision_feed_pricing_is_default() ) {",
        "if ( false ) {",
    ),
    "SKU-less products listed": (
        "if ( '' === $sku ) {",
        "if ( false ) {",
    ),
    "build lock dropped": (
        "if ( ! envision_feed_lock() ) {",
        "if ( false ) {",
    ),
    "unconditional lock release": (
        "$wpdb->query( $wpdb->prepare( \"DELETE FROM {$wpdb->options} WHERE option_name = %s AND option_value = %s\", 'envision_feed_lock', envision_feed_lock_value() ) );",
        "delete_option( 'envision_feed_lock' );",
    ),
    "hourly marker ignored (re-priced lots listed)": (
        "if ( in_array( strtolower( trim( (string) get_post_meta( $id, ENVISION_FEED_HOURLY_META, true ) ) ), array( '1', 'yes', 'true' ), true ) ) {",
        "if ( false ) {",
    ),
    "holds ignored": (
        "if ( in_array( $id, ENVISION_FEED_HOLDS, true ) ) {",
        "if ( false ) {",
    ),
}


@needs_php
@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_negative_control_other_price_path_fails(name, tmp_path):
    old, new = MUTATIONS[name]
    src = FEED.read_text(encoding="utf-8")
    assert src.count(old) == 1, f"mutation anchor not found exactly once: {name}"
    mutated = tmp_path / "mutated-feed.php"
    mutated.write_text(src.replace(old, new), encoding="utf-8")
    cp = run_harness(mutated)
    assert cp.returncode != 0, f"mutation '{name}' was NOT caught by the harness"
    assert "FAIL" in cp.stdout


def test_feed_source_has_only_the_page_price_path():
    src = FEED.read_text(encoding="utf-8")
    code = "\n".join(re.sub(r"//.*$", "", line) for line in src.splitlines())
    for banned in ("get_price(", "wc_get_price", "theme2exsel_price_view", "round(", "number_format", "_regular_price'", "get_sale_price", "$_POST", "$_REQUEST", "$_COOKIE"):
        # '_price' / '_regular_price' appear only as hook meta keys in the epoch list and the fixed candidate query
        if banned == "_regular_price'":
            assert code.count("_regular_price'") == 1  # the epoch meta-key list only
            continue
        assert banned not in code, f"feed must not use {banned}"
    assert "theme2exsel_ld_product(" in code and "envision_seo_product_node_for(" in code and "envision_seo_quote_only_node(" in code
    assert code.count("$_GET") == 3  # isset, is_string and the one literal compared: nothing else is read
    # the only raw SQL is the lock's compare-and-swap, prepared, with fixed literals (no request input)
    assert code.count("$wpdb->prepare(") == 4 and code.count("$wpdb->query( $wpdb->prepare(") == 3 and code.count("$wpdb->get_var( $wpdb->prepare(") == 1 and "get_results" not in code and "$wpdb->query( \"" not in code


def test_response_is_not_indexable_not_cors_and_not_linked():
    src = FEED.read_text(encoding="utf-8")
    assert "X-Robots-Tag: noindex, nofollow" in src and "nosniff" in src
    assert "Access-Control" not in src
    assert "ENVISION_FEED_RATE_MAX" in src and "429" in src and "503" in src
    for p in list(MU.rglob("*.php")) + list((ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel").rglob("*.php")):
        if p == FEED:
            continue
        assert "merchant-uk.tsv" not in p.read_text(encoding="utf-8", errors="ignore"), f"{p.name} links to the feed"


def test_canary_is_the_five_agreed_skus():
    src = FEED.read_text(encoding="utf-8")
    m = re.search(r"const ENVISION_FEED_CANARY\s*=\s*array\(([^)]*)\)", src)
    skus = re.findall(r"'([^']+)'", m.group(1))
    assert skus == ["910-007119", "SDDDC3-128G-G46", "SIP-T58W Pro", "BX1600MI-GR", "006R04384"]
    holds = re.search(r"const ENVISION_FEED_HOLDS\s*=\s*array\(([^)]*)\)", src).group(1)
    assert "66909" in holds and "113546" in holds
    assert "shipping" not in src.lower().split("const envision_feed_columns")[1].split(");")[0]


def test_no_offer_bridge_is_registered_by_this_codebase():
    """The feed models the store price path only and answers 503 if an offer bridge is hooked at runtime; nothing here may hook one silently."""
    for p in list(MU.rglob("*.php")) + list((ROOT / "roadmap" / "phase2" / "amazon_own" / "theme2exsel").rglob("*.php")):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        assert not re.search(r"add_filter\(\s*'theme2exsel_destination_offer'", txt), f"{p.name} registers an offer bridge"


def test_lock_never_touches_the_options_api_or_its_object_cache():
    """The lock row is straight SQL (INSERT IGNORE / CAS / owner-matched DELETE): add_option/get_option/delete_option would put a stale copy in the object cache and 503 the feed."""
    code = FEED.read_text(encoding="utf-8")
    for fn in ("envision_feed_lock_value", "envision_feed_lock", "envision_feed_unlock"):
        body = code.split("function " + fn + "(")[1].split("\nfunction ")[0]
        for banned in ("add_option(", "get_option(", "delete_option(", "update_option(", "wp_cache_"):
            assert banned not in body, f"{fn} uses {banned}"
