"""Regression probes for the buying-model guards (Codex Q2/Q3, R1/R2, S1/S2, T1/T2), run against real WooCommerce.

Needs the site e2e_fresh_site.py built (default S:/q/t2x-envato-work/e2e). For each theme (theme2exsel child, and a
plain non-theme2exsel probe theme that uses WooCommerce's own templates) and each hidden-price state (price on
enquiry; prices after sign-in, signed out) it checks that no price leaks and no basket write gets through, then
checks the public-mode control shows prices. A copy of the site served from a subdirectory with plain permalinks
checks the order-pay route (T2). Writes <work>/probe_report.json; one receipt line; exit 1 on any failure.
"""
from __future__ import annotations

import argparse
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
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHP = "C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe/php.exe"
WPCLI = "S:/q/t2x-envato-work/wp/wp-cli.phar"
PRICE = "8.50"          # demo product T2X-DEMO-001 regular price
VAR_PRICE = "19.99"     # probe variation price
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
        self.server = subprocess.Popen([PHP, "-c", str(self.ini), "-S", f"127.0.0.1:{self.port}", "-t", str(docroot), str(router)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end = time.time() + 30
        while time.time() < end:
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
PIXEL_VALUE = re.compile(r'"value"\s*:\s*8\.5(?![0-9])|"amount"\s*:\s*850(?![0-9])|"price"\s*:\s*"?8\.5(?![0-9])')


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
if ( ! $bp ) {
	$sid = $sale ? $sale->get_id() : 0;
	$content = "<!-- wp:woocommerce/product-new {\"rows\":1,\"columns\":4} /-->"
		. "<!-- wp:woocommerce/single-product {\"productId\":" . $sid . "} --><div class=\"wp-block-woocommerce-single-product\">"
		. "<!-- wp:woocommerce/product-sale-badge {\"badgeContent\":\"amount\"} /--><!-- wp:woocommerce/product-sale-badge {\"badgeContent\":\"percentage\"} /-->"
		. "</div><!-- /wp:woocommerce/single-product -->";
	$bpid = wp_insert_post( array( "post_type" => "page", "post_status" => "publish", "post_title" => "Probe blocks", "post_name" => "t2x-probe-blocks", "post_content" => $content ) );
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

    sa = f"{base}/wp-json/wc/store/v1"
    # Reads: every "no price" assertion also asserts a 200 and the expected response shape.
    st, body = fetch(f"{sa}/products?per_page=50")
    add("storeapi_products_no_prices", st == 200 and '"id":' in body and '"prices"' not in body
        and PRICE.replace(".", "") not in body and VAR_PRICE.replace(".", "") not in body, st)
    st, body = fetch(f"{sa}/products/collection-data?calculate_price_range=true")
    add("storeapi_collection_no_range", st == 200 and ('"price_range"' not in body or '"price_range":null' in body), st)
    st_a, a = fetch(f"{sa}/products?per_page=50&min_price=200000")
    st_b, b = fetch(f"{sa}/products?per_page=50")
    add("storeapi_min_price_ignored", st_a == st_b == 200 and a.count('"id":') == b.count('"id":') > 0)
    st, body = fetch(f"{sa}/products/{ids['var']}")
    add("storeapi_single_no_prices", st == 200 and f'"id":{ids["var"]}' in body and '"prices"' not in body, st)
    st, body = fetch(f"{sa}/products?type=variation&per_page=50")
    add("storeapi_variations_no_prices", st == 200 and '"prices"' not in body and VAR_PRICE.replace(".", "") not in body, st)
    st, body = fetch(f"{base}/wp-json/wc/v3/products")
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
    add("sale_badge_hidden", "wc-block-components-product-sale-badge" not in html and "1.50" not in html and "18%" not in html)
    st, html = fetch(base + ids["plink"], cookie=CONSENT_ALL)
    add("pixel_consented_has_pixel", st == 200 and "fbq(" in html, "control: the Meta pixel is configured and consent granted")
    add("pixel_and_datalayer_no_value", st == 200 and not PIXEL_VALUE.search(html) and PRICE not in html)
    # Store API writes: refused with the plugin's error code, and the basket stays empty.
    jar = http.cookiejar.CookieJar()
    st, _, hdrs = fetch_full(f"{sa}/cart", jar=jar)
    nonce = {k.lower(): v for k, v in hdrs.items()}.get("nonce", "")
    add("storeapi_cart_read_ok", st == 200 and bool(nonce), st)
    st, body, _ = fetch_full(f"{sa}/cart/add-item", {"id": ids["pid"], "quantity": 1}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_add_item_refused", st in (401, 403) and "t2xc_buying_not_allowed" in body, st)
    st, body, _ = fetch_full(f"{sa}/batch", {"requests": [{"path": "/wc/store/v1/cart/add-item", "method": "POST",
                                                           "body": {"id": ids["pid"], "quantity": 1}}]}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_batch_refused", "t2xc_buying_not_allowed" in body and '"items_count":1' not in body, st)
    st, body, _ = fetch_full(f"{sa}/checkout", {"billing_address": {}, "payment_method": "bacs"}, jar, headers={"Nonce": nonce}, as_json=True)
    add("storeapi_checkout_refused", st in (401, 403) and "t2xc_buying_not_allowed" in body, st)
    st, body, _ = fetch_full(f"{sa}/cart", jar=jar)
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

    st, body = fetch(f"{base}/wp-json/wc/store/v1/products?per_page=50")
    add("control_storeapi_has_prices", st == 200 and '"prices"' in body)
    st, body = fetch(f"{base}/wp-json/wc/store/v1/products/collection-data?calculate_price_range=true")
    add("control_storeapi_has_range", st == 200 and '"min_price"' in body)
    _, body = fetch(f"{base}/?wc-ajax=get_variation", {"product_id": ids["var"], "attribute_size": "S"})
    add("control_variation_has_price", "display_price" in body)
    _, html = fetch(base + ids["plink"], cookie=CONSENT_ALL)
    add("control_pixel_has_value", bool(PIXEL_VALUE.search(html)))
    if theme == "t2x-probe-plain":
        # Block controls on the plain theme only: it loads wp-hooks so the grid payload prints, and it does not
        # run theme2exsel's claim scrubber over page content (which removes sale-badge markup on its own).
        _, bhtml = fetch(base + ids["blink"])
        add("control_product_grid_payload_has_prices", "woocommerce_blocks-product-list-render" in bhtml and ("%22prices%22" in bhtml or '"prices"' in bhtml))
        add("control_sale_badge_shows", "wc-block-components-product-sale-badge" in bhtml)
    _, html = fetch(base + ids["plink"])
    jar = http.cookiejar.CookieJar()
    st, _, hdrs = fetch_full(f"{base}/wp-json/wc/store/v1/cart", jar=jar)
    nonce = {k.lower(): v for k, v in hdrs.items()}.get("nonce", "")
    st, body, _ = fetch_full(f"{base}/wp-json/wc/store/v1/cart/add-item", {"id": ids["pid"], "quantity": 1}, jar,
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
    """Finds a known catalogue price in any serialisation (Codex round 7, V2).

    Free text: the price with 2 decimals (8.50 / 8,50), with trailing zeros trimmed (8.5), and its ex-VAT form.
    Inside a monetary JSON/attribute field ("price", "amount", "value", "display_price", "min_price", ...): also
    the bare number (18 for 18.00), the number as a string, and the currency minor unit ("850", 850).
    """

    MONEY_KEYS = ("price", "regular_price", "sale_price", "amount", "value", "display_price", "display_regular_price",
                  "min_price", "max_price", "lowPrice", "highPrice", "price_html", "minPrice", "maxPrice", "total",
                  "line_total", "subtotal", "unitAmount", "price_amount")

    def __init__(self, prices: list[float]):
        # Free text: only the 2-decimal form, which is how a store prints money (wc_price, feeds, emails). Shorter
        # forms (8.4, 10.5, 12) are everyday numbers in SVG paths, CSS and form fields, so they are matched only
        # inside a monetary JSON field or a data-price/amount attribute, where they mean money.
        text_forms, key_forms = set(), set()
        for p in prices:
            for v in (p, round(p / 1.2, 4)):
                two = f"{v:.2f}"
                text_forms.add(two)
                trimmed = two.rstrip("0").rstrip(".")
                key_forms.update({two, trimmed, str(int(round(v * 100)))})
        def alt(forms):
            return "|".join(re.escape(f).replace(r"\.", "[.,]") for f in sorted(forms, key=len, reverse=True))
        self.text = re.compile(r"(?<![\d.,])(?:" + alt(text_forms) + r")(?![\d])")
        keys = "|".join(re.escape(k) for k in self.MONEY_KEYS)
        self.keyed = re.compile(
            r'(?i)(?:["\'](?:' + keys + r')["\']\s*:\s*|data-(?:price|amount|regular-price|sale-price|value)\s*=\s*)'
            r'["\']?(?:' + alt(key_forms) + r')(?![\d])')
        self.prices = prices

    def find(self, body: str) -> list[str]:
        return sorted(set(self.text.findall(body)) | set(self.keyed.findall(body)))[:8]

    def self_test(self) -> list[tuple[str, bool]]:
        """Negative controls: every supported serialisation of a known price must be detected; noise must not."""
        p = self.prices[0]
        two = f"{p:.2f}"
        trimmed = two.rstrip("0").rstrip(".")
        minor = str(int(round(p * 100)))
        integer = next((f"{q:.0f}" for q in self.prices if abs(q - round(q)) < 1e-9), None)
        must = {
            "two_decimals": f"<span>£{two}</span>",
            "comma_decimals": f"{two.replace('.', ',')} €",
            "json_number_trimmed": f'{{"price":{trimmed}}}',
            "json_minor_unit_string": f'{{"price":"{minor}"}}',
            "json_minor_unit_number": f'{{"amount":{minor}}}',
            "pixel_value": f'{{"value":{trimmed},"currency":"GBP"}}',
            "ex_vat": f"<b>{p / 1.2:.2f}</b>",
            "attribute": f'data-price="{two}"',
        }
        if integer:
            must["json_integer_value"] = f'{{"value":{integer}}}'
        mustnot = {"unrelated_number": '{"id":123456,"width":"800"}', "css": "line-height:1.45;margin:0",
                   "svg_path": f'<path d="M{trimmed} 10.5L4.5 5.4z"/>', "form_input_value": '<input type="number" value="12">'}
        must["data_attribute_trimmed"] = f'<span data-price="{trimmed}">'
        out = [(f"matcher_detects_{k}", bool(self.find(v))) for k, v in must.items()]
        out += [(f"matcher_ignores_{k}", not self.find(v)) for k, v in mustnot.items()]
        return out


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


def crawl(base: str, ids: dict, matcher: PriceMatcher, product_urls: list[str], limit: int = 160,
          budget_s: int = 900) -> dict:
    """Path-agnostic crawl (Codex round 7, V3): breadth-first over every same-origin link found in ANY fetched
    HTML page, plus every <loc> in fetched sitemaps, plus the fixed API / feed / AJAX targets. Records statuses,
    fails coverage if truncated, and reports which product pages were reached."""
    host = urllib.parse.urlparse(base).netloc
    seeds = [
        "/", "/shop/", "/?s=mug&post_type=product", ids["plink"], ids["vlink"], ids["blink"], ids["salelink"],
        "/cart/", "/checkout/", "/my-account/", "/feed/", "/?post_type=product&feed=rss2", "/product/feed/",
        "/wp-sitemap.xml", "/llms.txt", "/robots.txt",
        "/wp-json/wc/store/v1/products?per_page=100", "/wp-json/wc/store/v1/products?type=variation&per_page=100",
        "/wp-json/wc/store/v1/products/collection-data?calculate_price_range=true", "/wp-json/wc/store/v1/cart",
        "/wp-json/wc/store/v1/products/categories", "/wp-json/wp/v2/product?per_page=100",
        "/wp-json/oembed/1.0/embed?url=" + urllib.parse.quote(base + ids["plink"], safe=""),
    ]
    posts = [("/?wc-ajax=get_refreshed_fragments", {}),
             ("/?wc-ajax=get_variation", {"product_id": ids["var"], "attribute_size": "S"}),
             ("/wp-admin/admin-ajax.php", {"action": "woocommerce_get_variation", "product_id": ids["var"], "attribute_size": "S"})]

    def norm(href: str) -> str | None:
        href = href.replace("&amp;", "&").replace("&#038;", "&").strip()
        if not href or href.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
            return None
        absu = urllib.parse.urljoin(base + "/", href)
        u = urllib.parse.urlparse(absu)
        if u.netloc != host or CRAWL_SKIP.search(absu):
            return None
        # Sort / filter / cache-buster variants of a listing show the same products: one representative each
        # (price-order inference is covered by its own behavioural checks). Pagination and real routes are kept.
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True)
             if k not in IGNORED_QUERY and not k.startswith(("filter_", "query_type_"))]
        return urllib.parse.urlunparse(u._replace(fragment="", query=urllib.parse.urlencode(sorted(q))))

    queue, seen, hits, statuses = [], set(), {}, {}
    # Required coverage = every URL the site's own sitemaps list (read first, recursively) plus every product page.
    # Those are crawled before anything else; the size cap only fails the crawl if a required URL is left unvisited.
    # Core sitemaps live at /wp-sitemap.xml with pretty permalinks and at /?sitemap=index with plain permalinks.
    required, sitemaps, xml_seen = [], [norm("/wp-sitemap.xml"), norm("/?sitemap=index")], set()
    while sitemaps:
        sm = sitemaps.pop(0)
        if not sm or sm in xml_seen:
            continue
        xml_seen.add(sm)
        st, body, _ = fetch_full(sm)
        statuses[sm] = st
        if matcher.find(body):
            hits[sm] = matcher.find(body)
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
            n = norm(loc)
            if not n:
                continue
            (sitemaps if n.endswith(".xml") or "sitemap" in n else required).append(n)
    seen.update(xml_seen)
    for p in product_urls:
        n = norm(p)
        if n and n not in required:
            required.append(n)
    for s in required + seeds:
        n = s if s.startswith("http") else norm(s)
        if n and n not in queue:
            queue.append(n)
    truncated = False
    started = time.time()
    progress = Path(os.environ.get("T2X_PROBE_PROGRESS", "S:/q/t2x-envato-work/probe_progress.txt"))
    while queue:
        url = queue.pop(0)
        if url in seen:
            continue
        if len(seen) >= limit or time.time() - started > budget_s:
            truncated = True       # recorded; a failure only if required coverage is incomplete (below)
            break
        seen.add(url)
        if len(seen) % 10 == 0:
            progress.write_text(f"{base} {len(seen)} fetched, {len(queue)} queued, {int(time.time() - started)} s\n", encoding="utf-8")
        st, body, hdrs = fetch_full(url)
        statuses[url] = st
        found = matcher.find(body)
        if found:
            hits[url] = found
        ctype = {k.lower(): v for k, v in hdrs.items()}.get("content-type", "")
        if "html" in ctype:
            for href in re.findall(r'(?:href|action)\s*=\s*["\']([^"\']+)["\']', body):
                n = norm(href)
                if n and n not in seen:
                    queue.append(n)
        if "xml" in ctype or url.endswith(".xml"):
            for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body):
                n = norm(loc)
                if n and n not in seen:
                    queue.append(n)
    for path, data in posts:
        url = base + path
        st, body, _ = fetch_full(url, data)
        statuses[url + " [POST]"] = st
        seen.add(url + " [POST]")
        found = matcher.find(body)
        if found:
            hits[url + " [POST]"] = found
    reached = {u.rstrip("/") for u in seen}
    missing_products = [p for p in product_urls if p.rstrip("/") not in reached and (norm(p) or "").rstrip("/") not in reached]
    unvisited_required = [r for r in required if r.rstrip("/") not in reached]
    bad_status = {u: s for u, s in statuses.items() if s >= 500}
    return {"responses": len(seen), "required": len(required), "unvisited_required": unvisited_required[:20],
            "hits": hits, "truncated": truncated, "missing_products": missing_products,
            "server_errors": bad_status, "status_counts": {str(k): list(statuses.values()).count(k) for k in sorted(set(statuses.values()))}}


def crawl_ok(c: dict) -> bool:
    """Pass: every sitemap URL and product page visited, no server/transport errors, no price anywhere. Hitting
    the size or time cap after that is recorded but is not a failure."""
    return not c["hits"] and not c["unvisited_required"] and not c["missing_products"] and not c["server_errors"] and c["required"] > 0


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
    a = ap.parse_args()
    checks: list = []

    # Sync the plugin under test into the E2E site.
    dst = a.work / "site" / "wp-content" / "plugins" / "theme2exsel-core"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(ROOT / "plugin" / "theme2exsel-core", dst)

    site = Site(a.work, f"http://127.0.0.1:{a.port}", a.port)
    ids = setup(site)
    # Marketing pixels on with a placeholder ID (local site only), so the consent-gated event code runs.
    site.php_eval('$m = get_option( "t2xc_modules", array() ); $m["pixels"] = 1; $m["consent"] = 1; update_option( "t2xc_modules", $m );'
                  ' $x = get_option( "t2xc_pixels", array() ); $x["meta_pixel_id"] = "100000000000001"; update_option( "t2xc_pixels", $x ); echo 1;')
    log = a.work / "debug.log"
    log.write_text("", encoding="utf-8")
    matcher = price_matcher(site)
    for name, ok in matcher.self_test():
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
                               "detail": {k: c[k] for k in ("responses", "required", "unvisited_required", "hits", "truncated", "missing_products", "server_errors")}})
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

    # Uninstall removes the plugin's own options and user meta (then the plugin is put back).
    site.php_eval('update_user_meta( 1, "_t2xc_sl_last", "google probe" ); update_user_meta( 1, "_t2xc_sl_sub_google", "probe-sub" ); echo 1;')
    site.wp("plugin", "deactivate", "theme2exsel-core")
    site.wp("plugin", "uninstall", "theme2exsel-core", "--skip-delete")
    left = site.php_eval(
        'global $wpdb;'
        ' $m = array_filter( $wpdb->get_col( "SELECT meta_key FROM {$wpdb->usermeta}" ), function ( $k ) { return 0 === strpos( $k, "_t2xc_" ); } );'
        ' $o = array_filter( $wpdb->get_col( "SELECT option_name FROM {$wpdb->options}" ), function ( $k ) { return 0 === strpos( $k, "t2xc_" ); } );'
        ' echo count( $m ) . "," . count( $o );')
    checks.append({"case": "uninstall_removes_options_and_user_meta", "ok": left == "0,0", "detail": left})
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(ROOT / "plugin" / "theme2exsel-core", dst)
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
                       blink=f"/?page_id={ids.get('bid', 0)}", salelink="/?post_type=product")
        c = crawl(sub.url, sub_ids, matcher, [])
        crawls["subdir-plain/enquiry"] = c
        checks.append({"case": "subdir-plain/enquiry:crawl_no_price_anywhere", "ok": crawl_ok(c) and c["responses"] >= 15,
                       "detail": {k: c[k] for k in ("responses", "required", "unvisited_required", "hits", "truncated", "server_errors")}})
    finally:
        sub.stop()

    logs = []
    for lf in (log, sub.root / "debug.log"):
        if lf.exists():
            logs += [ln for ln in lf.read_text(encoding="utf-8", errors="replace").splitlines() if re.search(r"PHP (Notice|Warning|Fatal|Parse)", ln)]
    checks.append({"case": "php_log_clean", "ok": not logs, "detail": logs[:5]})
    failed = [c for c in checks if not c["ok"]]
    (a.work / "probe_report.json").write_text(json.dumps({"checks": checks, "failed": failed, "price_patterns": [matcher.text.pattern, matcher.keyed.pattern],
                                                          "crawls": crawls}, indent=1), encoding="utf-8")
    print(json.dumps({"status": "FAIL" if failed else "PASS", "checks": len(checks), "failed": [c["case"] for c in failed],
                      "report": str(a.work / "probe_report.json")}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
