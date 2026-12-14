"""Behaviour tests for scripts/t2x_envision/local_clone.py safety rules. Pure: no database, no network."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "scripts" / "t2x_envision" / "local_clone.py"
sys.path.insert(0, str(TOOL.parent))
import local_clone  # noqa: E402


@pytest.mark.parametrize("url", ["https://envision-connect.com", "http://192.168.1.2:8090", "https://shop.exsel.ai/", "http://127.0.0.1.evil.test/"])
def test_refuses_every_non_local_target(url):
    with pytest.raises(SystemExit, match="refused"):
        local_clone.refuse_unless_local(url)


@pytest.mark.parametrize("url", ["http://127.0.0.1:8090", "http://localhost:8090/x"])
def test_allows_only_loopback(url):
    assert local_clone.refuse_unless_local(url) is None


def test_cli_refuses_a_live_url_before_doing_anything(tmp_path):
    done = subprocess.run([sys.executable, str(TOOL), "check", "--home", str(tmp_path / "h"), "--url", "https://envision-connect.com"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert done.returncode != 0 and "refused" in (done.stdout + done.stderr)
    assert not (tmp_path / "h").exists()


@pytest.mark.parametrize("table", ["users", "usermeta", "wc_orders", "wc_order_addresses", "wc_customer_lookup", "woocommerce_order_items", "woocommerce_payment_tokens", "woocommerce_api_keys", "mailpoet_subscribers", "comments"])
def test_customer_tables_never_carry_rows(table):
    assert table in local_clone.NO_ROWS


@pytest.mark.parametrize("name,hit", [
    ("woocommerce_stripe_settings", True), ("woocommerce_stripe_api_settings", True), ("wp_mail_smtp", True), ("woocommerce_ppcp-settings", True),
    ("woocommerce_woocommerce_payments_settings", True), ("some_api_key", True), ("wc_oauth_token", True), ("blogname", False), ("woocommerce_currency", False),
])
def test_secret_option_pattern(name, hit):
    assert bool(local_clone.SECRET_OPTION.search(name)) is hit


def test_scrub_removes_orders_and_points_home_at_localhost():
    sql = local_clone.scrub_sql("wp_").replace("__PORT__", "8090")
    assert "shop\\_order%" in sql and "metform-entry" in sql and "http://127.0.0.1:8090" in sql
    assert "envision-connect" not in sql


def test_live_key_pattern_catches_stripe_keys_and_not_test_keys():
    assert local_clone.LIVE_KEY_RE.search(b"x sk_" + b"live_abcdefgh y")
    assert not local_clone.LIVE_KEY_RE.search(b"x sk_" + b"test_abcdefgh y")


def test_sink_plugin_refuses_outbound_and_sends_no_mail():
    assert "pre_wp_mail" in local_clone.SINK_PLUGIN and "pre_http_request" in local_clone.SINK_PLUGIN and "t2x_clone_offline" in local_clone.SINK_PLUGIN
    assert "return true;" in local_clone.SINK_PLUGIN


def test_payment_plugins_stay_off_in_the_clone():
    for plugin in ("woocommerce-payments/woocommerce-payments.php", "woocommerce-paypal-payments/woocommerce-paypal-payments.php", "wp-mail-smtp/wp_mail_smtp.php"):
        assert plugin in local_clone.DISABLE_PLUGINS


def test_client_args_turn_tls_off_and_hold_no_password():
    args = local_clone.clone_client_args({"db_port": 1, "db_root": "pw-secret-value"})
    assert "--skip-ssl" in args
    assert not any("pw-secret-value" in a or a.startswith("--password") for a in args)


def test_a_failed_client_call_shows_neither_command_nor_password(monkeypatch):
    class Done:
        returncode = 1
        stderr = b"ERROR 1045 Access denied, password pw-secret-value"
        stdout = b""

    seen = {}

    def fake_run(cmd, **kwargs):
        seen.update(cmd=cmd, env=kwargs.get("env"))
        return Done()

    monkeypatch.setattr(local_clone.subprocess, "run", fake_run)
    with pytest.raises(SystemExit) as caught:
        local_clone.clone_sql({"db_port": 1, "db_root": "pw-secret-value"}, ["-e", "select 1"])
    assert "pw-secret-value" not in str(caught.value) and "mariadb.exe" not in str(caught.value)
    assert not any("pw-secret-value" in part for part in seen["cmd"]) and seen["env"]["MYSQL_PWD"] == "pw-secret-value"


def test_the_running_clone_check_passes_and_prints_no_password():
    state_path = Path("E:/t2x-env/clone/state.json")
    if not state_path.exists():
        pytest.skip("no local clone on this machine")
    secret = __import__("json").loads(state_path.read_text(encoding="utf-8"))["db_root"]
    done = subprocess.run([sys.executable, str(TOOL), "check"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    assert secret not in done.stdout + done.stderr
    assert '"verdict": "PASS"' in done.stdout, done.stdout[-300:]
