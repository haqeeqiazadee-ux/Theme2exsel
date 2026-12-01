"""Regression probes for the buying-model guards (Codex Q2/Q3, R1/R2, S1/S2, T1/T2), run against real WooCommerce.

Needs the site e2e_fresh_site.py built (default S:/q/t2x-envato-work/e2e). For each theme (theme2exsel child, and a
plain non-theme2exsel probe theme that uses WooCommerce's own templates) and each hidden-price state (price on
enquiry; prices after sign-in, signed out) it checks that no price leaks and no basket write gets through, then
checks the public-mode control shows prices. A copy of the site served from a subdirectory with plain permalinks
checks the order-pay route (T2). Writes <work>/probe_report.json; one receipt line; exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import html as html_lib
import http.cookiejar
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHP = "C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe/php.exe"
WPCLI = "S:/q/t2x-envato-work/wp/wp-cli.phar"
PRICE = "731.47"        # canary price of T2X-DEMO-001 (set by apply_canaries)
VAR_PRICE = "742.93"    # canary price of the probe variation
PROBE_THEME = {
    "style.css": "/*\nTheme Name: t2x probe plain\nVersion: 1.0\nText Domain: t2x-probe-plain\n*/\n",
    "functions.php": "<?php\nadd_action( 'after_setup_theme', function () { add_theme_support( 'woocommerce' ); add_theme_support( 'title-tag' ); } );\n"
                     "// Load wp-hooks late (footer) so a product-grid block's inline analytics payload, added while the page body\n"
                     "// renders, is actually printed: the probe can then see it with prices public and its absence when hidden.\n"
                     "add_action( 'wp_footer', function () { wp_enqueue_script( 'wp-hooks' ); }, 1 );\n",
    "index.php": "<?php\n?><!doctype html><html><head><?php wp_head(); ?></head><body <?php body_class(); ?>>\n"
                 "<?php if ( function_exists( 'is_shop' ) && ( is_shop() || is_product_taxonomy() ) ) { the_widget( 'WC_Widget_Price_Filter' ); woocommerce_catalog_ordering(); } ?>\n"
                 "<?php if ( function_exists( 'is_woocommerce' ) && is_woocommerce() ) { woocommerce_content(); } else { while ( have_posts() ) { the_post(); the_content(); } } ?>\n"
                 "<?php wp_footer(); ?></body></html>\n",
}


class Site:
    def __init__(self, root: Path, url: str, port: int, home_path: str = ""):
        self.root, self.url, self.port, self.home_path = root, url, port, home_path
        self.ini = root / "php.ini"
        self.env = dict(os.environ, WP_CLI_PHP=PHP, WP_CLI_PHP_ARGS=f"-c {self.ini.as_posix()}")
        self.server = None

    def wp(self, *args: str) -> str:
        r = subprocess.run([PHP, "-c", str(self.ini), WPCLI, f"--path={(self.root / 'site').as_posix()}", *args],
                           capture_output=True, env=self.env, timeout=600)
        return (r.stdout + r.stderr).decode("utf-8", "replace").strip()

    def php_eval(self, code: str) -> str:
        out = self.wp("eval", code)
        return out.splitlines()[-1] if out else ""

    def start(self, docroot: Path, router: Path) -> None:
        # The port must be free before this server starts, and this server must be the one answering - never an
        # older process that happens to listen there (Codex r12 Z38).
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", self.port)) == 0:
                raise SystemExit(f"port {self.port} is already in use by another process: stop it first")
        self.server = subprocess.Popen([PHP, "-c", str(self.ini), "-S", f"127.0.0.1:{self.port}", "-t", str(docroot), str(router)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + 30
        while time.time() < end:
            if self.server.poll() is not None:
                raise SystemExit(f"PHP server on {self.port} exited at start (code {self.server.returncode})")
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", self.port)) == 0:
                    return
            time.sleep(0.5)
        raise SystemExit(f"server on {self.port} did not start")

    def stop(self) -> None:
        if self.server:
            self.server.terminate()
            self.server.wait(timeout=20)


CONSENT_ALL = f"t2xc_consent=v1.1.{int(time.time())}"   # marketing consent granted (pixels may fire)
# Does WordPress skip each raw-price block's render callback? ("skip" = short-circuited to empty, "run" = renders.)
BLOCK_GATE = ('$o = array(); foreach ( array( "woocommerce/price-filter", "woocommerce/product-filter-price", '
              '"woocommerce/product-filter-price-slider", "woocommerce/product-sale-badge" ) as $n ) { '
              '$r = apply_filters( "pre_render_block", null, array( "blockName" => $n, "attrs" => array(), "innerBlocks" => array() ), null ); '
              '$o[] = null === $r ? "run" : "skip"; } echo implode( ",", $o );')
PIXEL_VALUE = re.compile(r'"value"\s*:\s*731\.47(?![0-9])|"amount"\s*:\s*73147(?![0-9])|"price"\s*:\s*"?731\.47(?![0-9])')


def fetch_full(url: str, data=None, jar=None, cookie: str = "", headers: dict | None = None, as_json: bool = False):
    """Request; returns (status, body, response headers). data: form dict, or any JSON value when as_json."""
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar if jar is not None else http.cookiejar.CookieJar()))
    hdrs = {"User-Agent": "t2x-probe"}
    if cookie:
        hdrs["Cookie"] = cookie
    hdrs.update(headers or {})
    if data is None:
        body = None
    elif as_json:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    else:
        body = urllib.parse.urlencode(data).encode()
    try:
        with op.open(urllib.request.Request(url, data=body, headers=hdrs), timeout=45) as r:
            return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), dict(e.headers)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 599, f"probe transport error: {type(e).__name__}", {}   # counted as a server error by the crawl


def fetch(url: str, data: dict | None = None, jar=None, cookie: str = "") -> tuple[int, str]:
    status, body, _ = fetch_full(url, data, jar, cookie)
    return status, body


def product_links(html: str) -> list[str]:
    seen, out = set(), []
    for href in re.findall(r'href="([^"]*/product/[^"#?]+/?)"', html):
        if href not in seen:
            seen.add(href)
            out.append(href)
    return out


def ld_offers(html: str) -> bool:
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        if '"offers"' in block or '"price"' in block or '"lowPrice"' in block:
            return True
    return False


def setup(site: Site) -> dict:
    theme_dir = site.root / "site" / "wp-content" / "themes" / "t2x-probe-plain"
    theme_dir.mkdir(parents=True, exist_ok=True)
    for name, body in PROBE_THEME.items():
        (theme_dir / name).write_text(body, encoding="utf-8", newline="\n")
    ids = json.loads(site.php_eval(r'''
$vp = get_page_by_path( "t2x-probe-tee", OBJECT, "product" );
if ( ! $vp ) {
	$p = new WC_Product_Variable(); $p->set_name( "Probe Tee" ); $p->set_slug( "t2x-probe-tee" ); $p->set_status( "publish" );
	$a = new WC_Product_Attribute(); $a->set_name( "Size" ); $a->set_options( array( "S", "M" ) ); $a->set_visible( true ); $a->set_variation( true );
	$p->set_attributes( array( $a ) ); $pid = $p->save();
	$v = new WC_Product_Variation(); $v->set_parent_id( $pid ); $v->set_attributes( array( "size" => "S" ) ); $v->set_regular_price( "19.99" ); $v->set_status( "publish" ); $v->save();
	$vp = get_post( $pid );
}
$s = wc_get_product_id_by_sku( "T2X-DEMO-001" );
$sale = wc_get_product( wc_get_product_id_by_sku( "T2X-DEMO-002" ) );
if ( $sale && "" === (string) $sale->get_sale_price() ) { $sale->set_sale_price( "7.00" ); $sale->save(); }
$bp = get_page_by_path( "t2x-probe-blocks" );
{
	$sid = $sale ? $sale->get_id() : 0;
	$content = "<!-- wp:woocommerce/product-new {\"rows\":1,\"columns\":4} /-->"
		. "<!-- wp:woocommerce/product-collection {\"queryId\":7,\"query\":{\"perPage\":30,\"pages\":0,\"offset\":0,\"postType\":\"product\",\"order\":\"asc\",\"orderBy\":\"title\",\"search\":\"\",\"exclude\":[],\"inherit\":false,\"taxQuery\":[],\"isProductCollectionBlock\":true,\"woocommerceOnSale\":false,\"woocommerceStockStatus\":[\"instock\",\"outofstock\",\"onbackorder\"],\"woocommerceAttributes\":[],\"woocommerceHandPickedProducts\":[]},\"collection\":\"woocommerce/product-collection/product-catalog\"} --><div class=\"wp-block-woocommerce-product-collection\"><!-- wp:woocommerce/product-template --><!-- wp:post-title {\"isLink\":true} /--><!-- /wp:woocommerce/product-template --></div><!-- /wp:woocommerce/product-collection -->"
		. "<!-- wp:woocommerce/single-product {\"productId\":" . $sid . "} --><div class=\"wp-block-woocommerce-single-product\">"
		. "<!-- wp:woocommerce/product-sale-badge {\"badgeContent\":\"amount\"} /--><!-- wp:woocommerce/product-sale-badge {\"badgeContent\":\"percentage\"} /-->"
		. "</div><!-- /wp:woocommerce/single-product -->";
	$bpid = $bp ? wp_update_post( array( "ID" => $bp->ID, "post_content" => wp_slash( $content ) ) )
		: wp_insert_post( array( "post_type" => "page", "post_status" => "publish", "post_title" => "Probe blocks", "post_name" => "t2x-probe-blocks", "post_content" => wp_slash( $content ) ) );
	$bp = get_post( $bpid );
}
$o = wc_create_order(); $o->add_product( wc_get_product( $s ), 1 ); $o->calculate_totals(); $o->set_status( "pending" ); $o->save();
echo wp_json_encode( array( "var" => $vp->ID, "pid" => $s, "oid" => $o->get_id(), "key" => $o->get_order_key(),
	"plink" => wp_make_link_relative( get_permalink( $s ) ), "vlink" => wp_make_link_relative( get_permalink( $vp->ID ) ),
	"blink" => wp_make_link_relative( get_permalink( $bp->ID ) ),
	"salelink" => $sale ? wp_make_link_relative( get_permalink( $sale->get_id() ) ) : "/", "bid" => $bp->ID,
	"checkout" => wc_get_page_id( "checkout" ) ) );
'''))
    return ids


def set_state(site: Site, theme: str, model: str) -> None:
    site.wp("theme", "activate", theme)
    site.php_eval(f'$o = get_option( "t2xc_pricing", array() ); $o["model"] = "{model}"; update_option( "t2xc_pricing", $o ); echo 1;')


def basket_has(site_url: str, jar) -> bool:
    _, html = fetch(site_url + "/?wc-ajax=get_refreshed_fragments", {}, jar)
    return "Stoneware Mug" in html or "T2X-DEMO-001" in html


def probe_hidden(base: str, ids: dict, checks: list, label: str) -> None:
    def add(name, ok, detail=""):
        checks.append({"case": f"{label}:{name}", "ok": bool(ok), "detail": detail})

    # Reads: every "no price" assertion also asserts a 200 and the expected response shape.
    st, body = fetch(api_url(base, f"/wc/store/v1/products?per_page=50", ids))
    add("storeapi_products_no_prices", st == 200 and '"id":' in body and '"prices"' not in body
        and PRICE.replace(".", "") not in body and VAR_PRICE.replace(".", "") not in body, st)
    st, body = fetch(api_url(base, f"/wc/store/v1/products/collection-data?calculate_price_range=true", ids))
    add("storeapi_collection_no_range", st == 200 and ('"price_range"' not in body or '"price_range":null' in body), st)
    st_a, a = fetch(api_url(base, f"/wc/store/v1/products?per_page=50&min_price=200000", ids))
    st_b, b = fetch(api_url(base, f"/wc/store/v1/products?per_page=50", ids))
    add("storeapi_min_price_ignored", st_a == st_b == 200 and a.count('"id":') == b.count('"id":') > 0)
    st, body = fetch(api_url(base, f"/wc/store/v1/products/{ids['var']}", ids))
    add("storeapi_single_no_prices", st == 200 and f'"id":{ids["var"]}' in body and '"prices"' not in body, st)
    st, body = fetch(api_url(base, f"/wc/store/v1/products?type=variation&per_page=50", ids))
    add("storeapi_variations_no_prices", st == 200 and '"prices"' not in body and VAR_PRICE.replace(".", "") not in body, st)
    st, body = fetch(api_url(base, f"/wc/v3/products", ids))
    add("rest_v3_products_needs_auth", st in (401, 403), st)
    for ajax in (f"{base}/?wc-ajax=get_variation", f"{base}/wp-admin/admin-ajax.php"):
        data = {"product_id": ids["var"], "attribute_size": "S"}
        if "admin-ajax" in ajax:
            data["action"] = "woocommerce_get_variation"
        st, body = fetch(ajax, data)
        add(f"variation_no_price[{ 'admin' if 'admin' in ajax else 'wc' }]", st == 200 and '"variation_id"' in body
            and "display_price" not in body and VAR_PRICE not in body, body[:120])
    st, html = fetch(base + ids["plink"])
    add("product_page_no_price", st == 200 and "<body" in html and PRICE not in html, st)
    add("product_page_no_ld_offers", st == 200 and not ld_offers(html))
    st, html = fetch(base + ids["vlink"])
    add("variable_product_form_json_no_price", st == 200 and "<body" in html and "display_price" not in html and VAR_PRICE not in html, st)
    shop = f"{base}/shop/"
    st, html = fetch(shop)
    links = product_links(html)
    add("shop_no_price", st == 200 and len(links) > 0 and PRICE not in html, (st, len(links)))
    add("price_filter_widget_hidden", "price_slider" not in html and 'data-min="' not in html and "wc-block-price-filter" not in html)
    # Price-range oracles (Codex r12 Z2, Z3, Z32): a Product Collection page with ?max_price, and the WordPress
    # wp/v2/product REST route with a Product Collection priceRange, must list the same products as without.
    stc, coll = fetch(base + ids["blink"])
    _, coll_max = fetch(base + ids["blink"] + ("&" if "?" in ids["blink"] else "?") + "max_price=1")
    add("product_collection_max_price_ignored", stc == 200 and len(product_links(coll)) > 0 and product_links(coll_max) == product_links(coll),
        (len(product_links(coll)), len(product_links(coll_max))))
    rest_all = rest_ids(base, ids, "")
    rest_rng = rest_ids(base, ids, "&isProductCollectionBlock=1&priceRange%5Bmax%5D=1&priceRange%5Bmin%5D=0")
    add("wp_rest_price_range_ignored", len(rest_all) > 0 and rest_rng == rest_all, (len(rest_all), len(rest_rng)))
    rest_on_sale = rest_ids(base, ids, "&isProductCollectionBlock=1&woocommerceOnSale=true")
    add("wp_rest_on_sale_not_observable", rest_on_sale in ([], rest_all), len(rest_on_sale))
    st2, html2 = fetch(shop + "?max_price=1")
    add("classic_max_price_ignored", st2 == 200 and product_links(html2) == links, (st2, len(product_links(html2)), len(links)))
    st3, html3 = fetch(shop + "?min_price=100000")
    add("classic_min_price_ignored", st3 == 200 and product_links(html3) == links)
    _, html4 = fetch(shop + "?orderby=price")
    _, html5 = fetch(shop + "?orderby=price-desc")
    _, html6 = fetch(shop + "?orderby=price-asc")
    add("classic_price_order_ignored", product_links(html4) == links and product_links(html5) == links and product_links(html6) == links)
    add("sort_menu_has_no_price_option", 'value="price"' not in html and 'value="price-desc"' not in html)
    st, html = fetch(base + ids["blink"])
    add("blocks_page_renders", st == 200 and "<body" in html, st)
    add("product_grid_payload_has_no_prices", "woocommerce_blocks-product-list-render" not in html
        or ("%22prices%22" not in html and '"prices"' not in html))
    add("product_grid_no_price", PRICE not in html and "8.50" not in html)
    # The percentage badge text is "5%"; WooCommerce's Product Collection CSS contains widths such as "25%", so
    # stylesheets are stripped and the percentage must stand alone.
    text = re.sub(r"(?is)<style\b.*?</style>|\sstyle=(\"[^\"]*\"|'[^']*')", " ", html)
    add("sale_badge_hidden", "wc-block-components-product-sale-badge" not in html and "35.18" not in html
        and not re.search(r"(?<![\d.,])5\s*%", text))
    st, html = fetch(base + ids["plink"], cookie=CONSENT_ALL)
    add("pixel_consented_has_pixel", st == 200 and "fbq(" in html, "control: the Meta pixel is configured and consent granted")
    add("pixel_and_datalayer_no_value", st == 200 and not PIXEL_VALUE.search(html) and PRICE not in html)
    # Store API writes: refused with the plugin's error code, and the basket stays empty.
    jar = http.cookiejar.CookieJar()
    st, _, hdrs = fetch_full(api_url(base, f"/wc/store/v1/cart", ids), jar=jar)
    nonce = {k.lower(): v for k, v in hdrs.items()}.get("nonce", "")
    add("storeapi_cart_read_ok", st == 200 and bool(nonce), st)
    st, body, _ = fetch_full(api_url(base, f"/wc/store/v1/cart/add-item", ids), {"id": ids["pid"], "quantity": 1}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_add_item_refused", st in (401, 403) and "t2xc_buying_not_allowed" in body, st)
    st, body, _ = fetch_full(api_url(base, f"/wc/store/v1/batch", ids), {"requests": [{"path": "/wc/store/v1/cart/add-item", "method": "POST",
                                                           "body": {"id": ids["pid"], "quantity": 1}}]}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_batch_refused", "t2xc_buying_not_allowed" in body and '"items_count":1' not in body, st)
    st, body, _ = fetch_full(api_url(base, f"/wc/store/v1/checkout", ids), {"billing_address": {}, "payment_method": "bacs"}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_checkout_refused", st in (401, 403) and "t2xc_buying_not_allowed" in body, st)
    st, body, _ = fetch_full(api_url(base, f"/wc/store/v1/cart", ids), jar=jar)
    add("storeapi_cart_still_empty", st == 200 and '"items_count":0' in body, st)
    # Classic checkout paths: no order is created and the basket stays empty.
    jar = http.cookiejar.CookieJar()
    fetch(f"{base}/?wc-ajax=update_order_review", {"security": "x", "payment_method": "bacs"}, jar)
    fetch(f"{base}/?wc-ajax=checkout", {"billing_email": "probe@example.test", "payment_method": "bacs", "terms": "1"}, jar)
    add("wc_ajax_checkout_no_basket", not basket_has(base, jar))
    jar = http.cookiejar.CookieJar()
    fetch(f"{base}/?add-to-cart={ids['pid']}", None, jar)
    add("add_to_cart_refused", not basket_has(base, jar))
    jar = http.cookiejar.CookieJar()
    fetch(f"{base}/?add-to-cart={ids['pid']}&pay_for_order=1&key={ids['key']}&order-pay={ids['oid']}", None, jar)
    add("order_pay_param_on_other_url_refused", not basket_has(base, jar))
    jar = http.cookiejar.CookieJar()
    fetch(f"{base}/wp-admin/admin-ajax.php?pay_for_order=1&key={ids['key']}&order-pay={ids['oid']}",
          {"action": "woocommerce_add_to_cart", "product_id": ids["pid"], "quantity": 1}, jar)
    add("admin_ajax_order_pay_refused", not basket_has(base, jar))


def probe_public(base: str, ids: dict, checks: list, label: str, theme: str) -> None:
    def add(name, ok, detail=""):
        checks.append({"case": f"{label}:{name}", "ok": bool(ok), "detail": detail})

    st, body = fetch(api_url(base, f"/wc/store/v1/products?per_page=50", ids))
    add("control_storeapi_has_prices", st == 200 and '"prices"' in body)
    st, body = fetch(api_url(base, f"/wc/store/v1/products/collection-data?calculate_price_range=true", ids))
    add("control_storeapi_has_range", st == 200 and '"min_price"' in body)
    _, body = fetch(f"{base}/?wc-ajax=get_variation", {"product_id": ids["var"], "attribute_size": "S"})
    add("control_variation_has_price", "display_price" in body)
    _, html = fetch(base + ids["plink"], cookie=CONSENT_ALL)
    add("control_pixel_has_value", bool(PIXEL_VALUE.search(html)))
    rest_all = rest_ids(base, ids, "")
    rest_rng = rest_ids(base, ids, "&isProductCollectionBlock=1&priceRange%5Bmax%5D=1&priceRange%5Bmin%5D=0")
    add("control_wp_rest_price_range_filters", len(rest_all) > 0 and len(rest_rng) < len(rest_all), (len(rest_all), len(rest_rng)))
    if theme == "t2x-probe-plain":
        # Block controls on the plain theme only: it loads wp-hooks so the grid payload prints, and it does not
        # run theme2exsel's claim scrubber over page content (which removes sale-badge markup on its own).
        _, bhtml = fetch(base + ids["blink"])
        add("control_product_grid_payload_has_prices", "woocommerce_blocks-product-list-render" in bhtml and ("%22prices%22" in bhtml or '"prices"' in bhtml))
        add("control_sale_badge_shows", "wc-block-components-product-sale-badge" in bhtml)
    _, html = fetch(base + ids["plink"])
    jar = http.cookiejar.CookieJar()
    st, _, hdrs = fetch_full(api_url(base, f"/wc/store/v1/cart", ids), jar=jar)
    nonce = {k.lower(): v for k, v in hdrs.items()}.get("nonce", "")
    st, body, _ = fetch_full(api_url(base, f"/wc/store/v1/cart/add-item", ids), {"id": ids["pid"], "quantity": 1}, jar,
                             headers={"Nonce": nonce}, as_json=True)
    add("control_storeapi_add_item_works", st in (200, 201) and '"items_count":1' in body, st)
    if theme == "t2x-probe-plain":
        add("control_product_page_has_price", PRICE in html)
        add("control_product_page_has_ld_offers", ld_offers(html))
        _, vhtml = fetch(base + ids["vlink"])
        add("control_variable_form_json_has_price", "display_price" in vhtml)
        st, shop = fetch(f"{base}/shop/")
        _, filtered = fetch(f"{base}/shop/?max_price=1")
        add("control_classic_max_price_filters", len(product_links(filtered)) < len(product_links(shop)))


class PriceMatcher:
    """Finds a known catalogue price in ANY serialisation, channel-agnostic (Codex rounds 7-9).

    The probe gives every product a CANARY price (3-digit pounds, 2 non-zero pence digits, e.g. 731.47) whose
    digits do not occur in ordinary markup. A price is then matched by its digits alone, wherever they are:
    with or without a decimal separator (731.47, 731,47, 73147 minor units), with any trailing precision zeros
    (7314700, 731470000 = Store API raw prices at precision 4-6; 731.4700), and its ex-VAT value at any precision
    (609.56 / 609.558333 / 609558333). No key, attribute, order, whitespace, currency position or encoding
    assumption is needed. Digits glued to letters or other digits (hashes, nonces, ids) are not a match.
    """

    def __init__(self, prices: list[float]):
        self.prices = prices
        parts = set()
        self.targets = []                  # (value, tolerance) for exponent-notation numbers
        for p in prices:
            whole, cents = f"{p:.2f}".split(".")
            parts.add(re.escape(whole) + r"[.,]?" + cents + r"0*")          # any precision / scale (Codex r10 X2)
            v = p / 1.2
            for two in {f"{v:.2f}", f"{int(v * 100) / 100:.2f}"}:
                w2, c2 = two.split(".")
                parts.add(re.escape(w2) + r"[.,]?" + c2 + r"\d*")          # ex-VAT at any precision / scale
            self.targets += [(p, 0.0005), (v, 0.006)]
        # Boundaries: not glued to other digits or letters (hashes, nonces, ids) - except a currency code, which is
        # how money is written (GBP731.47, 731.47GBP; Codex r10 X1).
        cur = ("GBP", "EUR", "USD", "CHF", "SEK", "NOK", "DKK", "PLN", "CZK", "AUD", "CAD", "JPY")
        before = "(?:(?<![\\w.,])" + "".join(f"|(?<={c})|(?<={c.lower()})" for c in cur) + ")"
        after = "(?:(?![\\w])" + "".join(f"|(?={c})|(?={c.lower()})" for c in cur) + ")"
        self.rx = re.compile(before + "(?:" + "|".join(sorted(parts, key=len, reverse=True)) + ")" + after)
        # Exponent notation, with the same currency-aware boundaries (GBP7.3147e2; Codex r12 Z35).
        exp_before = "(?:(?<![\\w.])" + "".join(f"|(?<={c})|(?<={c.lower()})" for c in cur) + ")"
        exp_after = "(?:(?![\\w.])" + "".join(f"|(?={c})|(?={c.lower()})" for c in cur) + ")"
        self.exp = re.compile(exp_before + r"[-+]?\d+(?:\.\d+)?[eE][-+]?\d+" + exp_after)
        self.text = self.rx  # report compatibility

    @staticmethod
    def decoded(body: str) -> str:
        un = html_lib.unescape(body)
        try:
            pct = urllib.parse.unquote(un)
        except Exception:  # noqa: BLE001
            pct = un
        try:
            uni = pct.encode("utf-8", "surrogatepass").decode("unicode_escape") if "\\u" in pct else pct
        except Exception:  # noqa: BLE001
            uni = pct
        return "\n".join(dict.fromkeys([body, un, pct, uni]))

    def find(self, body: str) -> list[str]:
        text = self.decoded(body)
        found = set(self.rx.findall(text))
        for m in self.exp.finditer(text):             # 7.3147e2 and other exponent notation (Codex r10 X1)
            try:
                num = float(m.group(0))
            except ValueError:
                continue
            for value, tol in self.targets:
                for scale in (1, 100, 10 ** 4, 10 ** 6):
                    if abs(num - value * scale) <= tol * scale:
                        found.add(m.group(0))
        return sorted(found)[:8]

    def self_test(self) -> list[tuple[str, bool]]:
        """Every channel and serialisation named in Codex rounds 7-9 must be caught; ordinary numbers must not."""
        p = self.prices[0]
        two = f"{p:.2f}"
        whole, cents = two.split(".")
        minor = whole + cents
        ex = p / 1.2
        must = {
            "two_decimals": f"<span>£{two}</span>",
            "comma_decimals": f"{whole},{cents} €",
            "trailing_currency": f"<span>{two} GBP</span>",
            "ex_vat_2dp": f"<b>{ex:.2f}</b>",
            "ex_vat_fraction": f'{{"price":{ex:.6f}}}',
            "json_number": f'{{"price":{two}}}',
            "json_minor_string": f'{{"price":"{minor}"}}',
            "json_minor_number": f'{{"amount":{minor}}}',
            "raw_precision_6": f'{{"raw_prices":{{"price":"{minor}0000","precision":6}}}}',
            "inline_js": f"<script>var price = {minor};</script>",
            "datalayer_unquoted": f"dataLayer.push({{value:{two},currency:'GBP'}});",
            "aria_label": f'<a aria-label="Price {two} pounds">',
            "microdata": f'<meta itemprop="price" content="{two}">',
            "microdata_reversed": f'<meta content="{two}" itemprop="price">',
            "open_graph": f'<meta property="product:price:amount" content="{two}">',
            "xml_feed": f"<g:price>{two} GBP</g:price>",
            "entity_encoded_json": f'data-product="{{&quot;price&quot;:{two}}}"',
            "unicode_escaped_key": f'{{"pr\\u0069ce":{two}}}',
            "wide_whitespace": '"price":' + " " * 80 + two,
            "price_input": f'<input name="price" value="{two}">',
            "url_parameter": f"/collect?value={two}&currency=GBP",
            "percent_encoded": f"/collect?ev=%7B%22value%22%3A{two}%7D",
            "currency_prefix_glued": f"<span>GBP{two}</span>",
            "currency_suffix_glued": f"<span>{two}GBP</span>",
            "scientific_notation": f'{{"price":{p / 100:.6f}e2}}',
            "scientific_currency_prefix": f"<span>GBP{p / 100:.6f}e2</span>",
            "scientific_currency_suffix": f"<span>{p / 100:.6f}e2GBP</span>",
            "ex_vat_twelve_decimals": f'{{"price":{ex:.12f}}}',
            "ex_vat_scaled_high_precision": f'{{"raw":"{int(ex * 10 ** 12)}"}}',
            "price_scaled_high_precision": f'{{"raw":"{minor}0000000000"}}',
        }
        mustnot = {
            "unrelated_ids": '{"id":123456,"width":"800","menu_order":3}',
            "css": "line-height:1.45;margin:0 12px",
            "svg_path": '<path d="M8.4 10.5L4.5 5.4z"/>',
            "quantity_input": '<input type="number" name="quantity" value="12" min="1">',
            "pagination": "Showing 1–12 of 25 results",
            "nonce_with_digits": f'"nonce":"a{minor}bf"',
            "longer_number": f'"post_id":1{minor}2',
        }
        out = [(f"matcher_detects_{k}", bool(self.find(v))) for k, v in must.items()]
        out += [(f"matcher_ignores_{k}", not self.find(v)) for k, v in mustnot.items()]
        return out


CANARY_DEMO_001, CANARY_VARIATION, CANARY_SALE_REGULAR, CANARY_SALE_PRICE = "731.47", "742.93", "688.39", "653.21"


def apply_canaries(site: "Site") -> None:
    """Give every product a distinctive canary price (local probe site only): DEMO-001, the probe variation and
    DEMO-002 (on sale) get fixed values the explicit checks name; the rest get generated ones."""
    site.php_eval(r'''
$fixed = array( "T2X-DEMO-001" => array( "731.47", "" ), "T2X-DEMO-002" => array( "688.39", "653.21" ) );
$i = 0;
foreach ( wc_get_products( array( "limit" => -1, "status" => "publish", "type" => array( "simple", "variable" ), "orderby" => "ID", "order" => "ASC" ) ) as $p ) {
	if ( $p->is_type( "variable" ) ) {
		foreach ( $p->get_children() as $c ) {
			$v = wc_get_product( $c );
			if ( $v ) { $v->set_regular_price( "742.93" ); $v->set_sale_price( "" ); $v->save(); }
		}
		WC_Product_Variable::sync( $p->get_id() );
		continue;
	}
	$sku = $p->get_sku();
	if ( isset( $fixed[ $sku ] ) ) {
		list( $r, $s ) = $fixed[ $sku ];
	} else {
		++$i;
		$r = sprintf( "%d.%02d", 113 + ( $i * 37 ) % 850, 11 + ( $i * 23 ) % 87 );
		if ( "0" === substr( $r, -1 ) ) { $r = substr( $r, 0, -1 ) . "7"; }
		$s = "";
	}
	$p->set_regular_price( $r ); $p->set_sale_price( $s ); $p->save();
}
wc_delete_product_transients();
echo 1;
''')


def price_matcher(site: Site) -> PriceMatcher:
    """Every real price in the catalogue, read in 'edit' context (never filtered)."""
    raw = site.php_eval(
        '$out = array(); foreach ( wc_get_products( array( "limit" => -1, "status" => "publish", "type" => array( "simple", "variable", "variation" ) ) ) as $p ) {'
        ' foreach ( array( $p->get_regular_price( "edit" ), $p->get_sale_price( "edit" ) ) as $v ) { if ( "" !== (string) $v ) { $out[] = (float) $v; } } '
        ' if ( $p->is_type( "variable" ) ) { foreach ( $p->get_children() as $c ) { $cp = wc_get_product( $c ); if ( $cp ) { foreach ( array( $cp->get_regular_price( "edit" ), $cp->get_sale_price( "edit" ) ) as $v ) { if ( "" !== (string) $v ) { $out[] = (float) $v; } } } } } }'
        ' echo wp_json_encode( array_values( array_unique( $out ) ) );')
    return PriceMatcher(sorted({float(x) for x in json.loads(raw)}))


CRAWL_SKIP = re.compile(r"wp-admin|wp-login|logout|add-to-cart|remove_item|undo_item|_wpnonce|\.(?:css|js|png|jpe?g|gif|webp|svg|woff2?|ico)(?:\?|$)")


IGNORED_QUERY = {"orderby", "order", "min_price", "max_price", "rating_filter", "ver", "v", "_", "replytocom",
                 "add-to-cart", "removed_item", "product-page", "s_type"}

# Endpoints whose non-200 answer is expected for a signed-out visitor and is not a coverage failure.
OPTIONAL_PATHS = ("/wp-json/", "rest_route=", "/?wc-ajax", "/wp-admin/admin-ajax.php", "/my-account", "/checkout", "/cart",
                  "/feed", "/product/feed", "/llms.txt", "/robots.txt", "/?post_type=product&feed")


def crawl(base: str, ids: dict, matcher: PriceMatcher, product_urls: list[str], limit: int = 160,
          budget_s: int = 900) -> dict:
    """Path-agnostic crawl (Codex rounds 7-8: V3, W2, W3).

    Required coverage: every URL the site's own sitemaps list (pretty /wp-sitemap.xml or plain ?sitemap=index;
    at least one must be parsed) plus every product page. Required URLs are fetched first and must answer 200;
    an error or non-200 is a coverage failure, not "visited". Links are resolved against the page they appear on
    (honouring <base href>); fixed endpoints are built under the install prefix. Beyond the required set the crawl
    follows links from every HTML page and sitemap until the cap, which is recorded but not a failure by itself.
    """
    base = base.rstrip("/")
    host = urllib.parse.urlparse(base).netloc
    prefix = urllib.parse.urlparse(base).path.rstrip("/")

    def under_prefix(path: str) -> str:
        if path.startswith("/wp-json/"):
            return api_url(base, path[len("/wp-json"):], ids)   # plain permalinks: ?rest_route= (Codex r12 Z33)
        return base + path if path.startswith("/") else path

    seeds = [under_prefix(s) for s in (
        "/", "/shop/", "/?s=mug&post_type=product", ids["plink"], ids["vlink"], ids["blink"], ids["salelink"],
        "/cart/", "/checkout/", "/my-account/", "/feed/", "/?post_type=product&feed=rss2", "/product/feed/",
        "/llms.txt", "/robots.txt",
        "/wp-json/wc/store/v1/products?per_page=100", "/wp-json/wc/store/v1/products?type=variation&per_page=100",
        "/wp-json/wc/store/v1/products/collection-data?calculate_price_range=true", "/wp-json/wc/store/v1/cart",
        "/wp-json/wc/store/v1/products/categories", "/wp-json/wp/v2/product?per_page=100",
        "/wp-json/oembed/1.0/embed?url=" + urllib.parse.quote(base + ids["plink"], safe=""),
    )]
    posts = [("/?wc-ajax=get_refreshed_fragments", {}),
             ("/?wc-ajax=get_variation", {"product_id": ids["var"], "attribute_size": "S"}),
             ("/wp-admin/admin-ajax.php", {"action": "woocommerce_get_variation", "product_id": ids["var"], "attribute_size": "S"})]

    def norm(href: str, doc_url: str) -> str | None:
        href = html_lib.unescape(href).strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
            return None
        absu = urllib.parse.urljoin(doc_url, href)
        u = urllib.parse.urlparse(absu)
        if u.netloc != host or CRAWL_SKIP.search(absu) or not u.path.startswith(prefix or "/"):
            return None
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True)
             if k not in IGNORED_QUERY and not k.startswith(("filter_", "query_type_"))]
        return urllib.parse.urlunparse(u._replace(fragment="", query=urllib.parse.urlencode(sorted(q))))

    def key(url: str) -> str:
        return url.rstrip("/")

    hits, statuses, inspected = {}, {}, set()

    def inspect(url: str, data=None) -> tuple[int, str, dict]:
        st, body, hdrs = fetch_full(url, data)
        label = url + (" [POST]" if data is not None else "")
        statuses[label] = st
        if st == 200:                      # coverage means a real page: exactly 200 (Codex round 9, W3)
            inspected.add(key(label))
        found = matcher.find(body)
        if found:
            hits[label] = found
        return st, body, hdrs

    # 1. Sitemaps (required discovery). Root: pretty (/wp-sitemap.xml) and plain (/?sitemap=index) are alternates,
    # one must parse. Every child sitemap the accepted index lists must then answer 200 and parse (round 9, W4).
    required, sitemaps, xml_done, sitemap_ok, sitemap_errors = [], [], set(), 0, {}

    def parse_sitemap(doc: str, body: str) -> bool:
        """Parse as XML (Codex r10 X3). A <sitemapindex> lists child sitemaps in <sitemap><loc>; a <urlset> lists
        pages in <url><loc>. Anything else, or malformed XML, is not a sitemap."""
        try:
            root_el = ET.fromstring(body.encode("utf-8"))
        except ET.ParseError:
            return False
        local = lambda tag: tag.rsplit("}", 1)[-1]  # noqa: E731 - namespace-agnostic
        kind = local(root_el.tag)
        if kind not in ("sitemapindex", "urlset"):
            return False
        entry = "sitemap" if kind == "sitemapindex" else "url"
        found = 0
        for el in root_el:
            if local(el.tag) != entry:
                continue
            loc = next((c.text for c in el if local(c.tag) == "loc" and c.text), None)
            n = norm(loc.strip(), doc) if loc else None
            if n:
                (sitemaps if kind == "sitemapindex" else required).append(n)
                found += 1
        return found > 0

    for root in (base + "/wp-sitemap.xml", base + "/?sitemap=index"):
        xml_done.add(key(root))
        st, body, _ = inspect(root)
        if st == 200 and parse_sitemap(root, body):
            sitemap_ok += 1
            break
    while sitemaps:
        sm = sitemaps.pop(0)
        if key(sm) in xml_done:
            continue
        xml_done.add(key(sm))
        st, body, _ = inspect(sm)
        if st != 200 or not parse_sitemap(sm, body):
            sitemap_errors[sm] = st
            continue
        sitemap_ok += 1
    for p in product_urls:
        n = norm(p, base + "/")
        if n and key(n) not in {key(r) for r in required}:
            required.append(n)

    # 2. Required first, then seeds, then everything discovered.
    queue, queued = [], set()
    for u in required + seeds:
        if key(u) not in queued:
            queue.append(u)
            queued.add(key(u))
    fetched, truncated = set(xml_done), False
    started = time.time()
    progress = Path(os.environ.get("T2X_PROBE_PROGRESS", "S:/q/t2x-envato-work/probe_progress.txt"))
    while queue:
        url = queue.pop(0)
        if key(url) in fetched:
            continue
        if len(fetched) >= limit or time.time() - started > budget_s:
            truncated = True
            break
        fetched.add(key(url))
        if len(fetched) % 10 == 0:
            progress.write_text(f"{base} {len(fetched)} fetched, {len(queue)} queued, {int(time.time() - started)} s\n", encoding="utf-8")
        st, body, hdrs = inspect(url)
        ctype = {k.lower(): v for k, v in hdrs.items()}.get("content-type", "")
        if "html" in ctype:
            bm = re.search(r'<base\s[^>]*href\s*=\s*["\']([^"\']+)["\']', body, re.I)
            doc = urllib.parse.urljoin(url, bm.group(1)) if bm else url
            for href in re.findall(r'(?:href|action)\s*=\s*["\']([^"\']+)["\']', body):
                n = norm(href, doc)
                if n and key(n) not in fetched and key(n) not in queued:
                    queue.append(n)
                    queued.add(key(n))
        if "xml" in ctype:
            for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
                n = norm(loc, url)
                if n and key(n) not in fetched and key(n) not in queued:
                    queue.append(n)
                    queued.add(key(n))
    for path, data in posts:
        inspect(base + path, data)

    failed_required = [r for r in required if key(r) not in inspected]
    missing_products = [p for p in product_urls if key(norm(p, base + "/") or p) not in inspected]
    bad = {u: s for u, s in statuses.items() if s >= 500 or (s >= 400 and not any(o in u for o in OPTIONAL_PATHS)
                                                                 and key(u) in {key(r) for r in required})}
    return {"responses": len(statuses), "required": len(required), "sitemaps_parsed": sitemap_ok, "sitemap_errors": sitemap_errors,
            "unvisited_required": failed_required[:20], "hits": hits, "truncated": truncated,
            "missing_products": missing_products, "server_errors": {u: s for u, s in statuses.items() if s >= 500},
            "required_errors": bad, "status_counts": {str(k): list(statuses.values()).count(k) for k in sorted(set(statuses.values()))}}


def crawl_ok(c: dict) -> bool:
    """Pass: at least one sitemap parsed; every sitemap URL and product page answered 200 and was inspected; no
    server/transport error anywhere; no price in any inspected response."""
    return (not c["hits"] and not c["unvisited_required"] and not c["missing_products"] and not c["server_errors"]
            and not c["required_errors"] and not c["sitemap_errors"] and c["required"] > 0 and c["sitemaps_parsed"] > 0)



def crawl_self_test(matcher: "PriceMatcher") -> list[tuple[str, bool]]:
    """Offline proof that the coverage rules fire (Codex rounds 9-10): the crawl runs against mocked responses."""
    B = "http://fixture.test"
    X = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    P = matcher.prices[0]
    ids = {"plink": "/p/", "vlink": "/v/", "blink": "/b/", "salelink": "/s/", "var": 1}
    html_ok = (200, "<html><body>ok</body></html>", {"Content-Type": "text/html"})

    def canon(url: str) -> str:            # a server does not care about query-parameter order
        u = urllib.parse.urlparse(url)
        q = urllib.parse.urlencode(sorted(urllib.parse.parse_qsl(u.query, keep_blank_values=True)))
        return urllib.parse.urlunparse(u._replace(path=u.path.rstrip("/") or "/", query=q, fragment=""))

    def site(pages: dict):
        table = {canon(B + k): v for k, v in pages.items()}

        def fake(url, data=None, jar=None, cookie="", headers=None, as_json=False):
            return table.get(canon(url), (404, "", {"Content-Type": "text/html"}))
        return fake

    index = (200, f'<sitemapindex {X}><sitemap><loc>{B}/?sitemap=products&amp;page=1</loc></sitemap></sitemapindex>', {"Content-Type": "application/xml"})
    child = (200, f'<urlset {X}><url><loc>{B}/p/</loc></url></urlset>', {"Content-Type": "application/xml"})
    cases = {
        "valid_index_and_extensionless_child": ({"/wp-sitemap.xml": index, "/?sitemap=products&page=1": child, "/p": html_ok}, True),
        "loc_only_root_rejected": ({"/wp-sitemap.xml": (200, f"<loc>{B}/p/</loc>", {"Content-Type": "application/xml"}), "/p": html_ok}, False),
        "malformed_xml_rejected": ({"/wp-sitemap.xml": (200, f"<urlset {X}><url><loc>{B}/p/</loc></url>", {"Content-Type": "application/xml"}), "/p": html_ok}, False),
        "child_404_fails": ({"/wp-sitemap.xml": index, "/p": html_ok}, False),
        "required_201_fails": ({"/wp-sitemap.xml": index, "/?sitemap=products&page=1": child, "/p": (201, "<html></html>", {"Content-Type": "text/html"})}, False),
        "price_on_required_page_fails": ({"/wp-sitemap.xml": index, "/?sitemap=products&page=1": child,
                                          "/p": (200, f"<html><span>£{P:.2f}</span></html>", {"Content-Type": "text/html"})}, False),
    }
    out = []
    real = globals()["fetch_full"]
    try:
        for name, (pages, expect) in cases.items():
            globals()["fetch_full"] = site(pages)
            c = crawl(B, ids, matcher, [B + "/p/"], limit=40, budget_s=60)
            out.append((f"crawl_self_test_{name}", crawl_ok(c) is expect))
    finally:
        globals()["fetch_full"] = real
    return out


def probe_api(base: str, ids: dict, checks: list, label: str) -> None:
    """Every API assertion, through api_url(), so it also runs on a plain-permalink install (Codex r12 Z33)."""
    def add(name, ok, detail=""):
        checks.append({"case": f"{label}:api_{name}", "ok": bool(ok), "detail": detail})

    st, body = fetch(api_url(base, "/wc/store/v1/products?per_page=50", ids))
    add("storeapi_products_reached_no_prices", st == 200 and '"id":' in body and '"prices"' not in body, st)
    st, body = fetch(api_url(base, "/wc/store/v1/products/collection-data?calculate_price_range=true", ids))
    add("storeapi_collection_no_range", st == 200 and ('"price_range"' not in body or '"price_range":null' in body), st)
    st, body = fetch(api_url(base, f"/wc/store/v1/products/{ids['var']}", ids))
    add("storeapi_single_no_prices", st == 200 and '"prices"' not in body, st)
    st, _ = fetch(api_url(base, "/wc/v3/products", ids))
    add("rest_v3_needs_auth", st in (401, 403), st)
    rest_all = rest_ids(base, ids, "")
    rest_rng = rest_ids(base, ids, "&isProductCollectionBlock=1&priceRange%5Bmax%5D=1&priceRange%5Bmin%5D=0")
    add("wp_rest_price_range_ignored", len(rest_all) > 0 and rest_all != [-1] and rest_rng == rest_all, (len(rest_all), len(rest_rng)))
    jar = http.cookiejar.CookieJar()
    st, _, hdrs = fetch_full(api_url(base, "/wc/store/v1/cart", ids), jar=jar)
    nonce = {k.lower(): v for k, v in hdrs.items()}.get("nonce", "")
    add("storeapi_cart_reached", st == 200 and bool(nonce), st)
    st, body, _ = fetch_full(api_url(base, "/wc/store/v1/cart/add-item", ids), {"id": ids["pid"], "quantity": 1}, jar,
                             headers={"Nonce": nonce}, as_json=True)
    add("storeapi_add_item_refused", st in (401, 403) and "t2xc_buying_not_allowed" in body, st)


def api_url(base: str, route: str, ids: dict) -> str:
    """A REST URL that works with pretty (/wp-json/...) and plain (?rest_route=...) permalinks (Codex r12 Z33)."""
    path, _, query = route.partition("?")
    if ids.get("plain"):
        return base + "/?rest_route=" + path + (("&" + query) if query else "")
    return base + "/wp-json" + path + (("?" + query) if query else "")


def rest_ids(base: str, ids: dict, extra: str) -> list:
    st, body = fetch(api_url(base, "/wp/v2/product?per_page=100&_fields=id&orderby=id&order=asc" + extra, ids))
    try:
        return [int(x["id"]) for x in json.loads(body)] if st == 200 else [-1]
    except (ValueError, KeyError, TypeError):
        return [-1]


def install_packaged_plugin(dst: Path, zip_path: Path) -> None:
    """Replace the site's plugin folder with the packaged zip's contents."""
    import zipfile
    if not zip_path.exists():
        raise SystemExit(f"packaged plugin not found: {zip_path} (run build/package_suite.py first)")
    shutil.rmtree(dst, ignore_errors=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dst.parent)
    for rel in ("includes/theme-seo.php", "includes/theme-checkout-fields.php"):
        if not (dst / rel).exists():
            raise SystemExit(f"packaged plugin lacks {rel}: the probe would not test what ships")


def classic_checkout_bypass(site: "Site", ids: dict, checks: list, label: str) -> None:
    """A real classic checkout attempt (Codex r12 Z34): a guest fills a priced basket while prices are public and holds
    a valid checkout nonce; the store then switches to price on enquiry; the guest posts the checkout with the nonce
    field, with WooCommerce's _wpnonce fallback, and through a valid order-pay URL. No order may be created. Control:
    the same post while prices are public DOES create an order (so the test can see success)."""
    def add(name, ok, detail=""):
        checks.append({"case": f"{label}:checkout_{name}", "ok": bool(ok), "detail": detail})

    site.php_eval(
        '$p = get_page_by_path( "t2x-probe-classic-checkout" );'
        ' if ( ! $p ) { wp_insert_post( array( "post_type" => "page", "post_status" => "publish", "post_title" => "Probe classic checkout",'
        ' "post_name" => "t2x-probe-classic-checkout", "post_content" => "[woocommerce_checkout]" ) ); }'
        ' $c = get_option( "woocommerce_cod_settings", array() ); $c = is_array( $c ) ? $c : array(); $c["enabled"] = "yes";'
        ' update_option( "woocommerce_cod_settings", $c );'
        ' $o = get_option( "t2xc_pricing", array() ); $o["guest_checkout"] = 1; update_option( "t2xc_pricing", $o ); echo 1;')
    count = lambda: int(site.php_eval('echo count( wc_get_orders( array( "limit" => -1, "return" => "ids", "status" => array_keys( wc_get_order_statuses() ) ) ) );') or -1)  # noqa: E731
    fields = {"billing_first_name": "Probe", "billing_last_name": "Buyer", "billing_country": "GB", "billing_address_1": "1 Test Street",
              "billing_city": "London", "billing_postcode": "SW1A 1AA", "billing_phone": "02000000000",
              "billing_email": "probe@example.test", "payment_method": "cod", "terms": "1", "woocommerce_checkout_place_order": "1"}

    def primed_basket():
        jar = http.cookiejar.CookieJar()
        fetch(site.url + f"/?add-to-cart={ids['pid']}", None, jar)
        _, html = fetch(site.url + "/t2x-probe-classic-checkout/", None, jar)
        m = re.search(r'name="woocommerce-process-checkout-nonce"\s+value="([0-9a-f]+)"', html) or             re.search(r'value="([0-9a-f]+)"\s+name="woocommerce-process-checkout-nonce"', html)
        return jar, (m.group(1) if m else "")

    # Control: public prices, the post places an order.
    set_state(site, "t2x-probe-plain", "public")
    jar, nonce = primed_basket()
    before = count()
    fetch(site.url + "/?wc-ajax=checkout", dict(fields, **{"woocommerce-process-checkout-nonce": nonce}), jar)
    after = count()
    add("control_public_checkout_creates_order", bool(nonce) and after == before + 1, (bool(nonce), before, after))

    attempts = {
        "nonce_field": lambda n: dict(fields, **{"woocommerce-process-checkout-nonce": n}),
        "wpnonce_fallback": lambda n: dict(fields, **{"_wpnonce": n}),
    }
    for name, body in attempts.items():
        set_state(site, "t2x-probe-plain", "public")
        jar, nonce = primed_basket()
        set_state(site, "t2x-probe-plain", "enquiry")
        before = count()
        fetch(site.url + "/?wc-ajax=checkout", body(nonce), jar)
        fetch(site.url + "/t2x-probe-classic-checkout/", body(nonce), jar)
        fetch(site.url + f"/checkout/order-pay/{ids['oid']}/?pay_for_order=true&key={ids['key']}", body(nonce), jar)
        after = count()
        add(f"enquiry_blocks_{name}", bool(nonce) and after == before, (bool(nonce), before, after))
    set_state(site, "t2x-probe-plain", "public")


def default_price_order_ignored(site: "Site", hidden: bool) -> tuple[bool, str]:
    """A store whose DEFAULT catalogue sort is by price: hidden -> the shop lists in the normal order (no
    price-derived order); public control -> the order changes."""
    base_links = product_links(fetch(site.url + "/shop/")[1])
    site.wp("option", "update", "woocommerce_default_catalog_orderby", "price")
    try:
        price_links = product_links(fetch(site.url + "/shop/")[1])
    finally:
        site.wp("option", "update", "woocommerce_default_catalog_orderby", "menu_order")
    same = price_links == base_links and len(base_links) > 0
    return (same if hidden else not same), f"{len(base_links)} links, same order: {same}"


def order_pay_ok(url: str) -> bool:
    _, html = fetch(url)
    return 'id="order_review"' in html and "woocommerce-error" not in html


def make_subdir(src: Path, dst_root: Path, port: int) -> Site:
    if dst_root.exists():
        shutil.rmtree(dst_root)
    shop = dst_root / "doc" / "shop"
    shutil.copytree(src / "site", shop)
    (dst_root / "site").symlink_to(shop, target_is_directory=True) if False else None
    cfg = (shop / "wp-config.php").read_text(encoding="utf-8")
    cfg = cfg.replace((src / "site" / "wp-content" / "database").as_posix(), (shop / "wp-content" / "database").as_posix())
    cfg = cfg.replace((src / "debug.log").as_posix(), (dst_root / "debug.log").as_posix())
    (shop / "wp-config.php").write_text(cfg, encoding="utf-8", newline="\n")
    shutil.copy2(src / "php.ini", dst_root / "php.ini")
    router = dst_root / "router.php"
    router.write_text(
        "<?php\n$doc = '" + (dst_root / "doc").as_posix() + "';\n"
        "$path = parse_url( $_SERVER['REQUEST_URI'], PHP_URL_PATH );\n"
        "if ( is_file( $doc . $path ) && substr( $path, -4 ) !== '.php' ) { return false; }\n"
        "if ( is_file( $doc . $path ) ) { $_SERVER['SCRIPT_NAME'] = $path; $_SERVER['SCRIPT_FILENAME'] = $doc . $path; chdir( dirname( $doc . $path ) ); require $doc . $path; return; }\n"
        "$_SERVER['SCRIPT_NAME'] = '/shop/index.php'; $_SERVER['SCRIPT_FILENAME'] = $doc . '/shop/index.php'; chdir( $doc . '/shop' ); require $doc . '/shop/index.php';\n",
        encoding="utf-8", newline="\n")
    site = Site(dst_root, f"http://127.0.0.1:{port}/shop", port, "/shop")
    (dst_root / "site").mkdir(exist_ok=True) if False else None
    return site


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, default=Path("S:/q/t2x-envato-work/e2e"))
    ap.add_argument("--port", type=int, default=8782)
    ap.add_argument("--subdir-port", type=int, default=8783)
    ap.add_argument("--plugin-zip", type=Path, default=ROOT / "dist" / "theme2exsel-core.zip",
                    help="the packaged plugin to test (build it with build/package_suite.py)")
    a = ap.parse_args()
    checks: list = []

    # Install the PACKAGED plugin (dist/theme2exsel-core.zip), which is what ships: it contains the theme's
    # relocated search and checkout-field files that the source folder does not (Codex r12 Z31).
    dst = a.work / "site" / "wp-content" / "plugins" / "theme2exsel-core"
    install_packaged_plugin(dst, a.plugin_zip)

    site = Site(a.work, f"http://127.0.0.1:{a.port}", a.port)
    ids = setup(site)
    apply_canaries(site)
    # Marketing pixels on with a placeholder ID (local site only), so the consent-gated event code runs.
    site.php_eval('$m = get_option( "t2xc_modules", array() ); $m["pixels"] = 1; $m["consent"] = 1; update_option( "t2xc_modules", $m );'
                  ' $x = get_option( "t2xc_pixels", array() ); $x["meta_pixel_id"] = "100000000000001"; update_option( "t2xc_pixels", $x ); echo 1;')
    log = a.work / "debug.log"
    log.write_text("", encoding="utf-8")
    matcher = price_matcher(site)
    for name, ok in matcher.self_test():
        checks.append({"case": f"self_test:{name}", "ok": ok})
    for name, ok in crawl_self_test(matcher):
        checks.append({"case": f"self_test:{name}", "ok": ok})
    product_paths = json.loads(site.php_eval(
        'echo wp_json_encode( array_values( array_map( function ( $id ) { return untrailingslashit( get_permalink( $id ) ); },'
        ' wc_get_products( array( "limit" => -1, "status" => "publish", "visibility" => "visible", "return" => "ids" ) ) ) ) );'))
    crawls: dict = {}
    site.start(a.work / "site", a.work / "router.php")
    try:
        for theme in ("theme2exsel-child", "t2x-probe-plain"):
            for model in ("enquiry", "login"):
                set_state(site, theme, model)
                # Generic, path-agnostic check: no known price form in ANY crawled response.
                c = crawl(site.url, ids, matcher, product_paths)
                crawls[f"{theme}/{model}"] = c
                checks.append({"case": f"{theme}/{model}:crawl_no_price_anywhere", "ok": crawl_ok(c),
                               "detail": {k: c[k] for k in ("responses", "required", "sitemaps_parsed", "unvisited_required", "hits", "truncated", "missing_products", "server_errors", "required_errors", "sitemap_errors")}})
                probe_hidden(site.url, ids, checks, f"{theme}/{model}")
                # The price-filter widget gate itself (its HTML needs WooCommerce's price lookup table, so the
                # page-level check above is backed by asking the gate directly).
                gate = site.php_eval('echo false === apply_filters( "widget_display_callback", array(), new WC_Widget_Price_Filter(), array() ) ? "hidden" : "shown";')
                checks.append({"case": f"{theme}/{model}:price_widget_gate_hidden", "ok": gate == "hidden", "detail": gate})
                bgate = site.php_eval(BLOCK_GATE)
                checks.append({"case": f"{theme}/{model}:price_blocks_not_rendered", "ok": bgate == "skip,skip,skip,skip", "detail": bgate})
                ok, detail = default_price_order_ignored(site, hidden=True)
                checks.append({"case": f"{theme}/{model}:default_price_order_ignored", "ok": ok, "detail": detail})
            pay = f"{site.url}/checkout/order-pay/{ids['oid']}/?pay_for_order=true&key={ids['key']}"
            set_state(site, theme, "enquiry")
            checks.append({"case": f"{theme}/enquiry:order_pay_page_works", "ok": order_pay_ok(pay)})
            set_state(site, theme, "public")
            c = crawl(site.url, ids, matcher, product_paths)
            crawls[f"{theme}/public"] = c
            # Control: with prices public the same crawl must find prices in many responses, so the pattern works.
            checks.append({"case": f"{theme}/public:control_crawl_finds_prices", "ok": len(c["hits"]) >= 5 and not c["missing_products"] and not c["unvisited_required"],
                           "detail": {"responses": c["responses"], "responses_with_prices": len(c["hits"])}})
            probe_public(site.url, ids, checks, f"{theme}/public", theme)
            gate = site.php_eval('echo false === apply_filters( "widget_display_callback", array(), new WC_Widget_Price_Filter(), array() ) ? "hidden" : "shown";')
            checks.append({"case": f"{theme}/public:control_price_widget_gate_shown", "ok": gate == "shown", "detail": gate})
            bgate = site.php_eval(BLOCK_GATE)
            checks.append({"case": f"{theme}/public:control_price_blocks_render", "ok": bgate == "run,run,run,run", "detail": bgate})
            if theme == "t2x-probe-plain":
                ok, detail = default_price_order_ignored(site, hidden=False)
                checks.append({"case": f"{theme}/public:control_default_price_order_applies", "ok": ok, "detail": detail})
        set_state(site, "theme2exsel-child", "public")
    finally:
        site.stop()

    site.start(a.work / "site", a.work / "router.php")
    try:
        classic_checkout_bypass(site, ids, checks, "t2x-probe-plain")
    finally:
        site.stop()

    # Uninstall removes the plugin's own options, transients and user meta, and KEEPS the invoice and enquiry number
    # counters, so numbers already issued are never reused after a reinstall (Codex r12 Z9, Z30). Then the plugin is
    # put back.
    site.php_eval('update_user_meta( 1, "_t2xc_sl_last", "google probe" ); update_user_meta( 1, "_t2xc_sl_sub_google", "probe-sub" );'
                  ' if ( ! get_option( "t2xc_invoice_counter" ) ) { update_option( "t2xc_invoice_counter", 7 ); }'
                  ' if ( ! get_option( "t2xc_enquiry_counter" ) ) { update_option( "t2xc_enquiry_counter", 3 ); }'
                  ' set_transient( "t2xc_probe_cache", 1, 3600 ); echo 1;')
    site.wp("plugin", "deactivate", "theme2exsel-core")
    site.wp("plugin", "uninstall", "theme2exsel-core", "--skip-delete")
    left = site.php_eval(
        'global $wpdb; $kept = array( "t2xc_invoice_counter", "t2xc_enquiry_counter" );'
        ' $names = $wpdb->get_col( "SELECT option_name FROM {$wpdb->options}" );'
        ' $m = array_filter( $wpdb->get_col( "SELECT meta_key FROM {$wpdb->usermeta}" ), function ( $k ) { return 0 === strpos( $k, "_t2xc_" ); } );'
        ' $o = array_filter( $names, function ( $k ) use ( $kept ) { return 0 === strpos( $k, "t2xc_" ) && ! in_array( $k, $kept, true ); } );'
        ' $c = array_intersect( $names, $kept );'
        ' $t = array_filter( $names, function ( $k ) { return 1 === preg_match( "/^_(site_)?transient_(timeout_)?t2xc_/", $k ); } );'
        ' echo count( $m ) . "," . count( $o ) . "," . count( $c ) . "," . count( $t );')
    checks.append({"case": "uninstall_removes_options_and_user_meta", "ok": left == "0,0,2,0",
                   "detail": f"{left} (user meta, other options, kept counters, transients)"})
    install_packaged_plugin(dst, a.plugin_zip)
    site.wp("plugin", "activate", "theme2exsel-core")
    site.wp("theme2exsel", "setup", f"--config={(ROOT / 'demo' / 'site.json').as_posix()}", "--no-install-woo")

    # T2: the same site served from /shop/ with plain permalinks.
    sub = make_subdir(a.work, a.work.parent / "e2e-subdir", a.subdir_port)
    sub_root_site = sub.root / "doc" / "shop"
    sub_env_site = Site(sub.root, sub.url, sub.port)
    sub_env_site.wp = lambda *args: subprocess.run([PHP, "-c", str(sub.root / "php.ini"), WPCLI, f"--path={sub_root_site.as_posix()}", *args],  # type: ignore[assignment]
                                                    capture_output=True, env=sub.env, timeout=600).stdout.decode("utf-8", "replace").strip()
    sub_env_site.wp("option", "update", "home", sub.url)
    sub_env_site.wp("option", "update", "siteurl", sub.url)
    sub_env_site.wp("rewrite", "structure", "")
    sub_env_site.wp("theme", "activate", "t2x-probe-plain")
    sub_env_site.wp("eval", '$o = get_option( "t2xc_pricing", array() ); $o["model"] = "enquiry"; update_option( "t2xc_pricing", $o );')
    sub.start(sub.root / "doc", sub.root / "router.php")
    try:
        plain = f"{sub.url}/?page_id={ids['checkout']}&order-pay={ids['oid']}&pay_for_order=true&key={ids['key']}"
        checks.append({"case": "subdir-plain:order_pay_page_works", "ok": order_pay_ok(plain)})
        checks.append({"case": "subdir-plain:order_pay_index_php_works", "ok": order_pay_ok(
            f"{sub.url}/index.php?page_id={ids['checkout']}&order-pay={ids['oid']}&pay_for_order=true&key={ids['key']}")})
        jar = http.cookiejar.CookieJar()
        fetch(f"{sub.url}/?add-to-cart={ids['pid']}&page_id={ids['checkout']}&order-pay={ids['oid']}&pay_for_order=1&key={ids['key']}", None, jar)
        checks.append({"case": "subdir-plain:add_to_cart_with_order_pay_refused", "ok": not basket_has(sub.url, jar)})
        jar = http.cookiejar.CookieJar()
        fetch(f"{sub.url}/wp-admin/admin-ajax.php?page_id={ids['checkout']}&order-pay={ids['oid']}&pay_for_order=1&key={ids['key']}",
              {"action": "woocommerce_add_to_cart", "product_id": ids["pid"], "quantity": 1}, jar)
        checks.append({"case": "subdir-plain:admin_ajax_refused", "ok": not basket_has(sub.url, jar)})
        _, html = fetch(f"{sub.url}/?p={ids['pid']}&post_type=product")
        checks.append({"case": "subdir-plain:product_no_price", "ok": PRICE not in html and not ld_offers(html)})
        sub_ids = dict(ids, plink=f"/?p={ids['pid']}&post_type=product", vlink=f"/?p={ids['var']}&post_type=product",
                       blink=f"/?page_id={ids.get('bid', 0)}", salelink="/?post_type=product", plain=True)
        probe_api(sub.url, sub_ids, checks, "subdir-plain/enquiry")
        c = crawl(sub.url, sub_ids, matcher, [])
        crawls["subdir-plain/enquiry"] = c
        checks.append({"case": "subdir-plain/enquiry:crawl_no_price_anywhere", "ok": crawl_ok(c) and c["responses"] >= 15,
                       "detail": {k: c[k] for k in ("responses", "required", "sitemaps_parsed", "unvisited_required", "hits", "truncated", "server_errors", "required_errors", "sitemap_errors")}})
    finally:
        sub.stop()

    logs = []
    for lf in (log, sub.root / "debug.log"):
        if lf.exists():
            logs += [ln for ln in lf.read_text(encoding="utf-8", errors="replace").splitlines() if re.search(r"PHP (Notice|Warning|Fatal|Parse)", ln)]
    checks.append({"case": "php_log_clean", "ok": not logs, "detail": logs[:5]})
    failed = [c for c in checks if not c["ok"]]
    (a.work / "probe_report.json").write_text(json.dumps({"checks": checks, "failed": failed, "price_pattern": matcher.rx.pattern,
                                                          "crawls": crawls}, indent=1), encoding="utf-8")
    print(json.dumps({"status": "FAIL" if failed else "PASS", "checks": len(checks), "failed": [c["case"] for c in failed],
                      "report": str(a.work / "probe_report.json")}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
