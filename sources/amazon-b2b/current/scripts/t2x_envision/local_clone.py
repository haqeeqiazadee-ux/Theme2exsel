#!/usr/bin/env python3
"""Localhost clone of envision-connect.com for browser, payment and email tests. Never touches live beyond reads.

integrations/wp_theme/staging_setup.py shares the production database; devclone_provision.py targets Fairfields only and installs on
the host. This one runs on this PC: PHP built-in server, MariaDB, Envision files from the snapshot, a dump with customers and orders
removed, all mail to a local file sink, all gateways off, no live keys.

  python local_clone.py dump      read-only mysqldump over SSH, streamed to --home/dump/live.sql.gz, then filtered
  python local_clone.py files     copy the snapshot tree to --home/site
  python local_clone.py db        install and start MariaDB, import, scrub
  python local_clone.py config    wp-config, php.ini, sink mu-plugin, test catalogue switches
  python local_clone.py serve     start PHP on 127.0.0.1:<port>, return when the home page answers
  python local_clone.py seed      test admin and test customer, COD on, guest checkout state printed; clone only
  python local_clone.py check     prove no live key or customer row survived; one JSON receipt
  python local_clone.py stop      stop PHP and MariaDB started by this tool
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENV_FILE = Path(os.environ.get("T2X_ENV_FILE", "C:/Users/PC/Projects/amazon-dropship-scoring/.env.local"))
ALLOWED_HOSTS = {"127.0.0.1", "localhost"}
DOCROOT = "domains/xtreme-sols.com/public_html"
MARIADB_BIN = Path("C:/Program Files/MariaDB 13.0/bin")
# Tables that hold customers, orders or their traces. Structure is kept so WooCommerce runs; rows are never fetched.
NO_ROWS = (
    "users", "usermeta", "comments", "commentmeta", "woocommerce_order_items", "woocommerce_order_itemmeta", "woocommerce_sessions",
    "woocommerce_api_keys", "woocommerce_payment_tokens", "woocommerce_payment_tokenmeta", "woocommerce_downloadable_product_permissions",
    "woocommerce_log", "wc_orders", "wc_orders_meta", "wc_order_addresses", "wc_order_operational_data", "wc_order_stats", "wc_order_product_lookup",
    "wc_order_tax_lookup", "wc_order_coupon_lookup", "wc_customer_lookup", "wc_webhooks", "wc_download_log", "actionscheduler_logs", "actionscheduler_actions",
    "actionscheduler_claims", "aws_index", "wpmailsmtp_debug_events", "wpmailsmtp_tasks_meta", "hfcm_scripts", "mailpoet_subscribers", "mailpoet_subscriber_segment",
    "mailpoet_scheduled_tasks", "wcboost_wishlist_items", "wcboost_wishlists", "tinvwl_lists", "tinvwl_items", "jetpack_sync_queue", "wt_iew_action_history", "wpforms_logs", "mwai_tasks",
)
# Row-level filters for tables that mix catalogue with customer data.
POST_WHERE = "post_type NOT LIKE 'shop_order%' AND post_type NOT IN ('shop_subscription','wc_order','wc_user_csv_import','revision','scheduled-action','metform-entry')"
SECRET_OPTION = re.compile(r"(secret|password|passwd|token|api[_-]?key|_key$|credential|oauth|client_id|webhook|smtp|mailer|license|purchase_code|stripe|paypal|ppcp|woocommerce_woocommerce_payments|amazon_payments|klarna|wcpay|jetpack|envato|recaptcha|dhl)", re.I)
LIVE_KEY_RE = re.compile(rb"\b(?:sk|rk|pk)_live_[0-9A-Za-z]{6,}|\bwhsec_[0-9A-Za-z]{6,}|\bEAA[0-9A-Za-z]{20,}")
TEST_ADMIN = "t2xclone"
DISABLE_PLUGINS = ("woocommerce-payments/woocommerce-payments.php", "woocommerce-paypal-payments/woocommerce-paypal-payments.php",
                   "woocommerce-gateway-amazon-payments-advanced/woocommerce-gateway-amazon-payments-advanced.php", "wp-mail-smtp/wp_mail_smtp.php",
                   "wp-fastest-cache/wpFastestCache.php", "litespeed-cache/litespeed-cache.php", "jetpack/jetpack.php", "revslider/revslider.php",
                   "elementor/elementor.php", "pro-elements/pro-elements.php", "elementskit-lite/elementskit-lite.php", "metform/metform.php",
                   "gtranslate/gtranslate.php", "image-optimization/image-optimization.php", "wp-all-import/plugin.php", "envato-market/envato-market.php",
                   "one-click-demo-import/one-click-demo-import.php", "exsel-payment-bridge/exsel-payment-bridge.php", "export-media-urls/export-media-urls.php")
SINK_PLUGIN = r"""<?php
/** Clone-only. All mail goes to a file, outbound HTTP is refused except to loopback. Installed by scripts/t2x_envision/local_clone.py. */
add_filter( 'pre_wp_mail', function ( $null, $atts ) {
	$dir = getenv( 'T2X_MAIL_SINK' ) ?: __DIR__ . '/../t2x-mail-sink';
	wp_mkdir_p( $dir );
	$name = sprintf( '%s/%s-%s.json', $dir, gmdate( 'Ymd\THis' ), wp_generate_password( 6, false ) );
	file_put_contents( $name, wp_json_encode( array( 'to' => $atts['to'], 'subject' => $atts['subject'], 'headers' => $atts['headers'], 'message' => $atts['message'] ) ) );
	return true;
}, 1, 2 );
add_filter( 'pre_http_request', function ( $pre, $args, $url ) {
	$host = wp_parse_url( $url, PHP_URL_HOST );
	if ( in_array( $host, array( '127.0.0.1', 'localhost' ), true ) ) { return $pre; }
	return new WP_Error( 't2x_clone_offline', 'clone: outbound HTTP refused' );
}, 1, 3 );
add_filter( 'option_active_plugins', function ( $plugins ) {
	return array_values( array_filter( (array) $plugins, static fn( $p ) => ! in_array( $p, json_decode( T2X_CLONE_OFF, true ), true ) ) );
}, 1 );
"""


def refuse_unless_local(url: str) -> None:
    host = urllib.parse.urlparse(url).hostname
    if host not in ALLOWED_HOSTS:
        raise SystemExit(f"refused: clone target must be localhost, got {host}")


def clone_paths(args: argparse.Namespace) -> dict[str, Path]:
    home = Path(args.home)
    return {"home": home, "site": home / "site", "dump": home / "dump", "data": home / "db", "logs": home / "logs", "state": home / "state.json", "sink": home / "mail-sink"}


def clone_load_state(p: dict[str, Path]) -> dict:
    return json.loads(p["state"].read_text(encoding="utf-8")) if p["state"].exists() else {}


def clone_save_state(p: dict[str, Path], state: dict) -> None:
    p["state"].write_text(json.dumps(state, indent=1), encoding="utf-8")


def ssh():
    import paramiko  # noqa: PLC0415

    env = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip().strip('"').strip("'")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(env["WP_SSH_HOST_TRADE"], int(env.get("WP_SSH_PORT_TRADE") or 22), env["WP_SSH_USER_TRADE"],
                   env["WP_SSH_PASSWORD_TRADE"], timeout=30, allow_agent=False, look_for_keys=False)
    client.get_transport().set_keepalive(20)
    return client


def ssh_output(client, cmd: str, timeout: int = 300) -> str:
    _, out, _ = client.exec_command(cmd, timeout=timeout)
    return out.read().decode("utf-8", "replace").strip()


def cmd_dump(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    """Read-only on the host: a 600 option file, mysqldump, then the file is removed. wp db export writes nothing here."""
    p["dump"].mkdir(parents=True, exist_ok=True)
    client = ssh()
    cd = f"cd ~/{DOCROOT} && "
    wp = "wp --skip-plugins --skip-themes"
    conf = {k: ssh_output(client, f"{cd}{wp} config get {k}") for k in ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST")}
    prefix = ssh_output(client, f"{cd}{wp} config get table_prefix") or "wp_"
    tables = [t for t in ssh_output(client, f"{cd}{wp} db tables --all-tables-with-prefix --format=csv").split(",") if t]
    opt = f"~/.t2x_dump_{secrets.token_hex(4)}.cnf"
    body = f"[client]\nuser={conf['DB_USER']}\npassword=\"{conf['DB_PASSWORD']}\"\nhost={conf['DB_HOST']}\n"
    stdin, _, _ = client.exec_command(f"umask 077; cat > {opt}")
    stdin.write(body)
    stdin.channel.shutdown_write()
    stdin.channel.recv_exit_status()
    no_rows = {prefix + t for t in NO_ROWS}
    out = p["dump"] / "live.sql.gz"
    counts = {"tables": len(tables), "structure_only": 0}
    try:
        with open(out, "wb") as sink:
            for table in tables:
                data_flag = "--no-data" if table in no_rows else ""
                where = f'--where="{POST_WHERE}"' if table == f"{prefix}posts" else ""
                counts["structure_only"] += 1 if data_flag else 0
                cmd = f"mysqldump --defaults-extra-file={opt} --single-transaction --quick --no-tablespaces --default-character-set=utf8mb4 {data_flag} {where} {conf['DB_NAME']} {table} | gzip -1"
                _, so, _ = client.exec_command(cmd, timeout=1800)
                shutil.copyfileobj(so, sink, 1 << 20)
    finally:
        ssh_output(client, f"rm -f {opt}")
    client.close()
    counts["prefix"] = prefix
    state = clone_load_state(p)
    state.update(prefix=prefix)
    clone_save_state(p, state)
    return {"dump_bytes": out.stat().st_size, **counts}


def cmd_files(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    source = Path(args.source)
    if p["site"].exists():
        shutil.rmtree(p["site"])
    shutil.copytree(source, p["site"], ignore=shutil.ignore_patterns("SOURCE_MANIFEST.json", "wp-config.php", "wp-config-sample.php"))
    return {"site": str(p["site"]), "files": sum(1 for x in p["site"].rglob("*") if x.is_file())}


def clone_client_args(state: dict) -> list[str]:
    """Loopback only, so TLS stays off. The password travels in MYSQL_PWD through clone_sql, never in argv."""
    return ["--host=127.0.0.1", f"--port={state['db_port']}", "--user=root", "--skip-ssl", "--default-character-set=utf8mb4"]


def clone_sql(state: dict, args: list[str], data: bytes | None = None, check: bool = True) -> subprocess.CompletedProcess:
    """One MariaDB client call. A failure stops with the client's own message, and no command line or password in it."""
    done = subprocess.run([str(MARIADB_BIN / "mariadb.exe"), *clone_client_args(state), *args], input=data, capture_output=True, env={**os.environ, "MYSQL_PWD": state["db_root"]})
    if check and done.returncode != 0:
        raise SystemExit("mariadb client failed: " + done.stderr.decode("utf-8", "replace").replace(state["db_root"], "***")[:300])
    return done


def start_mariadb(p: dict[str, Path], state: dict) -> None:
    p["logs"].mkdir(parents=True, exist_ok=True)
    log = open(p["logs"] / "mariadb.log", "ab")
    proc = subprocess.Popen([str(MARIADB_BIN / "mariadbd.exe"), f"--datadir={p['data']}", f"--port={state['db_port']}", "--bind-address=127.0.0.1",
                             "--max_allowed_packet=256M", "--innodb_flush_log_at_trx_commit=2", "--console"], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
    state["db_pid"] = proc.pid
    for _ in range(60):
        if clone_sql(state, ["-e", "select 1"], check=False).returncode == 0:
            return
        time.sleep(1)
    raise SystemExit("mariadb did not start")


def scrub_sql(prefix: str) -> str:
    return f"""
DELETE FROM {prefix}options WHERE option_name LIKE '\\_transient%' OR option_name LIKE '\\_site\\_transient%';
DELETE FROM {prefix}posts WHERE post_type LIKE 'shop\\_order%' OR post_type IN ('shop_subscription','metform-entry','wc_user_csv_import');
DELETE pm FROM {prefix}postmeta pm LEFT JOIN {prefix}posts p ON pm.post_id = p.ID WHERE p.ID IS NULL;
DELETE FROM {prefix}postmeta WHERE meta_key LIKE '\\_billing\\_%' OR meta_key LIKE '\\_shipping\\_%' OR meta_key LIKE '\\_customer%' OR meta_key LIKE '\\_paypal%' OR meta_key LIKE '\\_stripe%';
UPDATE {prefix}options SET option_value='http://127.0.0.1:__PORT__' WHERE option_name IN ('home','siteurl');
UPDATE {prefix}options SET option_value='no' WHERE option_name IN ('woocommerce_allow_tracking','blog_public');
UPDATE {prefix}options SET option_value='' WHERE option_name IN ('admin_email','woocommerce_email_from_address','new_admin_email');
"""


def cmd_db(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    if not p["data"].exists():
        state["db_root"] = secrets.token_hex(12)
        subprocess.run([str(MARIADB_BIN / "mariadb-install-db.exe"), f"--datadir={p['data']}", f"--password={state['db_root']}"], check=True, capture_output=True)
    state["db_port"] = args.db_port
    start_mariadb(p, state)
    clone_save_state(p, state)
    clone_sql(state, ["-e", "CREATE DATABASE IF NOT EXISTS envision_clone CHARACTER SET utf8mb4"])
    proc = subprocess.Popen([str(MARIADB_BIN / "mariadb.exe"), *clone_client_args(state), "--max_allowed_packet=256M", "envision_clone"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env={**os.environ, "MYSQL_PWD": state["db_root"]})
    with gzip.open(p["dump"] / "live.sql.gz", "rb") as dump:
        shutil.copyfileobj(dump, proc.stdin, 1 << 20)
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise SystemExit(f"import failed: {err[:400]}")
    sql = scrub_sql(state["prefix"]).replace("__PORT__", str(args.port))
    clone_sql(state, ["envision_clone"], sql.encode())
    rows = clone_sql(state, ["-N", "-B", "envision_clone", "-e", f"SELECT option_name FROM {state['prefix']}options"]).stdout.decode("utf-8", "replace").split()
    secret = [r for r in rows if SECRET_OPTION.search(r)]
    keep = {"woocommerce_stripe_settings"}
    drop = [r for r in secret if r not in keep]
    for start in range(0, len(drop), 200):
        names = ",".join("'" + r.replace("'", "''") + "'" for r in drop[start:start + 200])
        clone_sql(state, ["envision_clone", "-e", f"DELETE FROM {state['prefix']}options WHERE option_name IN ({names})"])
    stripe = "a:2:{s:7:\"enabled\";s:2:\"no\";s:8:\"testmode\";s:3:\"yes\";}"
    clone_sql(state, ["envision_clone", "-e", f"UPDATE {state['prefix']}options SET option_value='{stripe}' WHERE option_name='woocommerce_stripe_settings'"])
    state["scrubbed_options"] = len(drop)
    clone_save_state(p, state)
    return {"scrubbed_options": len(drop), "db_port": state["db_port"]}


def cmd_config(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    url = f"http://127.0.0.1:{args.port}"
    refuse_unless_local(url)
    salts = "\n".join(f"define('{k}', '{secrets.token_hex(24)}');" for k in ("AUTH_KEY", "SECURE_AUTH_KEY", "LOGGED_IN_KEY", "NONCE_KEY", "AUTH_SALT", "SECURE_AUTH_SALT", "LOGGED_IN_SALT", "NONCE_SALT"))
    off = json.dumps(list(DISABLE_PLUGINS))
    config = f"""<?php
define('DB_NAME', 'envision_clone'); define('DB_USER', 'root'); define('DB_PASSWORD', '{state["db_root"]}'); define('DB_HOST', '127.0.0.1:{state["db_port"]}');
define('DB_CHARSET', 'utf8mb4'); define('DB_COLLATE', '');
{salts}
$table_prefix = '{state["prefix"]}';
define('WP_HOME', '{url}'); define('WP_SITEURL', '{url}');
define('WP_ENVIRONMENT_TYPE', 'local'); define('DISABLE_WP_CRON', true); define('WP_DEBUG', false); define('FS_METHOD', 'direct'); define('WP_MEMORY_LIMIT', '1024M');
define('T2X_CLONE_OFF', '{off}');
if ( ! defined( 'ABSPATH' ) ) {{ define( 'ABSPATH', __DIR__ . '/' ); }}
require_once ABSPATH . 'wp-settings.php';
"""
    (p["site"] / "wp-config.php").write_text(config, encoding="utf-8", newline="\n")
    (p["site"] / "wp-content/mu-plugins/t2x-clone-sink.php").write_text(SINK_PLUGIN, encoding="utf-8", newline="\n")
    p["sink"].mkdir(parents=True, exist_ok=True)
    php_dir = Path(shutil.which(args.php) or args.php).parent
    ini = f"""extension_dir="{php_dir.as_posix()}/ext"
extension=curl
extension=gd
extension=mbstring
extension=mysqli
extension=openssl
extension=exif
extension=fileinfo
extension=intl
extension=sodium
extension=pdo_mysql
zend_extension=opcache
opcache.enable=1
opcache.enable_cli=1
opcache.memory_consumption=512
opcache.max_accelerated_files=60000
opcache.validate_timestamps=1
memory_limit=1536M
max_execution_time=300
"""
    (p["home"] / "php.ini").write_text(ini, encoding="utf-8", newline="\n")
    (p["home"] / "router.php").write_text(ROUTER, encoding="utf-8", newline="\n")
    state["port"] = args.port
    clone_save_state(p, state)
    return {"url": url}


ROUTER = r"""<?php
$path = parse_url( $_SERVER['REQUEST_URI'], PHP_URL_PATH );
$file = $_SERVER['DOCUMENT_ROOT'] . $path;
if ( '/' !== $path && is_file( $file ) && ! preg_match( '/\.php$/', $path ) ) { return false; }
if ( is_file( $file ) && preg_match( '/\.php$/', $path ) ) { chdir( dirname( $file ) ); require $file; return; }
if ( is_dir( $file ) && is_file( $file . '/index.php' ) ) { chdir( $file ); require $file . '/index.php'; return; }
$_SERVER['SCRIPT_NAME'] = '/index.php'; chdir( $_SERVER['DOCUMENT_ROOT'] ); require 'index.php';
"""


def cmd_serve(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    url = f"http://127.0.0.1:{state['port']}"
    refuse_unless_local(url)
    if not clone_port_open(state.get("db_port", 0)):
        start_mariadb(p, state)
    log = open(p["logs"] / "php.log", "ab")
    env = {**os.environ, "T2X_MAIL_SINK": str(p["sink"])}
    proc = subprocess.Popen([args.php, "-c", str(p["home"] / "php.ini"), "-S", f"127.0.0.1:{state['port']}", "-t", str(p["site"]), str(p["home"] / "router.php")],
                            stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=env, cwd=p["site"],
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS)
    state["php_pid"] = proc.pid
    clone_save_state(p, state)
    code = None
    for _ in range(10):
        try:
            with urllib.request.urlopen(urllib.request.Request(url + "/", headers={"User-Agent": "t2x"}), timeout=120) as resp:
                code = resp.status
                break
        except urllib.error.HTTPError as exc:
            code = exc.code
            break
        except OSError:
            time.sleep(3)
    return {"url": url, "home_status": code}


def clone_port_open(port: int) -> bool:
    import socket  # noqa: PLC0415

    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def cmd_check(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    base = ["-N", "-B", "envision_clone", "-e"]
    pre = state["prefix"]
    count = lambda sql: int(clone_sql(state, [*base, sql]).stdout.decode().strip() or 0)  # noqa: E731
    rows = {name: count(f"SELECT COUNT(*) FROM {pre}{name}") for name in ("users", "usermeta", "comments", "wc_orders", "wc_customer_lookup", "woocommerce_order_items", "mailpoet_subscribers", "wcboost_wishlist_items")}
    rows["order_addresses"] = count(f"SELECT COUNT(*) FROM {pre}wc_order_addresses")
    rows["order_posts"] = count(f"SELECT COUNT(*) FROM {pre}posts WHERE post_type LIKE 'shop\\_order%' OR post_type = 'metform-entry'")
    rows["billing_meta"] = count(f"SELECT COUNT(*) FROM {pre}postmeta WHERE meta_key LIKE '\\_billing\\_%' OR meta_key LIKE '\\_customer%'")
    options = clone_sql(state, [*base, f"SELECT option_value FROM {pre}options"]).stdout
    rows["live_keys_in_options"] = len(LIVE_KEY_RE.findall(options))
    meta = clone_sql(state, [*base, f"SELECT COUNT(*) FROM {pre}postmeta WHERE meta_value LIKE '%sk\\_live\\_%'"]).stdout.decode().strip()
    rows["live_keys_in_postmeta"] = int(meta or 0)
    rows["config_masked_values_left"] = (p["site"] / "wp-config.php").read_text(encoding="utf-8").count("***MASKED***")
    rows["products"] = count(f"SELECT COUNT(*) FROM {pre}posts WHERE post_type='product' AND post_status='publish'")
    rows["users"] = count(f"SELECT COUNT(*) FROM {pre}users WHERE user_email NOT LIKE '%@example.test'")
    rows["usermeta"] = count(f"SELECT COUNT(*) FROM {pre}usermeta m LEFT JOIN {pre}users u ON u.ID = m.user_id WHERE u.ID IS NULL OR u.user_email NOT LIKE '%@example.test'")
    clean = all(v == 0 for k, v in rows.items() if k != "products") and rows["products"] > 0
    return {"verdict": "PASS" if clean else "FAIL", **rows}


SEED_PHP = r"""<?php
$_SERVER['HTTP_HOST'] = '127.0.0.1'; define( 'WP_USE_THEMES', false ); require getcwd() . '/wp-load.php';
if ( 'local' !== wp_get_environment_type() ) { exit( 9 ); }
$out = array();
foreach ( array( array( 't2xclone', 'administrator' ), array( 't2xbuyer', 'customer' ) ) as $u ) {
	$id = username_exists( $u[0] ) ?: wp_insert_user( array( 'user_login' => $u[0], 'user_pass' => getenv( 'T2X_CLONE_PASS' ), 'user_email' => $u[0] . '@example.test', 'role' => $u[1] ) );
	$out[ $u[0] ] = (int) $id;
}
update_option( 'woocommerce_cod_settings', array( 'enabled' => 'yes', 'title' => 'Clone test payment', 'description' => '', 'instructions' => '', 'enable_for_methods' => array(), 'enable_for_virtual' => 'yes' ) );
update_option( 'woocommerce_bacs_settings', array( 'enabled' => 'no' ) );
update_option( 'admin_email', 't2x-admin@example.test' );
update_option( 'woocommerce_email_from_address', 'sales@envision-connect.com' );
echo wp_json_encode( $out );
"""


def cmd_seed(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    state.setdefault("test_pass", secrets.token_hex(10))
    clone_save_state(p, state)
    seed = p["home"] / "seed.php"
    seed.write_text(SEED_PHP, encoding="utf-8", newline="\n")
    done = subprocess.run([args.php, "-c", str(p["home"] / "php.ini"), str(seed)], cwd=p["site"], capture_output=True, stdin=subprocess.DEVNULL,
                          env={**os.environ, "T2X_CLONE_PASS": state["test_pass"]})
    last = done.stdout.decode("utf-8", "replace").strip().splitlines()[-1:] or ["{}"]
    return {"users": json.loads(last[0]), "rc": done.returncode}


def cmd_stop(args: argparse.Namespace, p: dict[str, Path]) -> dict:
    state = clone_load_state(p)
    stopped = []
    for key in ("php_pid", "db_pid"):
        pid = state.get(key)
        if pid:
            done = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
            stopped.append({key: done.returncode})
    return {"stopped": stopped}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["dump", "files", "db", "config", "serve", "seed", "check", "stop"])
    parser.add_argument("--home", default="E:/t2x-env/clone")
    parser.add_argument("--source", default="E:/t2x-env/full/envision")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--db-port", type=int, default=33307)
    parser.add_argument("--php", default="php")
    parser.add_argument("--url", help="any URL passed here must be localhost; refused otherwise")
    args = parser.parse_args()
    if args.url:
        refuse_unless_local(args.url)
    p = clone_paths(args)
    p["home"].mkdir(parents=True, exist_ok=True)
    handlers = {"dump": cmd_dump, "files": cmd_files, "db": cmd_db, "config": cmd_config, "serve": cmd_serve, "seed": cmd_seed, "check": cmd_check, "stop": cmd_stop}
    print(json.dumps({"action": args.action, **handlers[args.action](args, p)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
