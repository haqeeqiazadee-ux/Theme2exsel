"""Offline checks of the Envision assistant operating scripts in scripts/t2x_envision/assistant_ops.

These scripts act on the live store and browser, so nothing here runs them. The tests read their source and pin the
safety properties a reviewer relies on: they compile, they never switch TLS checking off, the browser checker closes
only the tab it opened, the switches accept only their documented values, and the privacy publisher reports success
only when the read-back matches. No network, no store, no browser.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

OPS = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "assistant_ops"
EXPECTED = sorted([
    "cdp_check.py", "live_api.py", "live_media.py", "privacy_build.py", "privacy_diff.py", "privacy_publish.py",
    "privacy_read.py", "probe_headers.py", "probe_other_host.py", "probe_pages.py", "probe_privacy.py",
    "probe_privacy_after.py", "probe_search.py", "set_mode.py", "set_voice.py",
])
SECRET = re.compile(r"pk-lf-|sk-lf-|lsv2_[a-z]{2}_|sk-let-|gsk_[A-Za-z0-9]{16}|(?:postgres(?:ql)?|rediss?)://[^\s\"']*:[^\s\"']*@")


def source(name: str) -> str:
    return (OPS / name).read_text(encoding="utf-8")


def test_the_folder_holds_exactly_the_fifteen_scripts():
    assert sorted(p.name for p in OPS.glob("*.py")) == EXPECTED


@pytest.mark.parametrize("name", EXPECTED)
def test_each_script_parses_and_has_a_docstring(name):
    tree = ast.parse(source(name), filename=name)
    assert ast.get_docstring(tree), f"{name} has no module docstring"


@pytest.mark.parametrize("name", EXPECTED)
def test_no_script_switches_tls_checking_off_or_embeds_a_secret(name):
    text = source(name)
    assert "verify=False" not in text and "CERT_NONE" not in text
    assert not SECRET.search(text)


def test_the_browser_checker_closes_only_the_tab_it_opened():
    text = source("cdp_check.py")
    assert "Target.getTargets" not in text, "it must not enumerate other tabs"
    closes = [m.start() for m in re.finditer(r"Target\.closeTarget", text)]
    assert len(closes) == 1
    assert text.rfind("finally:") != -1 and closes[0] > text.rfind("finally:")
    assert re.search(r'cmd\("Target\.closeTarget", \{"targetId": tid\}\)', text)
    assert text.count('cmd("Target.createTarget"') == 1


def test_the_browser_checker_never_evaluates_script_in_the_page():
    assert not re.search(r'cmd\(\s*"Runtime\.', source("cdp_check.py"))


@pytest.mark.parametrize("name, variable, allowed", [
    ("set_mode.py", "mode", ("off", "staff", "on", "read")),
    ("set_voice.py", "value", ("on", "off", "read")),
])
def test_a_switch_accepts_only_its_documented_values_and_read_changes_nothing(name, variable, allowed):
    text = source(name)
    m = re.search(rf"if {variable} not in \(([^)]*)\):\s*\n\s*raise SystemExit", text)
    assert m, f"{name} does not refuse unknown values"
    assert tuple(ast.literal_eval("(" + m.group(1) + ",)")) == allowed
    assert re.search(rf'if {variable} != "read":', text), "the read mode must skip the update"
    assert text.index("wp option update") > text.index(f'if {variable} != "read":')


def test_the_privacy_publisher_refuses_a_changed_page_backs_up_and_reports_success_only_on_a_matching_read_back():
    text = source("privacy_publish.py")
    assert "live_sha_matches_source" in text and "backup_written" in text
    guard = text.index("if ( ! $out['live_sha_matches_source']")
    backup = text.index("$out['backup_written'] =")
    update = text.index("wp_update_post(")
    assert guard < backup < update, "refuse first, back up second, update last"
    assert "$out['applied'] = ! is_wp_error( $r ) && $out['readback_sha_matches_new'];" in text
    assert re.search(r'if mode not in \("dry", "apply"\):', text)
    # Every cache purge sits behind the verified success: the per-page purge in PHP and the full purge in Python.
    purges = re.findall(r"^.*litespeed[-_]purge.*$", text, re.M)
    assert len(purges) == 2
    assert "if ( $out['applied'] ) { do_action( 'litespeed_purge_post', $id ); }" in text
    assert re.search(r'if mode == "apply" and out\.get\("applied"\):\n\s+out\["purge"\] = .*litespeed-purge all', text)


def test_the_api_checks_send_the_cross_site_and_missing_session_cases():
    for name, route in (("live_api.py", "/cards"), ("live_media.py", "/media")):
        text = source(name)
        assert f'BASE + "{route}"' in text
        assert '"Origin": "https://evil.example"' in text
        assert 'out["no_session"]' in text and 'out["cross_site"]' in text
