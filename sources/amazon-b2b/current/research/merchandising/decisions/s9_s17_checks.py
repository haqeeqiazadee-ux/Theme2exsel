"""Read-only checks behind decisions S10, S13 and S16 (2026-10-25).

S10  recurring plans: on the services sites, which pages/products advertise monthly, annual or auto-renewing
     plans, which payment links or subscription markers they carry, and how past orders were paid (aggregate
     counts and date range only).
S13  agent channels: per WordPress install, the enabled WooCommerce payment gateways, the Google for WooCommerce
     plugin version, whether it is connected (yes/no only) and whether its changelog mentions the Merchant API.
S16  AI crawler access: per public site, the robots.txt rules naming AI agents, and the HTTP status a homepage
     request gets with each crawler user agent (sent from this PC, so a CDN that verifies bot IPs may treat it
     as a spoof - recorded as such).

No order, customer or user record is read; only counts, settings, titles and plugin metadata.

USAGE
    python research/merchandising/decisions/s9_s17_checks.py
Output: research/merchandising/decisions/s9_s17_checks_2026-10-25.json (+ one receipt line).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import paramiko
import requests

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local, need  # noqa: E402

OUT = Path(__file__).resolve().parent / "s9_s17_checks_2026-10-25.json"
ACCOUNTS = {
    "cloud_professional": ("WP_SSH_HOST", "WP_SSH_PORT", "WP_SSH_USER", "WP_SSH_PASSWORD_ENVISION"),
    "cloud_enterprise": ("WP_SSH_HOST_TRADE", "WP_SSH_PORT_TRADE", "WP_SSH_USER_TRADE", "WP_SSH_PASSWORD_TRADE"),
}
SERVICES_SITES = {"itsprime.co.uk", "digital-mindset.co", "sellonamazon.uk", "sellontiktok.co.uk", "yousell.online"}
PUBLIC_SITES = [
    "https://exsel.shop/", "https://exsel.trade/", "https://envision-connect.com/", "https://dev.fairfields.shop/",
    "https://envisionconnect.shop/", "https://fairfieldsdistribution.co.uk/", "https://yousell.online/",
    "https://digital-mindset.co/", "https://digisel.co.uk/",
]
AGENTS = {
    "browser": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Bingbot": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot",
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
    "ChatGPT-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "Claude-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)",
    "Applebot": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)",
}
AI_TOKENS = ("gptbot", "oai-searchbot", "chatgpt-user", "perplexity", "claudebot", "claude-", "anthropic",
             "google-extended", "ccbot", "bytespider", "applebot-extended", "amazonbot", "meta-externalagent")

WP_EVAL = r"""<?php
global $wpdb;
$o = array('siteurl' => get_option('siteurl'));
$o['gateways_enabled'] = array();
if (function_exists('WC')) {
    foreach (WC()->payment_gateways()->payment_gateways() as $id => $g) {
        if ('yes' === $g->enabled) { $o['gateways_enabled'][] = $id; }
    }
}
$gla = WP_PLUGIN_DIR . '/google-listings-and-ads';
$o['gla_active'] = is_plugin_active('google-listings-and-ads/google-listings-and-ads.php');
if (is_dir($gla)) {
    $data = get_file_data($gla . '/google-listings-and-ads.php', array('v' => 'Version'));
    $o['gla_version'] = $data['v'];
    $readme = @file_get_contents($gla . '/readme.txt');
    $o['gla_changelog_mentions_merchant_api'] = $readme ? (bool) preg_match('/merchant api/i', $readme) : null;
    $o['gla_connected'] = (bool) get_option('gla_merchant_id');
}
if (__SERVICES__) {
    $pat = array(
        'per_month' => '(per month|/month|/mo\b|a month|monthly)',
        'per_year' => '(per year|/year|annual|yearly)',
        'subscription_words' => '(subscription|subscribe|recurring|retainer|auto-?renew|renews|cancel anytime)',
        'paypal_subscription' => '(_xclick-subscriptions|billing/plans|billing/subscriptions|paypal\.com/webapps/billing)',
        'stripe_links' => '(buy\.stripe\.com|checkout\.stripe\.com|billing\.stripe\.com)',
        'other_billing' => '(gocardless|paddle\.com|chargebee|lemonsqueezy|gumroad)',
    );
    $rows = $wpdb->get_results("SELECT ID, post_type, post_title, post_content FROM {$wpdb->posts} WHERE post_status='publish' AND post_type IN ('page','product','post','services')", ARRAY_A);
    $hits = array(); $counts = array_fill_keys(array_keys($pat), 0);
    foreach ($rows as $r) {
        $text = $r['post_title'] . ' ' . wp_strip_all_tags($r['post_content']) . ' ' . $r['post_content'];
        $found = array();
        foreach ($pat as $k => $re) { if (preg_match('~' . $re . '~i', $text)) { $found[] = $k; $counts[$k]++; } }
        $billing = array_intersect($found, array('paypal_subscription', 'stripe_links', 'other_billing', 'subscription_words', 'per_month', 'per_year'));
        if ($billing) { $hits[] = array('type' => $r['post_type'], 'title' => $r['post_title'], 'signals' => array_values($billing)); }
    }
    $o['plan_signal_counts'] = $counts;
    $o['plan_signal_pages'] = array_slice($hits, 0, 40);
    $o['plan_products'] = $wpdb->get_results("SELECT p.post_title t, m.meta_value price FROM {$wpdb->posts} p LEFT JOIN {$wpdb->postmeta} m ON m.post_id=p.ID AND m.meta_key='_price' WHERE p.post_type='product' AND p.post_status='publish' AND p.post_title REGEXP 'plan|month|retainer|package|subscription|management|setup|set-up|creation' ORDER BY p.post_title LIMIT 40", ARRAY_A);
    $hpos = $wpdb->get_var("SHOW TABLES LIKE '{$wpdb->prefix}wc_orders'");
    if ($hpos) {
        $o['orders_by_payment_method'] = $wpdb->get_results("SELECT payment_method m, COUNT(*) c FROM {$wpdb->prefix}wc_orders WHERE type='shop_order' GROUP BY payment_method ORDER BY c DESC", ARRAY_A);
        $o['orders_by_status'] = $wpdb->get_results("SELECT status s, COUNT(*) c FROM {$wpdb->prefix}wc_orders WHERE type='shop_order' GROUP BY status ORDER BY c DESC", ARRAY_A);
        $o['orders_date_range'] = $wpdb->get_row("SELECT MIN(date_created_gmt) first, MAX(date_created_gmt) last FROM {$wpdb->prefix}wc_orders WHERE type='shop_order'", ARRAY_A);
        $o['orders_last_12m'] = (int) $wpdb->get_var("SELECT COUNT(*) FROM {$wpdb->prefix}wc_orders WHERE type='shop_order' AND date_created_gmt > (UTC_TIMESTAMP() - INTERVAL 12 MONTH)");
    } else {
        $o['orders_by_payment_method'] = $wpdb->get_results("SELECT m.meta_value m, COUNT(*) c FROM {$wpdb->posts} p JOIN {$wpdb->postmeta} m ON m.post_id=p.ID AND m.meta_key='_payment_method' WHERE p.post_type='shop_order' GROUP BY m.meta_value ORDER BY c DESC", ARRAY_A);
        $o['orders_by_status'] = $wpdb->get_results("SELECT post_status s, COUNT(*) c FROM {$wpdb->posts} WHERE post_type='shop_order' GROUP BY post_status ORDER BY c DESC", ARRAY_A);
        $o['orders_date_range'] = $wpdb->get_row("SELECT MIN(post_date_gmt) first, MAX(post_date_gmt) last FROM {$wpdb->posts} WHERE post_type='shop_order'", ARRAY_A);
        $o['orders_last_12m'] = (int) $wpdb->get_var("SELECT COUNT(*) FROM {$wpdb->posts} WHERE post_type='shop_order' AND post_date_gmt > (UTC_TIMESTAMP() - INTERVAL 12 MONTH)");
    }
}
echo json_encode($o);
"""

REMOTE = r"""
for d in ~/domains/*/; do
  name=$(basename "$d"); root="$d/public_html"
  [ -f "$root/wp-config.php" ] || continue
  echo "@@SITE $name"
  case " __SERVICES_LIST__ " in *" $name "*) svc=true ;; *) svc=false ;; esac
  (cd "$root" && sed "s/__SERVICES__/$svc/" <<'PHPEOF' | wp eval-file - --skip-themes 2>/dev/null
__WP_EVAL__
PHPEOF
)
  echo
done
"""


def ssh_checks(env: dict[str, str]) -> dict[str, object]:
    script = REMOTE.replace("__WP_EVAL__", WP_EVAL).replace("__SERVICES_LIST__", " ".join(sorted(SERVICES_SITES)))
    sites: dict[str, object] = {}
    for plan, (h, p, u, pw) in ACCOUNTS.items():
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(need(env, h), port=int(env.get(p, "22")), username=need(env, u), password=need(env, pw),
                  timeout=40, look_for_keys=False, allow_agent=False)
        _i, o, _e = c.exec_command(f"bash -s <<'CHECKEOF'\n{script}\nCHECKEOF", timeout=900)
        raw = o.read().decode("utf-8", errors="replace")
        c.close()
        for block in raw.split("@@SITE ")[1:]:
            name, _, rest = block.partition("\n")
            lines = [ln for ln in rest.strip().splitlines() if ln.strip()]
            try:
                sites[name.strip()] = {"plan": plan, **json.loads(lines[-1])}
            except (IndexError, json.JSONDecodeError):
                sites[name.strip()] = {"plan": plan, "parse_error": (lines[-1] if lines else "")[:300]}
    return sites


def robots_ai_rules(base: str) -> dict[str, object]:
    try:
        r = requests.get(base + "robots.txt", timeout=25, headers={"User-Agent": AGENTS["browser"]})
    except requests.RequestException as exc:
        return {"error": type(exc).__name__}
    groups, current = [], {"agents": [], "rules": []}
    for line in r.text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, val = (s.strip() for s in line.split(":", 1))
        if key.lower() == "user-agent":
            if current["rules"]:
                groups.append(current)
                current = {"agents": [], "rules": []}
            current["agents"].append(val)
        elif key.lower() in ("disallow", "allow"):
            current["rules"].append(f"{key.lower()}: {val}")
    groups.append(current)
    ai_groups = [g for g in groups if any(t in a.lower() for a in g["agents"] for t in AI_TOKENS)]
    star = [g for g in groups if "*" in g["agents"]]
    return {
        "status": r.status_code,
        "ai_groups": ai_groups,
        "star_disallows_root": any("disallow: /" == x for g in star for x in g["rules"]),
        "sitemap_lines": len(re.findall(r"(?im)^sitemap:", r.text)),
    }


def ua_probe(base: str) -> dict[str, object]:
    out = {}
    for name, ua in AGENTS.items():
        try:
            r = requests.get(base, timeout=30, headers={"User-Agent": ua}, allow_redirects=False)
            out[name] = {"status": r.status_code, "bytes": len(r.content), "hcdn": r.headers.get("x-hcdn-cache-status")}
        except requests.RequestException as exc:
            out[name] = {"error": type(exc).__name__}
    return out


def main() -> int:
    env = load_env_local()
    result = {"wp": ssh_checks(env), "public": {}}
    for base in PUBLIC_SITES:
        result["public"][base] = {"robots": robots_ai_rules(base), "user_agents": ua_probe(base)}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"[checks] {len(result['wp'])} installs, {len(result['public'])} public sites -> {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
