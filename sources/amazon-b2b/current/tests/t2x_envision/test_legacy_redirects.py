"""envision-legacy-redirects.php: 301 only when the legacy product is non-public AND the survivor is a published product."""
import json
import pathlib
import shutil
import subprocess

import pytest

PLUGIN = pathlib.Path(__file__).resolve().parents[2] / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-legacy-redirects.php"
HARNESS = pathlib.Path(__file__).with_name("legacy_redirects_harness.php")
PHP = shutil.which("php") or r"C:\Users\PC\AppData\Local\Microsoft\WinGet\Packages\PHP.PHP.8.3_Microsoft.Winget.Source_8wekyb3d8bbwe\php.exe"


@pytest.fixture(scope="module")
def out():
    if not pathlib.Path(PHP).exists() and not shutil.which("php"):
        pytest.skip("php not installed")
    lint = subprocess.run([PHP, "-l", str(PLUGIN)], capture_output=True, text=True)
    assert lint.returncode == 0, lint.stdout + lint.stderr
    r = subprocess.run([PHP, str(HARNESS), str(PLUGIN)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(r.stdout)


def test_positive_by_slug_and_by_id_is_a_301_to_the_survivor_permalink(out):
    assert out["positive_slug"] == "REDIRECT 301 https://envision-connect.com/product/new-a/"
    assert out["positive_id"] == "REDIRECT 301 https://envision-connect.com/product/new-a/"
    assert out["head_ok"] == out["positive_slug"]


def test_negative_control_private_survivor_gives_no_redirect(out):
    assert out["negative_private_survivor"] == "none"
    assert out["negative_missing_survivor"] == "none"
    assert out["negative_survivor_not_a_product"] == "none"


def test_a_live_legacy_page_is_never_redirected(out):
    assert out["negative_legacy_is_live"] == "none"
    assert out["negative_unknown_legacy"] == "none"


def test_only_front_end_404_get_or_head(out):
    for k in ("negative_not_404", "negative_admin", "negative_post_method", "negative_no_query_var", "negative_not_in_map"):
        assert out[k] == "none", k


def test_loop_and_chain_guard(out):
    for k in ("negative_self_loop", "negative_chain", "negative_survivor_is_legacy_key"):
        assert out[k] == "none", k


def test_malformed_data_never_redirects_and_no_stored_url_is_followed(out):
    for k in ("negative_malformed_option_string", "negative_malformed_value_url", "negative_empty_map", "negative_value_float",
              "negative_value_true", "negative_value_zero", "negative_value_negative", "negative_value_mixed_string",
              "negative_value_leading_zero", "negative_value_spaced"):
        assert out[k] == "none", k


def test_a_canonical_numeric_string_survivor_id_still_redirects(out):
    assert out["positive_numeric_string_value"] == "REDIRECT 301 https://envision-connect.com/product/new-a/"
