"""Read-only inventory of the E5 package pages on the services sites, for the S9 canonical map (2026-10-27).

For itsprime.co.uk, digital-mindset.co and yousell.online it lists every published page and product: ID, title,
public URL, price (products), the Yoast canonical override if one is set, and whether Yoast marks it noindex.
No record is changed.

USAGE
    python research/merchandising/decisions/e5_canonical_inventory.py
Output: research/merchandising/decisions/e5_canonical_inventory_2026-10-27.json (+ one receipt line).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import paramiko

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import load_env_local, need  # noqa: E402

OUT = Path(__file__).resolve().parent / "e5_canonical_inventory_2026-10-27.json"
SITES = {
    "itsprime.co.uk": ("WP_SSH_HOST", "WP_SSH_PORT", "WP_SSH_USER", "WP_SSH_PASSWORD_ENVISION"),
    "yousell.online": ("WP_SSH_HOST", "WP_SSH_PORT", "WP_SSH_USER", "WP_SSH_PASSWORD_ENVISION"),
    "digital-mindset.co": ("WP_SSH_HOST_TRADE", "WP_SSH_PORT_TRADE", "WP_SSH_USER_TRADE", "WP_SSH_PASSWORD_TRADE"),
}
WP_EVAL = r"""<?php
$out = array('siteurl' => get_option('siteurl'), 'items' => array());
$q = get_posts(array('post_type' => array('page', 'product'), 'post_status' => 'publish', 'numberposts' => -1));
foreach ($q as $p) {
    $out['items'][] = array(
        'id' => $p->ID,
        'type' => $p->post_type,
        'title' => html_entity_decode(get_the_title($p), ENT_QUOTES),
        'url' => get_permalink($p),
        'price' => 'product' === $p->post_type ? get_post_meta($p->ID, '_price', true) : null,
        'yoast_canonical' => get_post_meta($p->ID, '_yoast_wpseo_canonical', true),
        'yoast_noindex' => get_post_meta($p->ID, '_yoast_wpseo_meta-robots-noindex', true),
        'words' => str_word_count(wp_strip_all_tags($p->post_content)),
    );
}
echo json_encode($out);
"""


def main() -> int:
    env = load_env_local()
    result: dict[str, object] = {}
    for site, (h, p, u, pw) in SITES.items():
        c = paramiko.SSHClient()
        c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        c.connect(need(env, h), port=int(env.get(p, "22")), username=need(env, u), password=need(env, pw),
                  timeout=40, look_for_keys=False, allow_agent=False)
        cmd = f"cd ~/domains/{site}/public_html && wp eval-file - --skip-themes 2>/dev/null <<'PHPEOF'\n{WP_EVAL}\nPHPEOF"
        _i, o, _e = c.exec_command(cmd, timeout=600)
        raw = o.read().decode("utf-8", errors="replace").strip().splitlines()
        c.close()
        try:
            result[site] = json.loads(raw[-1])
        except (IndexError, json.JSONDecodeError):
            result[site] = {"parse_error": (raw[-1] if raw else "")[:300]}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    counts = {s: len(v.get("items", [])) for s, v in result.items()}
    print(f"[inventory] {counts} -> {OUT.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
