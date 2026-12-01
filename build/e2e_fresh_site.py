"""Fresh-site end-to-end test of the packaged suite (BUILD-SPEC §6 gate 5).

1. Builds a blank WordPress on SQLite in --work (core files copied from --core, a fresh database, no themes,
   no plugins but the SQLite integration).
2. Installs WooCommerce from a local zip, then the three packaged zips from --dist; activates the child theme
   and theme2exsel Core.
3. Runs `wp theme2exsel setup --config=<site.json> --demo` and times blank-to-store.
4. Serves the site with PHP's built-in server and requests the storefront: home, shop, department, search,
   product, cart (after add-to-cart), checkout, account, legal pages, enquiry, llms.txt, robots.txt, 404.
5. Fails on any unexpected status, any PHP notice/warning/fatal in debug.log, a missing product-page
   structure-v2 block, or a brand string in served HTML.
6. Screenshots home, department and product at 1440 px and 375 px (Playwright, when installed).

Writes <work>/e2e_report.json and prints one receipt line. Exit 1 on failure.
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
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHP = "C:/Users/PC/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe/php.exe"
HARNESS = Path("S:/q/t2x-envato-work/wp")
BRAND = re.compile(r"(?<![0-9a-z_])(?:envision|fairfields?)(?![0-9a-z_])", re.I)
# Product page structure v2: the sections every product page must render (ids/classes from
# woocommerce/content-single-product.php). Kept as plain substrings.
# Product page structure v2 (BUILD-SPEC §3.7, Codex r12 Z36): the layout columns, and on the fully populated demo
# product T2X-DEMO-001 every block the demo gives data for. Videos and documents only render from https URLs (the
# theme refuses plain http), so on this http test site they are verified through the theme's own builders below.
PDP_V2_MARKERS = {
    "layout": ['id="col-head"', 'id="col-gallery"', 'id="col-center"', 'id="col-buybox"', 'id="below"', 'class="pdp__bb'],
    "key_facts": ['class="v2facts'],
    "spec_tables": ['class="v2spec'],
    "questions": ['class="qa'],
    "version_chips": ['class="v2chip'],
    "similar_and_brand": ['class="v2card', 'class="v2tile'],
    "box_contents_and_lines": ['class="v2lines', 'class="v2line'],
}
HTTPS_ONLY_BLOCKS = ("theme2exsel_pdp_videos", "theme2exsel_pdp_documents")
SKIP_CORE = {"wp-content"}


def sh(args: list[str], env: dict | None = None, timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, timeout=timeout, env=env)


class WP:
    def __init__(self, site: Path, php_ini: Path):
        self.site, self.ini = site, php_ini
        self.env = dict(os.environ, WP_CLI_PHP=PHP, WP_CLI_PHP_ARGS=f"-c {php_ini.as_posix()}")

    def __call__(self, *args: str, timeout: int = 900) -> tuple[int, str]:
        r = sh([PHP, "-c", str(self.ini), str(HARNESS / "wp-cli.phar"), f"--path={self.site.as_posix()}", *args], self.env, timeout)
        return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def build_site(core: Path, work: Path, port: int) -> tuple[Path, Path, Path]:
    if work.exists():
        shutil.rmtree(work)
    site = work / "site"
    site.mkdir(parents=True)
    for p in core.iterdir():
        if p.name in SKIP_CORE or p.name == "wp-config.php":
            continue
        (shutil.copytree if p.is_dir() else shutil.copy2)(p, site / p.name)
    wc = site / "wp-content"
    for d in ("themes", "plugins", "uploads", "database", "languages"):
        (wc / d).mkdir(parents=True, exist_ok=True)
    shutil.copytree(core / "wp-content" / "plugins" / "sqlite-database-integration", wc / "plugins" / "sqlite-database-integration")
    shutil.copy2(core / "wp-content" / "db.php", wc / "db.php")
    for idx in ("index.php",):
        shutil.copy2(core / "wp-content" / idx, wc / idx)
    log = work / "debug.log"
    cfg = (core / "wp-config.php").read_text(encoding="utf-8")
    cfg = cfg.replace(str(HARNESS / "site").replace("\\", "/") + "/wp-content/database/", (wc / "database").as_posix() + "/")
    cfg = cfg.replace(str(HARNESS / "debug.log").replace("\\", "/"), log.as_posix())
    (site / "wp-config.php").write_text(cfg, encoding="utf-8", newline="\n")
    ini = (HARNESS / "php.ini").read_text(encoding="utf-8").replace(str(HARNESS / "php_errors.log").replace("\\", "/"), (work / "php_errors.log").as_posix())
    php_ini = work / "php.ini"
    php_ini.write_text(ini, encoding="utf-8", newline="\n")
    router = work / "router.php"
    router.write_text((HARNESS / "router.php").read_text(encoding="utf-8").replace(str(HARNESS / "site").replace("\\", "/"), site.as_posix()), encoding="utf-8", newline="\n")
    return site, php_ini, log


def port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def wait_port(port: int, secs: int = 30) -> bool:
    end = time.time() + secs
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.5)
    return False


def fetch(opener, url: str, data: bytes | None = None) -> tuple[int, str]:
    try:
        with opener.open(urllib.request.Request(url, data=data, headers={"User-Agent": "t2x-e2e"}), timeout=120) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def screenshots(base: str, pages: dict[str, str], out: Path) -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["playwright not installed: no screenshots"]
    made = []
    with sync_playwright() as p:
        try:
            b = p.chromium.connect_over_cdp(os.environ["T2X_CDP"]) if os.environ.get("T2X_CDP") else p.chromium.launch()
        except Exception as exc:  # noqa: BLE001 - screenshots are evidence, not a gate
            return [f"no browser for screenshots: {type(exc).__name__}"]
        for width, height in ((1440, 900), (375, 812)):
            ctx = b.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
            page = ctx.new_page()
            for name, path in pages.items():
                page.goto(base + path, wait_until="networkidle", timeout=120000)
                f = out / f"{name}-{width}.png"
                page.screenshot(path=str(f), full_page=False)
                made.append(f.name)
            ctx.close()
        b.close()
    return made


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", type=Path, default=ROOT / "dist")
    ap.add_argument("--core", type=Path, default=HARNESS / "site")
    ap.add_argument("--woo-zip", type=Path, default=HARNESS / "woocommerce.zip")
    ap.add_argument("--work", type=Path, default=Path("S:/q/t2x-envato-work/e2e"))
    ap.add_argument("--config", type=Path, default=ROOT / "demo" / "site.json")
    ap.add_argument("--port", type=int, default=8782)
    ap.add_argument("--no-shots", action="store_true")
    a = ap.parse_args()

    rep: dict = {"steps": [], "pages": {}, "fail": []}
    t0 = time.time()
    site, ini, log = build_site(a.core, a.work, a.port)
    wp = WP(site, ini)
    url = f"http://127.0.0.1:{a.port}"
    steps = [
        ("core install", ["core", "install", f"--url={url}", "--title=Demo Store", "--admin_user=admin", "--admin_password=e2e-local-only", "--admin_email=admin@example.test", "--skip-email"]),
        ("sqlite plugin", ["plugin", "activate", "sqlite-database-integration"]),
        ("woocommerce", ["plugin", "install", str(a.woo_zip), "--activate"]),
        ("theme", ["theme", "install", str(a.dist / "theme2exsel.zip")]),
        ("child", ["theme", "install", str(a.dist / "theme2exsel-child.zip"), "--activate"]),
        ("core plugin", ["plugin", "install", str(a.dist / "theme2exsel-core.zip"), "--activate"]),
    ]
    t_blank = time.time()
    for name, args in steps:
        rc, out = wp(*args)
        rep["steps"].append({"step": name, "rc": rc, "tail": out.strip()[-300:]})
        if rc != 0:
            rep["fail"].append(f"step {name} rc={rc}")
            break
        if name == "theme" and log.exists():
            # The gate covers the suite's code paths: anything logged while only WordPress + WooCommerce were
            # installed (before the suite's theme/plugin are active) is kept apart as the platform baseline.
            rep["platform_baseline_log"] = log.read_text(encoding="utf-8", errors="replace").splitlines()[-5:]
            log.write_text("", encoding="utf-8")
    if not rep["fail"]:
        rc, out = wp("theme2exsel", "setup", f"--config={a.config.as_posix()}", "--demo", "--no-install-woo")
        rep["steps"].append({"step": "theme2exsel setup", "rc": rc, "tail": out.strip()[-800:]})
        if rc != 0:
            rep["fail"].append("setup failed")
    rep["blank_to_store_seconds"] = round(time.time() - t_blank, 1)

    server = None
    if not rep["fail"] and not port_free(a.port):
        # Never test whatever old process listens there (Codex r12 Z38).
        rep["fail"].append(f"port {a.port} already in use by another process")
    if not rep["fail"]:
        server = subprocess.Popen([PHP, "-c", str(ini), "-S", f"127.0.0.1:{a.port}", "-t", str(site), str(a.work / "router.php")],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            if not wait_port(a.port) or server.poll() is not None:
                rep["fail"].append("server did not start (or exited)")
            else:
                jar = http.cookiejar.CookieJar()
                op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
                rc, pid = wp("eval", "echo (int) wc_get_product_id_by_sku('T2X-DEMO-001');")
                pid = pid.strip().splitlines()[-1] if pid.strip() else "0"
                rc, plink = wp("eval", f"echo get_permalink({int(pid) if pid.isdigit() else 0});")
                plink = plink.strip().splitlines()[-1].replace(url, "") if plink.strip() else "/"
                checks = [
                    ("home", "/", 200), ("shop", "/shop/", 200), ("department", "/product-category/kitchen-dining/", 200),
                    ("search", "/?s=mug&post_type=product", 200), ("product", plink, 200),
                    ("add_to_cart", f"/?add-to-cart={pid}", 200), ("cart", "/cart/", 200), ("checkout", "/checkout/", 200),
                    ("account", "/my-account/", 200), ("terms", "/terms-and-conditions/", 200), ("privacy", "/privacy-policy/", 200),
                    ("returns", "/returns/", 200), ("delivery", "/delivery/", 200), ("cookies", "/cookie-policy/", 200),
                    ("about", "/about/", 200), ("contact", "/contact/", 200), ("enquiry", "/trade-enquiry/", 200),
                    ("llms", "/llms.txt", 200), ("robots", "/robots.txt", 200), ("notfound", "/no-such-page-t2x/", 404),
                ]
                for name, path, want in checks:
                    t = time.time()
                    code, body = fetch(op, url + path)
                    row = {"path": path, "status": code, "ms": int((time.time() - t) * 1000), "bytes": len(body)}
                    if code != want:
                        rep["fail"].append(f"{name}: {code} != {want}")
                    m = BRAND.search(body)
                    if m:
                        rep["fail"].append(f"{name}: brand string {m.group(0)!r} in HTML")
                    if name == "product":
                        missing = [blk for blk, alts in PDP_V2_MARKERS.items()
                                   if not (all(a in body for a in alts) if blk == "layout" else any(a in body for a in alts))]
                        row["pdp_v2_missing"] = missing
                        if missing:
                            rep["fail"].append(f"demo product page lacks structure v2 blocks {missing}")
                    if name == "cart":
                        row["has_item"] = "T2X-DEMO-001" in body or "Stoneware Mug" in body
                        if not row["has_item"]:
                            rep["fail"].append("cart does not show the added product")
                    rep["pages"][name] = row
                # Videos and documents: the theme renders them from https URLs only; on this http site the theme's
                # own builders are asked directly, with attachment URLs served as https (Codex r12 Z36).
                # The builders read post meta by id, so the https copies are served through a read-only
                # get_post_metadata filter for this one request; nothing is written to the store.
                rc, out = wp("eval", '$p = wc_get_product( wc_get_product_id_by_sku( "T2X-DEMO-001" ) ); $id = $p->get_id(); $https = array();'
                             ' foreach ( array( "ff_videos", "ff_documents" ) as $k ) { $rows = json_decode( (string) get_post_meta( $id, $k, true ), true );'
                             ' foreach ( (array) $rows as $i => $r ) { foreach ( array( "src", "href" ) as $f ) { if ( ! empty( $r[ $f ] ) ) { $rows[ $i ][ $f ] = set_url_scheme( $r[ $f ], "https" ); } } }'
                             ' $https[ $k ] = wp_json_encode( $rows, JSON_UNESCAPED_SLASHES ); }'
                             ' add_filter( "get_post_metadata", function ( $v, $oid, $k, $single ) use ( $id, $https ) { return ( (int) $oid === $id && isset( $https[ $k ] ) ) ? ( $single ? $https[ $k ] : array( $https[ $k ] ) ) : $v; }, 10, 4 );'
                             ' echo count( theme2exsel_pdp_videos( $p ) ) . "," . count( theme2exsel_pdp_documents( $p ) );')
                counts = out.strip().splitlines()[-1] if out.strip() else ""
                rep["https_only_blocks"] = counts
                if not re.fullmatch(r"[1-9]\d*,[1-9]\d*", counts):
                    rep["fail"].append(f"demo product videos/documents not built by the theme: {counts}")
                # Privacy page (Codex r12 Z23): setup may replace only the exact draft row WordPress's installer
                # writes. Synthetic rows test theme2exsel_core_privacy_installer_fingerprint(): (1) the installer's
                # row -> 1; kept (0): (2) the same draft made through a WordPress API (empty slug, floating GMT date),
                # (3) installer row with the user's own text, (4) installer row edited later, (5) installer row under
                # the user's own title, (6) an explicitly dated draft with the installer's slug, title and text but a
                # different id. (7) A real draft made with wp_insert_post (default title and text, by the admin) is
                # checked too, and its GMT date must be the floating zero date the fingerprint relies on.
                rc, out = wp("eval", '$def = theme2exsel_core_default_privacy_content(); $home = untrailingslashit( get_option( "home" ) );'
                             ' $base = array( "ID" => 3, "post_type" => "page", "post_status" => "draft", "guid" => $home . "/?page_id=3",'
                             ' "post_title" => __( "Privacy Policy" ), "post_name" => __( "privacy-policy" ), "post_date_gmt" => "2026-01-05 10:00:00",'
                             ' "post_modified_gmt" => "2026-01-05 10:00:00", "post_content" => $def );'
                             ' $cases = array( array(), array( "post_name" => "", "post_date_gmt" => "0000-00-00 00:00:00" ),'
                             ' array( "post_content" => "Our own privacy text, written by the shop." ), array( "post_modified_gmt" => "2026-01-05 11:00:00" ),'
                             ' array( "post_title" => "Our privacy promise" ), array( "ID" => 58, "guid" => $home . "/?page_id=58" ) );'
                             ' $r = array(); foreach ( $cases as $c ) { $r[] = theme2exsel_core_privacy_installer_fingerprint( new WP_Post( (object) array_merge( $base, $c ) ), $def ) ? 1 : 0; }'
                             ' $admin = get_users( array( "orderby" => "ID", "order" => "ASC", "number" => 1 ) )[0];'
                             ' $id = wp_insert_post( array( "post_type" => "page", "post_status" => "draft", "post_author" => $admin->ID, "post_title" => __( "Privacy Policy" ), "post_content" => $def ) );'
                             ' $real = get_post( $id ); $r[] = theme2exsel_core_privacy_installer_fingerprint( $real, $def ) ? 1 : 0;'
                             ' $floating = "0000-00-00 00:00:00" === $real->post_date_gmt ? "floating" : "dated"; wp_delete_post( $id, true );'
                             ' echo ( "" !== $def ? "def" : "nodef" ) . ":" . implode( ",", $r ) . ":" . $floating;')
                verdicts = out.strip().splitlines()[-1] if out.strip() else ""
                rep["privacy_stub_cases"] = verdicts
                if verdicts != "def:1,0,0,0,0,0,0:floating":
                    rep["fail"].append(f"privacy stub test (expect def:1,0,0,0,0,0,0:floating): {verdicts}")
                rc, out = wp("eval", '$p = get_post( (int) get_option( "wp_page_for_privacy_policy" ) );'
                             ' echo ( $p && "publish" === $p->post_status && get_post_meta( $p->ID, "_t2xc_setup", true ) ) ? "replaced" : "kept";')
                installer = out.strip().splitlines()[-1] if out.strip() else ""
                rep["privacy_installer_draft"] = installer
                if installer != "replaced":
                    rep["fail"].append(f"fresh install: WordPress's own privacy draft was not replaced by setup: {installer}")
                if not a.no_shots:
                    shots = a.work / "shots"
                    shots.mkdir(exist_ok=True)
                    rep["screenshots"] = screenshots(url, {"home": "/", "department": "/product-category/kitchen-dining/", "product": plink, "cart": "/cart/"}, shots)
        finally:
            server.terminate()
            server.wait(timeout=20)

    text = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
    issues = [ln for ln in text.splitlines() if re.search(r"PHP (Notice|Warning|Fatal|Deprecated|Parse)", ln)]
    rep["php_log_lines"] = len(issues)
    rep["php_log_sample"] = issues[:20]
    # Zero-notice gate: any notice, warning, fatal or parse error fails, whoever raised it (the suite can trigger
    # them in WordPress or WooCommerce code). Deprecations are reported; those from the suite's own code fail.
    hard = [ln for ln in issues if re.search(r"PHP (Notice|Warning|Fatal|Parse)", ln)]
    own_dep = [ln for ln in issues if "Deprecated" in ln and "theme2exsel" in ln]
    if hard or own_dep:
        rep["fail"].append(f"{len(hard)} PHP notices/warnings/errors, {len(own_dep)} suite deprecations in debug.log")
    rep["seconds"] = round(time.time() - t0, 1)
    rep["status"] = "FAIL" if rep["fail"] else "PASS"
    (a.work / "e2e_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({"status": rep["status"], "fails": len(rep["fail"]), "blank_to_store_s": rep["blank_to_store_seconds"], "php_issue_lines": len(issues), "report": str(a.work / "e2e_report.json")}))
    return 1 if rep["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
