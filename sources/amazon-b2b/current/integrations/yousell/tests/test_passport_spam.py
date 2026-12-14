"""Regression tests for the yousell.online free passport spam relay (2026-11-14).

Bots posted crypto and casino lures in the name field with a stranger's email address; the worker then mailed the
lure to that stranger and told the shop "Free passport needs a person". These pin the three layers of the fix:
the form validators (yousell-e5.php), the worker's drop of anything that came round the form, and that free-passport
emails never echo the typed name. Run: python -m pytest -q integrations/yousell/tests/test_passport_spam.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts" / "oneshot"))
MU = REPO / "integrations" / "yousell" / "mu-plugins" / "yousell-e5.php"

LURE = "* * * \U0001f381 Tired of burning your money? Claim free crypto at evil.xyz"
GOOD_NAMES = ["Jane Smith", "O'Neil", "O’Connor", "José-María", "Łukasz", "Yussif Sungu Mohamid", "J. R. Smith"]
BAD_NAMES = [LURE, "Jane http://x", "A1", "", "a" * 61, "Claim crypto at evil.xyz", "<b>x</b>"]
GOOD_PRODUCTS = ["B0CHX1W1XY", "b0chx1w1xy", "5012345678900", "12345678", "012345678905", "12345678901234",
                 "https://www.amazon.co.uk/dp/B0CHX1W1XY", "https://www.amazon.co.uk/Some-Thing/dp/B0CHX1W1XY?ref=x",
                 "https://amazon.co.uk/gp/product/B0CHX1W1XY", "http://amazon.com/product/B0CHX1W1XY/"]
BAD_PRODUCTS = ["cmbzz0", "5syvuj", "ABCDEFGHIJ", "1234567890", "https://evil.example/dp/B0CHX1W1XY",
                "https://www.amazon.co.uk/dp/B0CHX1W1XYZ", "", "B0CHX1W1XY " + LURE]

PHP_LOADER = """<?php
define( 'ABSPATH', __DIR__ );
function add_action() {}
function add_filter() {}
require $argv[1];
$in  = json_decode( file_get_contents( $argv[2] ), true );
$out = array( 'name' => array(), 'product' => array() );
foreach ( $in['name'] as $v ) { $out['name'][] = ys_passport_name_ok( $v ); }
foreach ( $in['product'] as $v ) { $out['product'][] = ys_passport_product_ok( $v ); }
echo json_encode( $out );
"""


def _php_verdicts(tmp_path: Path, names: list[str], products: list[str]) -> dict:
    php = shutil.which("php")
    if not php:
        pytest.skip("php not on PATH")
    loader = tmp_path / "loader.php"
    loader.write_text(PHP_LOADER, encoding="utf-8")
    data = tmp_path / "in.json"
    data.write_text(json.dumps({"name": names, "product": products}), encoding="utf-8")
    run = subprocess.run([php, str(loader), str(MU), str(data)], capture_output=True, check=True)
    return json.loads(run.stdout.decode("utf-8"))


def test_form_validators(tmp_path):
    v = _php_verdicts(tmp_path, GOOD_NAMES + BAD_NAMES, GOOD_PRODUCTS + BAD_PRODUCTS)
    assert v["name"] == [True] * len(GOOD_NAMES) + [False] * len(BAD_NAMES)
    assert v["product"] == [True] * len(GOOD_PRODUCTS) + [False] * len(BAD_PRODUCTS)


def test_every_accepted_product_is_readable_by_the_worker():
    import yousell_e5_inputs as I
    for p in GOOD_PRODUCTS:
        assert I.product_id(p), p


@pytest.fixture()
def worker(monkeypatch):
    try:
        import yousell_e5_fulfil as F
    except Exception as exc:  # Windows-only worker (msvcrt, SSH helpers)
        pytest.skip(f"worker not importable here: {exc}")
    calls: list[dict] = []

    def bridge(_c, _sftp, payload):
        calls.append(payload)
        return {"mode": payload["mode"], "ok": True}

    monkeypatch.setattr(F, "bridge", bridge)
    return F, calls


ARGS = types.SimpleNamespace(dry_run=False, to="")


@pytest.mark.parametrize("req", [
    {"id": "a", "name": LURE, "email": "victim@example.com", "product": "cmbzz0", "buy": "rdncaw", "market": "Amazon UK"},
    {"id": "b", "name": "Jane", "email": "victim@example.com", "product": "B0CHX1W1XY", "buy": "", "market": "eBay"},
    {"id": "c", "name": "Jane", "email": "victim@example.com", "product": "B0CHX1W1XY", "buy": "", "market": ""},
])
def test_requests_from_round_the_form_are_dropped_without_mail(worker, req):
    F, calls = worker
    assert F.process_request(None, None, "", req, ARGS) == "dropped: not from the form"
    assert [c["mode"] for c in calls] == ["request_claim", "request_spam"]
    assert not any("html" in k for c in calls for k in c)


def test_failure_mail_never_echoes_the_typed_name(worker, monkeypatch):
    F, calls = worker

    def boom(*_a, **_k):
        raise RuntimeError("keepa down")

    monkeypatch.setattr(F.RP, "run", boom)
    req = {"id": "d", "name": LURE, "email": "x@example.com", "product": "B0CHX1W1XY", "buy": "", "market": "Amazon UK"}
    F.process_request(None, None, "", req, ARGS)
    hold = [c for c in calls if c["mode"] == "request_hold"]
    assert hold and "Hi there," in hold[0]["customer_html"]
    assert "crypto" not in json.dumps(calls)
