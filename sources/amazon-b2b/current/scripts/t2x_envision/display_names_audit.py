#!/usr/bin/env python3
"""Read-only audit of envision-connect.com product names: every published product must show a name that passes the
theme's name gate, either its own supplier name or a stored clean display name (meta envision_display_name, shown by
envision-display-names.php). A product that fails shows its part number as the page heading.

  python C:/q/envision-hourly-stock/via_uk.py scripts/t2x_envision/display_names_audit.py [--export rows.json]

Prints one JSON receipt line: published, with_display_name, failing_without_display_name, display_name_failing_gate,
unloadable (published products that could not be loaded, so their name was not checked).
--export writes the failing products (id, sku, name, brand, category, ean, attributes) for naming. Exit 0 when all three
failure counts are 0, 1 otherwise. Never writes to the store.
"""
from __future__ import annotations

import argparse
import base64
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish"))

DOCROOT = "domains/xtreme-sols.com/public_html"
WP = "wp --skip-plugins=one-click-demo-import"

# Runs under `wp eval-file` with the live theme loaded. Uses the theme's own gate (theme2exsel_identity_ok) with the
# same leads as theme2exsel_product_title_ok (brand and SKU), so the audit cannot disagree with what shoppers see.
AUDIT_PHP = r"""<?php
$q = new WP_Query( array( 'post_type' => 'product', 'post_status' => 'publish', 'fields' => 'ids', 'posts_per_page' => -1, 'no_found_rows' => true ) );
$missing    = array();
$bad        = array();
$unloadable = array();
$named      = 0;
foreach ( $q->posts as $pid ) {
	$p = wc_get_product( $pid );
	if ( ! $p ) {
		$unloadable[] = (int) $pid; // a published product whose name could not be checked is reported, never skipped (Codex AUD-02)
		continue;
	}
	$leads = array( theme2exsel_product_brand( $p ), (string) $p->get_sku() );
	$dn    = trim( (string) get_post_meta( $pid, 'envision_display_name', true ) );
	if ( '' !== $dn ) {
		$named++;
		if ( ! theme2exsel_identity_ok( $dn, $leads ) ) {
			$bad[] = array( 'id' => $pid, 'sku' => $p->get_sku(), 'display_name' => $dn );
		}
		continue;
	}
	if ( ! theme2exsel_identity_ok( $p->get_name(), $leads ) ) {
		$cats  = wc_get_product_terms( $pid, 'product_cat', array( 'fields' => 'names' ) );
		$attrs = array();
		foreach ( $p->get_attributes() as $a ) {
			$v = $a->is_taxonomy() ? implode( ', ', wc_get_product_terms( $pid, $a->get_name(), array( 'fields' => 'names' ) ) ) : implode( ', ', $a->get_options() );
			if ( count( $attrs ) < 10 && '' !== trim( $v ) ) {
				$attrs[] = wc_attribute_label( $a->get_name() ) . ': ' . mb_substr( $v, 0, 60 );
			}
		}
		$missing[] = array( 'id' => $pid, 'sku' => $p->get_sku(), 'name' => $p->get_name(), 'brand' => theme2exsel_product_brand( $p ),
			'cat' => $cats ? end( $cats ) : '', 'ean' => theme2exsel_product_gtin( $p ), 'attrs' => $attrs );
	}
}
echo wp_json_encode( array( 'published' => count( $q->posts ), 'with_display_name' => $named, 'missing' => $missing, 'bad' => $bad, 'unloadable' => $unloadable ), JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES );
"""


def run_php(client, php: str) -> str:
    """Upload the PHP over stdin (a large file on the command line fails silently), run it with WP-CLI, remove it."""
    tmp = f"/tmp/envision_dn_audit_{secrets.token_hex(6)}.php"
    stdin, out, _ = client.exec_command(f"base64 -d > {tmp}", timeout=120)
    stdin.write(base64.b64encode(php.encode("utf-8")).decode())
    stdin.channel.shutdown_write()
    out.read()
    _, out, _ = client.exec_command(f"cd {DOCROOT} && {WP} eval-file {tmp} 2>&1; rc=$?; rm -f {tmp}; exit $rc", timeout=900)
    text = out.read().decode("utf-8", "replace")
    if out.channel.recv_exit_status() != 0:
        raise SystemExit(json.dumps({"verdict": "ERROR", "detail": "wp eval-file failed"}))
    return text


def summarise(result: dict) -> dict:
    missing, bad = len(result.get("missing") or []), len(result.get("bad") or [])
    unloadable = len(result.get("unloadable") or [])
    return {"verdict": "PASS" if missing == 0 and bad == 0 and unloadable == 0 else "ATTENTION", "published": int(result.get("published", 0)),
            "with_display_name": int(result.get("with_display_name", 0)), "failing_without_display_name": missing,
            "display_name_failing_gate": bad, "unloadable": unloadable}


REQUIRED = {"published": int, "with_display_name": int, "missing": list, "bad": list, "unloadable": list}


def parse(text: str) -> dict:
    """The audit result, or a visible ERROR: a partial or malformed answer must never read as a clean PASS (Codex AUD-01)."""
    start = text.find("{")
    if start < 0:
        raise SystemExit(json.dumps({"verdict": "ERROR", "detail": "no JSON in the audit output"}))
    try:
        result = json.loads(text[start:])
    except ValueError:
        raise SystemExit(json.dumps({"verdict": "ERROR", "detail": "audit output is not valid JSON"})) from None
    bad = [k for k, t in REQUIRED.items() if not isinstance(result.get(k) if isinstance(result, dict) else None, t)]
    if bad:
        raise SystemExit(json.dumps({"verdict": "ERROR", "detail": "audit output missing or malformed: " + ", ".join(bad)}))
    problem = inconsistency(result)
    if problem:
        raise SystemExit(json.dumps({"verdict": "ERROR", "detail": "audit output inconsistent: " + problem}))
    return result


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def inconsistency(result: dict) -> str:
    """Why the counts cannot describe one catalogue, or '' (Codex AUD-03: true/false or negative counts, or more named,
    failing or unloadable products than were published, must never read as PASS)."""
    published, named = result["published"], result["with_display_name"]
    if not _count(published) or not _count(named):
        return "published and with_display_name must be whole numbers, 0 or more"
    for key in ("missing", "bad"):
        if not all(isinstance(row, dict) and _count(row.get("id")) for row in result[key]):
            return f"every {key} row needs a product id"
    if not all(_count(pid) for pid in result["unloadable"]):
        return "unloadable must list product ids"
    if named > published or len(result["bad"]) > named:
        return "more display names than products, or more failing display names than display names"
    if named + len(result["missing"]) + len(result["unloadable"]) > published:
        return "more products counted than were published"
    return ""


def main(argv: list[str] | None = None, client=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", type=Path, help="write the failing products here (JSON) for naming")
    args = ap.parse_args(argv)
    if client is None:
        import live_theme_sync  # noqa: E402  (needs .env.local; imported only for a live run)
        client = live_theme_sync.client()
    try:
        result = parse(run_php(client, AUDIT_PHP))
    finally:
        client.close()
    if args.export:
        args.export.write_text(json.dumps(result.get("missing") or [], ensure_ascii=False, indent=1), encoding="utf-8")
    summary = summarise(result)
    print(json.dumps(summary))
    return 0 if summary["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
