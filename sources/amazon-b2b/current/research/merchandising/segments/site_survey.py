"""Read-only survey of every website on the two Hostinger accounts (2026-10-25).

For each WordPress install it runs ONE `wp eval-file -` (no writes): site name, tagline, active plugins,
WooCommerce settings, published/priced product counts, product types, top categories, order count,
published pages, custom post types with content, and user roles. Static sites report their index title.
Each public URL is also fetched once and reduced to its title, meta description, headings, menu labels
and a count of commerce signal words. Counts only: no customer, order or user record is read.

USAGE
    python research/merchandising/segments/site_survey.py
Output: research/merchandising/segments/site_survey_2026-10-25.json (+ a one-line receipt).
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import paramiko
import requests

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local, need  # noqa: E402

OUT = Path(__file__).resolve().parent / "site_survey_2026-10-25.json"
ACCOUNTS = {
    "cloud_professional": ("WP_SSH_HOST", "WP_SSH_PORT", "WP_SSH_USER", "WP_SSH_PASSWORD_ENVISION"),
    "cloud_enterprise": ("WP_SSH_HOST_TRADE", "WP_SSH_PORT_TRADE", "WP_SSH_USER_TRADE", "WP_SSH_PASSWORD_TRADE"),
}
# hosting folder -> public URL that serves it today (from the hPanel + DNS check of 2026-10-25)
PUBLIC_URL = {
    "shop.exsel.ai": "https://exsel.shop/",
    "xtreme-sols.com": "https://envision-connect.com/",
    "dev.fairfields.shop": "https://dev.fairfields.shop/",
    "envisionconnect.shop": "https://envisionconnect.shop/",
    "fairfieldsdistribution.co.uk": "https://fairfieldsdistribution.co.uk/",
    "itsprime.co.uk": "https://itsprime.co.uk/",
    "itsprime.net": "https://itsprime.net/",
    "portal-itsprime.net": "https://portal-itsprime.net/",
    "yousell.online": "https://yousell.online/",
    "exsel.trade": "https://exsel.trade/",
    "digital-mindset.co": "https://digital-mindset.co/",
    "fairfieldsdistribution-co-uk-406491.hostingersite.com":
        "https://fairfieldsdistribution-co-uk-406491.hostingersite.com/",
}
CONTEXT_URLS = {"fairfields.shop (not on Hostinger)": "https://fairfields.shop/"}

WP_EVAL = r"""<?php
global $wpdb;
$o = array(
    'blogname' => get_option('blogname'),
    'tagline' => get_option('blogdescription'),
    'siteurl' => get_option('siteurl'),
    'plugins' => array_values(array_map('dirname', (array) get_option('active_plugins'))),
    'woo' => class_exists('WooCommerce'),
);
if ($o['woo']) {
    $o['currency'] = get_option('woocommerce_currency');
    $o['country'] = get_option('woocommerce_default_country');
    $o['calc_taxes'] = get_option('woocommerce_calc_taxes');
    $o['prices_include_tax'] = get_option('woocommerce_prices_include_tax');
    $o['tax_display_shop'] = get_option('woocommerce_tax_display_shop');
    $o['products_publish'] = (int) $wpdb->get_var("SELECT COUNT(*) FROM {$wpdb->posts} WHERE post_type='product' AND post_status='publish'");
    $o['products_priced'] = (int) $wpdb->get_var("SELECT COUNT(DISTINCT p.ID) FROM {$wpdb->posts} p JOIN {$wpdb->postmeta} m ON m.post_id=p.ID AND m.meta_key='_price' AND m.meta_value+0>0 WHERE p.post_type='product' AND p.post_status='publish'");
    $o['product_types'] = $wpdb->get_results("SELECT t.slug, COUNT(*) c FROM {$wpdb->term_relationships} r JOIN {$wpdb->term_taxonomy} tt ON tt.term_taxonomy_id=r.term_taxonomy_id AND tt.taxonomy='product_type' JOIN {$wpdb->terms} t ON t.term_id=tt.term_id JOIN {$wpdb->posts} p ON p.ID=r.object_id AND p.post_status='publish' GROUP BY t.slug", ARRAY_A);
    $o['top_cats'] = $wpdb->get_results("SELECT t.name, tt.count FROM {$wpdb->term_taxonomy} tt JOIN {$wpdb->terms} t ON t.term_id=tt.term_id WHERE tt.taxonomy='product_cat' ORDER BY tt.count DESC LIMIT 12", ARRAY_A);
    $hpos = $wpdb->get_var("SHOW TABLES LIKE '{$wpdb->prefix}wc_orders'");
    $o['orders'] = $hpos
        ? (int) $wpdb->get_var("SELECT COUNT(*) FROM {$wpdb->prefix}wc_orders WHERE type='shop_order'")
        : (int) $wpdb->get_var("SELECT COUNT(*) FROM {$wpdb->posts} WHERE post_type='shop_order'");
}
$o['pages'] = wp_list_pluck(get_posts(array('post_type' => 'page', 'post_status' => 'publish', 'numberposts' => 40, 'orderby' => 'menu_order title', 'order' => 'ASC')), 'post_title');
$o['custom_post_types'] = array();
foreach (get_post_types(array('_builtin' => false)) as $pt) {
    if (in_array($pt, array('product', 'product_variation', 'shop_order', 'shop_coupon', 'shop_order_refund'), true)) { continue; }
    $c = wp_count_posts($pt);
    if ($c && isset($c->publish) && $c->publish > 0) { $o['custom_post_types'][$pt] = (int) $c->publish; }
}
$o['posts_publish'] = (int) wp_count_posts('post')->publish;
$o['roles'] = array_keys(wp_roles()->roles);
echo json_encode($o);
"""

REMOTE = r"""
for d in ~/domains/*/; do
  name=$(basename "$d"); root="$d/public_html"
  [ -d "$root" ] || continue
  echo "@@SITE $name"
  if [ -f "$root/wp-config.php" ]; then
    (cd "$root" && wp eval-file - --skip-themes 2>/dev/null <<'PHPEOF'
__WP_EVAL__
PHPEOF
)
  else
    f=$(ls "$root"/index.html "$root"/index.php 2>/dev/null | head -1)
    t=$(grep -o -i -m1 '<title>[^<]*' "$f" 2>/dev/null | sed 's/<title>//I')
    files=$(ls "$root" | head -25 | tr '\n' ' ')
    printf '{"static": true, "index": "%s", "title": "%s", "top_files": "%s"}' "$(basename "$f")" "$t" "$files"
  fi
  echo
done
"""

SIGNALS = {
    "add_to_cart": r"add to (cart|basket)",
    "quote": r"\bquote\b|request a quote|enquir",
    "wholesale_trade": r"wholesale|trade (account|price)|\bb2b\b|bulk",
    "moq": r"\bmoq\b|minimum order",
    "login_for_price": r"(log ?in|sign ?in) to (see|view) price",
    "reseller_distributor": r"reseller|distributor|distribution|dropship",
    "service_words": r"\bservices?\b|consult|agency|management|support",
    "booking": r"\bbook (a|an|now)\b|appointment|schedule a call|free consultation",
    "subscription": r"pricing plans?|per month|/mo\b|subscribe|free trial|subscription",
    "marketplace_vendor": r"\bvendors?\b|become a seller|sell with us|store list",
    "digital": r"download|course|e-?book|template|software|saas|\bapp\b",
}


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def http_signals(url: str) -> dict[str, object]:
    try:
        r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 site-survey"})
    except requests.RequestException as exc:
        return {"error": type(exc).__name__}
    page = r.text
    body = page.lower()
    meta = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)', page, re.I)
    nav = re.findall(r"<a[^>]*>(.*?)</a>", "".join(re.findall(r"<nav\b.*?</nav>", page, re.I | re.S)), re.I | re.S)
    return {
        "status": r.status_code,
        "final_url": r.url,
        "title": clean(m.group(1)) if (m := re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)) else None,
        "meta_description": clean(meta.group(1)) if meta else None,
        "h1": [clean(h) for h in re.findall(r"<h1[^>]*>(.*?)</h1>", page, re.I | re.S)][:3],
        "h2": [clean(h) for h in re.findall(r"<h2[^>]*>(.*?)</h2>", page, re.I | re.S)][:10],
        "nav": list(dict.fromkeys(t for t in (clean(n) for n in nav) if t and len(t) < 40))[:30],
        "signals": {k: len(re.findall(p, body)) for k, p in SIGNALS.items()},
        "currency_marks": {c: body.count(c) for c in ("£", "€", "$", "rs.")},
        "generator": m.group(1) if (m := re.search(r'name=["\']generator["\'] content=["\']([^"\']+)', page, re.I)) else None,
    }


def ssh_survey(env: dict[str, str]) -> dict[str, dict[str, object]]:
    sites: dict[str, dict[str, object]] = {}
    script = REMOTE.replace("__WP_EVAL__", WP_EVAL)
    for plan, (h, p, u, pw) in ACCOUNTS.items():
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(need(env, h), port=int(env.get(p, "22")), username=need(env, u), password=need(env, pw),
                  timeout=40, look_for_keys=False, allow_agent=False)
        _i, o, _e = c.exec_command(f"bash -s <<'SURVEYEOF'\n{script}\nSURVEYEOF", timeout=900)
        raw = o.read().decode("utf-8", errors="replace")
        c.close()
        for block in raw.split("@@SITE ")[1:]:
            name, _, rest = block.partition("\n")
            payload = rest.strip().splitlines()[-1] if rest.strip() else ""
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                data = {"parse_error": payload[:300]}
            sites[name.strip()] = {"plan": plan, "wp": data}
    return sites


def main() -> int:
    env = load_env_local()
    sites = ssh_survey(env)
    for folder, url in PUBLIC_URL.items():
        sites.setdefault(folder, {})["public_url"] = url
        sites[folder]["http"] = http_signals(url)
    for label, url in CONTEXT_URLS.items():
        sites[label] = {"plan": "not_on_hostinger", "public_url": url, "http": http_signals(url)}
    OUT.write_text(json.dumps(sites, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[survey] {len(sites)} sites -> {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
