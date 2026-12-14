"""Test helper: run PHP inside the localhost Envision clone and read its mail sink. Skips cleanly only when no clone exists.

The clone is built by scripts/t2x_envision/local_clone.py. Case scripts define their constants, then load WordPress through wp-load.php.
"""
from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

HOME = Path(os.environ.get("T2X_CLONE_HOME", "E:/t2x-env/clone"))
PHP = os.environ.get("T2X_PHP", shutil.which("php") or "php")
HOME_MU = HOME / "site" / "wp-content" / "mu-plugins"


def state() -> dict:
    path = HOME / "state.json"
    if not path.exists():
        pytest.skip("no local clone on this machine")
    return json.loads(path.read_text(encoding="utf-8"))


def clone_required() -> dict:
    info = state()
    with socket.socket() as probe:
        probe.settimeout(1)
        if probe.connect_ex(("127.0.0.1", info["db_port"])) != 0:
            pytest.fail("clone database is not running: python scripts/t2x_envision/local_clone.py serve")
    return info


def clone_php(body: str, *, defines: dict[str, str] | None = None, timeout: int = 120) -> dict:
    """Runs body after loading WordPress. The body must echo one JSON line last. Returns it, plus raw output on failure."""
    clone_required()
    head = "".join(f"define({json.dumps(k)}, {json.dumps(v)});\n" for k, v in (defines or {}).items())
    script = "<?php\n$_SERVER['HTTP_HOST'] = '127.0.0.1';\n" + head + "define('WP_USE_THEMES', false);\nrequire getcwd() . '/wp-load.php';\nif ('local' !== wp_get_environment_type()) { exit(9); }\n" + body
    with tempfile.NamedTemporaryFile("w", suffix=".php", delete=False, encoding="utf-8", newline="\n", dir=HOME) as handle:
        handle.write(script)
        name = handle.name
    try:
        env = {**os.environ, "T2X_MAIL_SINK": str(HOME / "mail-sink")}
        done = subprocess.run([PHP, "-c", str(HOME / "php.ini"), name], cwd=HOME / "site", capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    finally:
        os.unlink(name)
    out = done.stdout.decode("utf-8", "replace").strip()
    try:
        return json.loads(out.splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise AssertionError(f"php rc={done.returncode} output={out[-800:]} stderr={done.stderr.decode('utf-8', 'replace')[-800:]}") from exc


def clone_clear_orders() -> None:
    """Remove every test order and its traces, so a test leaves the clone as local_clone.py check requires it."""
    clone_php(r"""
foreach ( wc_get_orders( array( 'limit' => -1, 'type' => array( 'shop_order', 'shop_order_refund' ) ) ) as $o ) { $o->delete( true ); }
global $wpdb; $p = $wpdb->prefix;
foreach ( array( 'comments', 'commentmeta', 'wc_customer_lookup', 'wc_order_stats', 'wc_order_product_lookup', 'wc_order_tax_lookup', 'wc_order_addresses', 'wc_orders', 'wc_orders_meta', 'wc_order_operational_data', 'woocommerce_order_items', 'woocommerce_order_itemmeta' ) as $t ) { $wpdb->query( "TRUNCATE {$p}{$t}" ); }
$wpdb->query( "DELETE FROM {$p}posts WHERE post_type LIKE 'shop\\_order%'" );
$wpdb->query( "DELETE pm FROM {$p}postmeta pm LEFT JOIN {$p}posts x ON pm.post_id = x.ID WHERE x.ID IS NULL" );
$wpdb->query( "DELETE FROM {$p}postmeta WHERE meta_key LIKE '\\_billing\\_%' OR meta_key LIKE '\\_customer%'" );
echo "{}\n";
""")


def clone_install_mu(source: Path) -> Path:
    """Copy a mu-plugin from the worktree into the clone, so a test always runs the bytes under review."""
    target = HOME_MU / source.name
    shutil.copyfile(source, target)
    return target


class Stub:
    """Loopback endpoint with a programmable answer. Records every request body.

    With redirect set it behaves like Apps Script: POST /quote answers 302, the answer is read by GET /answer, and a POST there is a 400.
    "local" redirects to this stub's /answer. Any other value is sent as the Location as it stands.
    """

    def __init__(self, answer: tuple[int, str], redirect: str | None = None):
        self.answer = answer
        self.bodies: list[str] = []
        self.answer_gets = 0
        self.answer_posts = 0
        outer = self

        class StubAnswerHandler(BaseHTTPRequestHandler):
            def reply(self, code: int, text: str, location: str = "") -> None:
                data = text.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                if location:
                    self.send_header("Location", location)
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):  # noqa: N802
                sent = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8")
                if self.path == "/answer":
                    outer.answer_posts += 1
                    self.reply(400, "Bad Request")
                    return
                outer.bodies.append(sent)
                if redirect:
                    self.reply(302, "", outer.url.replace("/quote", "/answer") if redirect == "local" else redirect)
                    return
                self.reply(*(outer.answer(sent) if callable(outer.answer) else outer.answer))

            def do_GET(self):  # noqa: N802
                outer.answer_gets += 1
                self.reply(*outer.answer)

            def log_message(self, *args):  # noqa: D102
                return

        self.server = HTTPServer(("127.0.0.1", 0), StubAnswerHandler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/quote"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
