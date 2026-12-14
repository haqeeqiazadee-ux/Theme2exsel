"""Polylang on envision-connect.com: switch it on with English as the default (no /en/ in URLs, every current URL
unchanged), Dutch and French added but hidden from shoppers, and exsel.shop's Dutch product texts copied onto the
matching Envision products (matched by GTIN-14, then barcode, then SKU).

  python -B C:/q/envision-hourly-stock/via_uk.py scripts/envision_polylang/envision_polylang.py plan
  ... apply        backup, maintenance on, activate, languages, re-tag, assign English, maintenance off, verify
                   (any failed check: deactivate both plugins and restore the term/option tables)
  ... copy-nl      Dutch copies of matched products (idempotent: an existing nl translation only gets its text updated)
  ... undo-nl --stamp S    delete the Dutch copies run S created and put back texts it overwrote (journal)
  ... rest-guard   (re)install the REST default-language mu-plugin and prove it
  ... rollback --stamp S   deactivate Polylang and restore the term tables + owned options from backup S

Searched before writing: scripts/localisation/polylang_import (CSV importer for a docker spike container or REST
keys; no activation, language setup, mass assignment or live rollback) and security/exsel-shield (Host and page
checks, reused here). Polylang Pro 3.9 ships `wp pll language` and PLL_Sync_Post_Model::copy, so no language or copy
logic is hand-written. Receipts go to reports/envision_polylang/. Needs the checkout's .env.local (TRADE SSH)."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "security" / "exsel-shield"))
import deploy as D  # noqa: E402
import update_plugins as U  # noqa: E402

HOST, SOURCE = "envision-connect.com", "exsel.shop"
LANGS = [("nl_NL", "nl", "Nederlands", 1), ("fr_FR", "fr", "Français", 2)]   # added hidden (active=false)
CHECK_PATHS = ("/", "/shop/", "/contact-us/", "/my-account/", "/cart/", "/checkout/",
               "/product/intel-core-i5-14500-processor-boxed-bx8071514500/")
BACKUPS = "$HOME/exsel-shield-backups/polylang-envision"
REPORTS = ROOT / "reports" / "envision_polylang"


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def root() -> str:
    return D.root_of(D.SITES[HOST])


def php(h: D.Host, host: str, code: str, env: str = "", timeout: int = 1800) -> dict:
    """Run PHP through `wp eval-file` and return the one XSJSON line it prints."""
    r = D.root_of(D.SITES[host])
    rc, out = h.sh(f"cd {r} && umask 077 && f=$(mktemp /tmp/xs_pl_XXXX.php) && cat > $f <<'XSEOF'\n<?php\n{code}\nXSEOF\n"
                   f"{env} wp eval-file $f --skip-themes --url=https://{host}/ 2>&1; rm -f $f", timeout=timeout)
    line = next((ln for ln in out.splitlines() if ln.startswith("XSJSON:")), None)
    if line is None:
        raise RuntimeError(f"{host}: no result ({out[-400:].strip()})")
    return json.loads(line[7:])


def wp(h: D.Host, cmd: str, timeout: int = 600) -> tuple[int, str]:
    rc, out = h.sh(f"cd {root()} && wp {cmd} --skip-themes 2>&1", timeout=timeout)
    return rc, "\n".join(ln for ln in out.splitlines() if "purged all caches" not in ln.lower()).strip()


def purge(h: D.Host) -> None:
    h.sh(f"cd {root()} && wp litespeed-purge all --skip-themes >/dev/null 2>&1")


def pages(host: str) -> dict:
    s = U.page_session(host)
    out = {}
    for p in CHECK_PATHS:
        try:
            resp = s.get(f"https://{host}{p}", params={"xs": int(time.time())}, timeout=60,
                         headers={"User-Agent": D.UA, "Cookie": f"{U.CACHE_BYPASS_COOKIE}=1"})
            low = resp.text.lower()
            out[p] = {"status": resp.status_code, "final": resp.url.split("?")[0].replace(f"https://{host}", ""),
                      "bytes": len(resp.text), "error_page": "critical error" in low or "fatal error" in low}
        except Exception as e:  # noqa: BLE001
            out[p] = {"status": type(e).__name__, "final": "", "bytes": 0, "error_page": True}
    return out


def pages_ok(before: dict, after: dict) -> list[str]:
    """Pages that worked before must still answer 200 at the same final URL, without an error page or a big shrink."""
    bad = []
    for p, a in after.items():
        b = before.get(p, {})
        if b.get("status") != 200:
            continue
        if a["status"] != 200 or a["error_page"] or a["final"] != b["final"] or a["bytes"] < 0.6 * b["bytes"]:
            bad.append(p)
    return bad


STATE_PHP = r'''
global $wpdb;
$o = array( "active" => array( "pro" => is_plugin_active( "polylang-pro/polylang.php" ), "wc" => is_plugin_active( "polylang-wc/polylang-wc.php" ) ) );
$o["langs"] = $wpdb->get_results( "SELECT t.slug, tt.count, tt.description FROM {$wpdb->terms} t JOIN {$wpdb->term_taxonomy} tt USING(term_id) WHERE tt.taxonomy='language'", ARRAY_A );
foreach ( $o["langs"] as &$l ) { $d = maybe_unserialize( $l["description"] ); $l["locale"] = $d["locale"] ?? null; $l["active"] = $d["active"] ?? true; unset( $l["description"] ); }
$o["products"] = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$wpdb->posts} WHERE post_type='product' AND post_status='publish'" );
$o["products_no_lang"] = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$wpdb->posts} p WHERE p.post_type='product' AND p.post_status='publish' AND NOT EXISTS (SELECT 1 FROM {$wpdb->term_relationships} tr JOIN {$wpdb->term_taxonomy} tt USING(term_taxonomy_id) WHERE tr.object_id=p.ID AND tt.taxonomy='language')" );
$o["default"] = ( get_option( "polylang" )["default_lang"] ?? null );
echo "XSJSON:" . wp_json_encode( $o ) . "\n";
'''

SETUP_PHP = r'''
global $wpdb;
$o = array();
// The old install tagged the English core pages and media "fr": move everything tagged fr back to English.
$fr = PLL()->model->get_language( "fr" ); $en = PLL()->model->get_language( "en" );
if ( $fr && $en && getenv( "XS_RETAG" ) === "1" ) {
  $ids = array_map( "intval", $wpdb->get_col( $wpdb->prepare( "SELECT tr.object_id FROM {$wpdb->term_relationships} tr JOIN {$wpdb->posts} p ON p.ID=tr.object_id WHERE tr.term_taxonomy_id=%d", $fr->get_tax_prop( "language", "term_taxonomy_id" ) ) ) );
  foreach ( array_chunk( $ids, 500 ) as $chunk ) { PLL()->model->post->set_language_in_mass( $chunk, $en ); }
  $o["retagged_fr_to_en"] = count( $ids );
}
PLL()->model->set_language_in_mass( "en" );                 // everything with no language -> English
PLL()->model->clean_languages_cache();
$o["no_lang_left"] = count( (array) PLL()->model->get_objects_with_no_lang( 10 ) );
echo "XSJSON:" . wp_json_encode( $o ) . "\n";
'''

UPGRADE_PHP = r'''
$v = (string) PLL()->options["version"];
if ( version_compare( $v, POLYLANG_VERSION, "<" ) ) { $u = new PLL_Upgrade( PLL()->options ); $u->upgrade(); }
echo "XSJSON:" . wp_json_encode( array( "from" => $v, "now" => (string) PLL()->options["version"] ) ) . "\n";
'''


def state(h: D.Host) -> dict:
    return php(h, HOST, STATE_PHP)


# `wp db export/query` need proc_open, which this host's PHP disables: call mysqldump/mysql directly with a 0600
# defaults file built from wp-config (credentials never printed, file removed straight after).
CNF = (f"cnf=$(mktemp) && chmod 600 $cnf && cd {{r}} && printf '[client]\\nuser=%s\\npassword=%s\\nhost=%s\\n' "
       "\"$(wp config get DB_USER --skip-themes --skip-plugins)\" \"$(wp config get DB_PASSWORD --skip-themes --skip-plugins)\" "
       "\"$(wp config get DB_HOST --skip-themes --skip-plugins)\" > $cnf && db=\"$(wp config get DB_NAME --skip-themes --skip-plugins)\" && ")


TERM_TABLES = ("terms", "term_taxonomy", "term_relationships", "termmeta")
# Options: only the rows this script changes, dumped as REPLACE statements (no DROP/CREATE), so a restore never
# rewinds unrelated settings written in the meantime (Codex PR 307 R1 P2).
OPTION_WHERE = ("option_name IN ('polylang','active_plugins','rewrite_rules','widget_polylang','polylang_wpml_strings') "
                "OR option_name LIKE 'pll\\\\_%' OR option_name LIKE 'polylang\\\\_%'")
STAMP_RE = re.compile(r"^(TEST)?\d{8}T\d{6}Z$")


def backup(h: D.Host, st: str, mu_existed: bool) -> str:
    """Two dumps (term tables whole, owned option rows as REPLACE) plus a marker for the mu-plugin's prior presence.
    Each mysqldump must exit 0 and end with 'Dump completed' before the gzip is accepted (Codex R1 P1)."""
    pre = php(h, HOST, 'global $wpdb; echo "XSJSON:" . wp_json_encode( $wpdb->prefix ) . "\\n";')
    terms = " ".join(f"{pre}{t}" for t in TERM_TABLES)
    base = f"{BACKUPS}/{st}"
    dump = "mysqldump --defaults-extra-file=$cnf --single-transaction --no-tablespaces"
    h.must(f"mkdir -p {BACKUPS} && {CNF.format(r=root())}"
           f"{dump} \"$db\" {terms} > {base}.terms.sql && "
           f"{dump} --no-create-info --replace --skip-add-locks --where=\"{OPTION_WHERE}\" \"$db\" {pre}options > {base}.options.sql; "
           f"rc=$?; rm -f $cnf; [ $rc -eq 0 ] && tail -1 {base}.terms.sql | grep -q 'Dump completed' && "
           f"tail -1 {base}.options.sql | grep -q 'Dump completed' && cat {base}.terms.sql {base}.options.sql | gzip > {base}.sql.gz "
           f"&& gunzip -t {base}.sql.gz && rm -f {base}.terms.sql {base}.options.sql", "table backup", timeout=1800)
    if mu_existed:
        h.must(f"touch {base}.mu-existed", "mu marker")
    return f"{base}.sql.gz"


def maint(h: D.Host, on: bool) -> None:
    if on:
        h.must(f"printf '<?php $upgrading = %s; ?>' \"$(date +%s)\" > {root()}/.maintenance && test -s {root()}/.maintenance", "maintenance on")
    else:
        h.must(f"rm -f {root()}/.maintenance && test ! -e {root()}/.maintenance", "maintenance off")


def restore(h: D.Host, gz: str) -> None:
    """Validate the backup BEFORE touching anything, then deactivate, reload, and put the mu-plugin back to how it was
    (removed only if the backup's run had not found it installed) (Codex R1 P2 x2)."""
    h.must(f"test -s {gz} && gunzip -t {gz}", "backup readable")
    mu_existed = h.sh(f"test -e {gz[:-len('.sql.gz')]}.mu-existed")[0] == 0
    if not mu_existed:
        h.sh(f"rm -f {root()}/wp-content/mu-plugins/{MU_LOCAL.name}")
    wp(h, "plugin deactivate polylang-wc")
    wp(h, "plugin deactivate polylang-pro")
    sql = f"/tmp/xs_pl_restore_{int(time.time())}.sql"
    h.must(f"umask 077 && gunzip -c {gz} > {sql} && {CNF.format(r=root())}mysql --defaults-extra-file=$cnf \"$db\" < {sql}; "
           f"rc=$?; rm -f $cnf {sql}; [ $rc -eq 0 ]", "restore tables", timeout=1800)
    h.sh(f"cd {root()} && wp rewrite flush --skip-themes --skip-plugins >/dev/null 2>&1")


def mu_installed(h: D.Host) -> bool:
    return h.sh(f"test -e {root()}/wp-content/mu-plugins/{MU_LOCAL.name}")[0] == 0


MU_LOCAL = Path(__file__).resolve().parent / "mu" / "envision-polylang-rest-default.php"

REST_PHP = r'''
global $wpdb;
wp_set_current_user( (int) $wpdb->get_var( "SELECT user_id FROM {$wpdb->usermeta} WHERE meta_key='{$wpdb->prefix}capabilities' AND meta_value LIKE '%administrator%' LIMIT 1" ) );
$q = function ( $p ) { $r = new WP_REST_Request( "GET", "/wc/v3/products" ); $r->set_query_params( $p ); $res = rest_do_request( $r ); return array( (int) ( $res->get_headers()["X-WP-Total"] ?? -1 ), is_array( $res->get_data() ) ? wp_list_pluck( $res->get_data(), "id" ) : array() ); };
$en = (int) $wpdb->get_var( "SELECT COUNT(*) FROM {$wpdb->posts} p JOIN {$wpdb->term_relationships} tr ON tr.object_id=p.ID JOIN {$wpdb->term_taxonomy} tt USING(term_taxonomy_id) JOIN {$wpdb->terms} t USING(term_id) WHERE p.post_type='product' AND p.post_status='publish' AND tt.taxonomy='language' AND t.slug='en'" );
$nl = get_posts( array( "post_type" => "product", "lang" => "nl", "fields" => "ids", "posts_per_page" => 1 ) );
$o = array( "en_publish" => $en, "list_default" => $q( array( "status" => "publish", "per_page" => 1 ) )[0] );
if ( $nl ) { $sku = get_post_meta( $nl[0], "_sku", true ); $o["sku_default"] = $q( array( "sku" => $sku, "status" => "any" ) )[1]; $o["sku_nl"] = $q( array( "sku" => $sku, "status" => "any", "lang" => "nl" ) )[1]; $o["nl_id"] = $nl[0]; }
$o["ok"] = $o["list_default"] === $en && ( ! $nl || ( count( $o["sku_default"] ) === 1 && ! in_array( $nl[0], $o["sku_default"], true ) && in_array( $nl[0], $o["sku_nl"], true ) ) );
echo "XSJSON:" . wp_json_encode( $o ) . "\n";
'''


def rest_guard(h: D.Host, rec: dict) -> bool:
    """Install the mu-plugin (sha-checked) and prove REST lists default to English while ?lang=nl still works."""
    body = MU_LOCAL.read_bytes()
    dest = f"{root()}/wp-content/mu-plugins/{MU_LOCAL.name}"
    if h.sh_in(f"umask 022 && cat > {dest}.xs-tmp", body) != 0:
        raise RuntimeError("mu-plugin upload failed")
    h.must(f"test \"$(sha256sum {dest}.xs-tmp | cut -d' ' -f1)\" = {D.sha(body)} && mv -f {dest}.xs-tmp {dest}", "mu-plugin install")
    rec["rest"] = php(h, HOST, REST_PHP)
    return bool(rec["rest"].get("ok"))


def judge(rec: dict) -> list[str]:
    a = rec["after"]
    langs = {l["slug"]: l for l in a["langs"]}
    problems = pages_ok(rec["pages_before"], rec["pages_after"])
    if not (a["active"]["pro"] and a["active"]["wc"]):
        problems.append("plugins not active")
    if a["default"] != "en" or a["products_no_lang"] != 0:
        problems.append(f"default={a['default']} products_without_language={a['products_no_lang']}")
    if any(s not in langs or langs[s]["active"] not in (False, 0, "0") for _, s, _, _ in LANGS):
        problems.append("nl/fr missing or visible to shoppers")
    if not rec.get("rest_ok"):
        problems.append("REST product lists still include translations")
    if rec["new_fatals"] not in ("", "0"):
        problems.append(f"{rec['new_fatals']} new PHP fatals")
    return problems


def mutate(h: D.Host, rec: dict, have: set, fresh: bool) -> None:
    # Separately: Polylang for WooCommerce checks its dependency before Pro counts as active in the same call.
    rec["activate"] = [wp(h, f"plugin activate {slug}")[1][-200:] for slug in ("polylang-pro", "polylang-wc")]
    rec["upgrade"] = php(h, HOST, UPGRADE_PHP)
    for locale, slug, name, order in LANGS:
        cmd = (f"pll language update {slug} --active=false --order={order}" if slug in have else
               f"pll language create {locale} --slug={slug} --name='{name}' --order={order} --active=false --skip-default-cat")
        rc, out = wp(h, cmd)
        if rc != 0:
            raise RuntimeError(f"language {slug}: {out[-200:]}")
        rec.setdefault("languages", {})[slug] = out[-200:]
    # The fr->en re-tag repairs the OLD install's leftovers; only on the first activation, never over real French.
    rec["setup"] = php(h, HOST, SETUP_PHP, env=f"XS_RETAG={1 if fresh else 0}")
    rec["rest_ok"] = rest_guard(h, rec)


def verify(h: D.Host, rec: dict, log: str, offset: str) -> None:
    purge(h)
    time.sleep(4)
    rec["after"] = state(h)
    rec["pages_after"] = pages(HOST)
    rec["new_fatals"] = h.sh(f"tail -c +$(({offset}+1)) {log} 2>/dev/null | grep -c 'PHP Fatal' || true")[1].strip()
    rec["problems"] = judge(rec)


def apply(h: D.Host, rec: dict) -> bool:
    """Any exception or failed check (mutation OR verification) restores the backup before the site reopens
    for good (Codex PR 307 R1 P1)."""
    rec["before"] = state(h)
    rec["pages_before"] = pages(HOST)
    fresh = not rec["before"]["active"]["pro"]
    rec["backup"] = backup(h, rec["stamp"], mu_installed(h))
    log = f"{root()}/wp-content/debug.log"
    offset = h.sh(f"wc -c < {log} 2>/dev/null || echo 0")[1].strip() or "0"
    have = {l["slug"] for l in rec["before"]["langs"]}
    maint(h, True)
    try:
        mutate(h, rec, have, fresh)
        maint(h, False)
        verify(h, rec, log, offset)
    except Exception as e:  # noqa: BLE001 - every failure path ends in the restore below
        rec["error"] = f"{type(e).__name__}: {e}"[:400]
        rec.setdefault("problems", []).append("exception")
    if not rec.get("problems"):
        return True
    maint(h, True)
    try:
        restore(h, rec["backup"])
    finally:
        maint(h, False)
    purge(h)
    rec["rolled_back"] = state(h)
    return False


EXPORT_PHP = r'''
$out = array();
$ids = get_posts( array( "post_type" => "product", "lang" => "nl", "fields" => "ids", "posts_per_page" => -1, "post_status" => "publish" ) );
foreach ( $ids as $id ) {
  $en = pll_get_post( $id, "en" ); if ( ! $en ) { continue; }
  $p = get_post( $id );
  $out[] = array( "ean" => (string) get_post_meta( $en, "ff_ean", true ), "gtin" => (string) get_post_meta( $en, "_global_unique_id", true ),
    "sku" => (string) get_post_meta( $en, "_sku", true ), "title" => $p->post_title, "content" => $p->post_content,
    "excerpt" => $p->post_excerpt, "slug" => $p->post_name );
}
file_put_contents( getenv( "XS_OUT" ), wp_json_encode( $out ) );
echo "XSJSON:" . wp_json_encode( array( "rows" => count( $out ) ) ) . "\n";
'''

COPY_PHP = r'''
global $wpdb;
$rows = json_decode( (string) file_get_contents( getenv( "XS_IN" ) ), true ); $journal = getenv( "XS_JOURNAL" );
if ( ! is_array( $rows ) || ! PLL()->model->get_language( "nl" ) ) { echo "XSJSON:" . wp_json_encode( array( "error" => "no rows or no nl language", "failed" => 1 ) ) . "\n"; return; }
$by = function ( $key, $val ) use ( $wpdb ) { return $val === "" ? 0 : (int) $wpdb->get_var( $wpdb->prepare( "SELECT pm.post_id FROM {$wpdb->postmeta} pm JOIN {$wpdb->posts} p ON p.ID=pm.post_id WHERE pm.meta_key=%s AND pm.meta_value=%s AND p.post_type='product' AND p.post_status='publish' LIMIT 1", $key, $val ) ); };
$o = array( "rows" => count( $rows ), "matched" => 0, "created" => 0, "updated" => 0, "unmatched" => 0, "failed" => 0, "by" => array() );
foreach ( $rows as $row ) {
  $digits = preg_replace( "/\D/", "", $row["ean"] !== "" ? $row["ean"] : $row["gtin"] );
  $id = 0; $how = "";
  if ( $digits !== "" ) { $id = $by( "envision_gtin14", str_pad( $digits, 14, "0", STR_PAD_LEFT ) ); $how = "gtin14"; }
  if ( ! $id && $digits !== "" ) { $id = $by( "_global_unique_id", $digits ); $how = "global_unique_id"; }
  if ( ! $id && $row["sku"] !== "" ) { $id = $by( "_sku", $row["sku"] ); $how = "sku"; }
  if ( ! $id || pll_get_post_language( $id ) !== "en" ) { $o["unmatched"]++; continue; }
  $o["matched"]++; $o["by"][ $how ] = ( $o["by"][ $how ] ?? 0 ) + 1;
  $tr = pll_get_post( $id, "nl" ); $new = false;
  if ( ! $tr ) { $tr = PLL()->sync_post_model->copy( $id, "nl", "copy", false ); if ( ! $tr ) { $o["failed"]++; continue; } $new = true;
    file_put_contents( $journal, wp_json_encode( array( "created" => $tr ) ) . "\n", FILE_APPEND ); }
  else { $prev = get_post( $tr ); file_put_contents( $journal, wp_json_encode( array( "updated" => $tr, "title" => $prev->post_title, "content" => $prev->post_content, "excerpt" => $prev->post_excerpt, "slug" => $prev->post_name ) ) . "\n", FILE_APPEND ); }
  $res = wp_update_post( wp_slash( array( "ID" => $tr, "post_title" => $row["title"], "post_content" => $row["content"], "post_excerpt" => $row["excerpt"], "post_name" => $row["slug"] ) ), true );
  if ( is_wp_error( $res ) || ! $res ) { $o["failed"]++; continue; }
  $new ? $o["created"]++ : $o["updated"]++;
}
echo "XSJSON:" . wp_json_encode( $o ) . "\n";
'''


UNDO_PHP = r"""
$o = array( "deleted" => 0, "restored" => 0, "failed" => 0 );
$lines = array_reverse( file( getenv( "XS_JOURNAL" ), FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES ) ?: array() );
foreach ( $lines as $ln ) {
  $j = json_decode( $ln, true ); if ( ! is_array( $j ) ) { $o["failed"]++; continue; }
  if ( isset( $j["created"] ) ) { if ( pll_get_post_language( (int) $j["created"] ) === "nl" && wp_delete_post( (int) $j["created"], true ) ) { $o["deleted"]++; } else { $o["failed"]++; } }
  elseif ( isset( $j["updated"] ) ) { $r = wp_update_post( wp_slash( array( "ID" => (int) $j["updated"], "post_title" => $j["title"], "post_content" => $j["content"], "post_excerpt" => $j["excerpt"], "post_name" => $j["slug"] ) ), true ); is_wp_error( $r ) ? $o["failed"]++ : $o["restored"]++; }
}
echo "XSJSON:" . wp_json_encode( $o ) . "\n";
"""


def journal_path(st: str) -> str:
    return f"{BACKUPS}/{st}.nl-journal.jsonl"


def copy_nl(h: D.Host, rec: dict) -> bool:
    """Each created post id and each overwritten text is journalled on the server before it changes, so undo-nl
    removes exactly what this run made (a taxonomy backup could not: Codex PR 307 R1 P1)."""
    if not state(h)["active"]["pro"]:
        rec["error"] = "run apply first"
        return False
    journal = journal_path(rec["stamp"])
    h.must(f"mkdir -p {BACKUPS} && : > {journal}", "journal")
    rec["journal"] = journal
    tmp = f"/tmp/xs_nl_{rec['stamp']}.json"
    try:
        rec["export"] = php(h, SOURCE, EXPORT_PHP, env=f"XS_OUT={tmp}")
        before = pages(HOST)
        rec["copy"] = php(h, HOST, COPY_PHP, env=f"XS_IN={tmp} XS_JOURNAL={journal}", timeout=3600)
    finally:
        h.sh(f"rm -f {tmp}")
    purge(h)
    rec["page_problems"] = pages_ok(before, pages(HOST))
    return not rec["page_problems"] and rec["copy"].get("failed", 1) == 0


def undo_nl(h: D.Host, rec: dict, st: str) -> bool:
    journal = journal_path(st)
    h.must(f"test -f {journal}", "journal exists")
    rec["undo"] = php(h, HOST, UNDO_PHP, env=f"XS_JOURNAL={journal}", timeout=3600)
    purge(h)
    return rec["undo"].get("failed", 1) == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["plan", "apply", "copy-nl", "undo-nl", "rest-guard", "rollback"])
    ap.add_argument("--stamp", help="stamp of the run to roll back (apply) or undo (copy-nl)")
    a = ap.parse_args()
    h = D.Host()
    rec: dict = {"action": a.action, "stamp": stamp(), "host": HOST}
    ok = True
    if a.action == "plan":
        rec["state"] = state(h)
        rec["source_nl_products"] = php(h, SOURCE, 'echo "XSJSON:" . wp_json_encode( count( get_posts( array( "post_type" => "product", "lang" => "nl", "fields" => "ids", "posts_per_page" => -1 ) ) ) ) . "\\n";')
    elif a.action == "apply":
        ok = apply(h, rec)
    elif a.action == "copy-nl":
        ok = copy_nl(h, rec) and rest_guard(h, rec)
    elif a.action == "rest-guard":
        ok = rest_guard(h, rec)
    elif a.action == "undo-nl":
        if not a.stamp or not STAMP_RE.fullmatch(a.stamp):
            raise SystemExit("--stamp must look like 20261115T090022Z")
        ok = undo_nl(h, rec, a.stamp)
    else:
        if not a.stamp or not STAMP_RE.fullmatch(a.stamp):        # validated: it ends up in a remote shell command
            raise SystemExit("--stamp must look like 20261115T085848Z")
        maint(h, True)
        try:
            restore(h, f"{BACKUPS}/{a.stamp}.sql.gz")
        finally:
            maint(h, False)
        purge(h)
        rec["state"] = state(h)
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"{a.action}_{rec['stamp']}.json"
    path.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    keys = ("problems", "setup", "copy", "undo", "rest", "error", "page_problems", "state")
    print(json.dumps({"action": a.action, "stamp": rec["stamp"], "ok": ok, **{k: rec[k] for k in keys if k in rec},
                      "receipt": str(path)}, default=str)[:1500])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
