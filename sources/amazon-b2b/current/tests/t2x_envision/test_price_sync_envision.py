"""woo_price_sync_loop.py Envision extensions: the planner's every branch, and the write gate. Pure, no network."""
from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("woo_price_sync_loop", REPO / "roadmap" / "phase3" / "woo_price_sync_loop.py")
loop = importlib.util.module_from_spec(SPEC)
sys.modules["woo_price_sync_loop"] = loop
SPEC.loader.exec_module(loop)

EAN = "5901234123457"
KEY = loop.ean_key(EAN)
TODAY = "2026-11-05"


def rec(price="120.00", country="UK", ean=EAN, viability="not_promotable"):
    return {"country": country, "ean": ean, "recommended_price_single": price, "viability_status": viability}


def plan(rows, live=Decimal("100.00"), age=3, catalog=None):
    catalog = {KEY: 77} if catalog is None else catalog
    return loop.plan_envision(rows, catalog, {77: live} if live is not None else {}, {KEY: age} if age is not None else {})


def test_a_failed_run_prints_the_error_type_only(monkeypatch, capsys):
    def boom(_args):
        raise RuntimeError("postgresql://user:hunter2@host/db")

    monkeypatch.setattr(loop, "run_envision", boom)
    assert loop.main(["--store", loop.ENVISION_STORE]) == 1
    assert "hunter2" not in capsys.readouterr().out


def test_vat_inclusive_engine_price_becomes_ex_vat():
    assert loop.envision_price(Decimal("120.00")) == Decimal("100.00")
    assert loop.envision_price(Decimal("99.99")) == Decimal("83.33")


@pytest.mark.parametrize("price,live,age,kind", [
    (Decimal("110"), Decimal("100"), 3, "write"),
    (Decimal("125"), Decimal("100"), 3, "write"),
    (Decimal("125.01"), Decimal("100"), 3, "hold"),
    (Decimal("74.99"), Decimal("100"), 3, "hold"),
    (Decimal("75"), Decimal("100"), 3, "write"),
    (Decimal("100.01"), Decimal("100"), 3, "unchanged"),
    (Decimal("100"), None, 3, "no_live_price"),
    (Decimal("100"), Decimal("0"), 3, "no_live_price"),
    (Decimal("110"), Decimal("100"), 14, "write"),
    (Decimal("110"), Decimal("100"), 15, "stale_offer"),
    (Decimal("110"), Decimal("100"), None, "no_fresh_offer"),
])
def test_every_row_lands_in_exactly_one_bucket(price, live, age, kind):
    assert loop.classify_envision_row(price, live, age) == kind


def test_a_write_row_carries_only_the_ex_vat_price():
    out = plan([rec("132.00")])
    assert out["counts"]["write"] == 1
    assert out["buckets"]["write"][0]["regular_price"] == "110.00" and out["buckets"]["write"][0]["id"] == 77


def test_delta_only_second_run_writes_nothing():
    first = plan([rec("132.00")])
    new_live = Decimal(first["buckets"]["write"][0]["regular_price"])
    second = plan([rec("132.00")], live=new_live)
    assert second["counts"]["write"] == 0 and second["counts"]["unchanged"] == 1


@pytest.mark.parametrize("row,reason", [
    (rec(country="DE"), "other_country"), (rec(viability="not_viable"), "not_viable"), (rec(price=""), "no_price_or_ean"), (rec(ean=""), "no_price_or_ean"),
    (rec(ean="4006381333931"), "not_in_store"),
])
def test_rows_that_never_reach_the_store(row, reason):
    out = plan([row])
    assert out["skipped"] == {reason: 1} and sum(out["counts"].values()) == 0


def test_two_rows_for_one_product_write_once():
    out = plan([rec("132.00"), rec("133.00")])
    assert out["counts"]["write"] == 1 and out["skipped"] == {"duplicate_product": 1}


def good_ack(digest):
    return {"date": TODAY, "founder_request": loop.FOUNDER_REQUEST, "store": loop.ENVISION_STORE, "dryrun_hash": digest, "hold_rule": loop.HOLD_RULE}


def test_a_complete_same_day_ack_passes():
    assert loop.ack_problems(good_ack("abc"), TODAY, "abc") == []


@pytest.mark.parametrize("field,value", [("date", "2026-11-04"), ("founder_request", "other"), ("store", "UK_fairfields"), ("dryrun_hash", "other"), ("hold_rule", "")])
def test_every_ack_field_is_required(field, value):
    ack = {**good_ack("abc"), field: value}
    assert loop.ack_problems(ack, TODAY, "abc")


def test_empty_ack_lists_all_five_problems():
    assert len(loop.ack_problems({}, TODAY, "abc")) == 5


def test_hash_ignores_row_order_and_changes_with_a_price():
    a = plan([rec("132.00")])
    assert loop.envision_plan_hash(a) == loop.envision_plan_hash(plan([rec("132.00")]))
    assert loop.envision_plan_hash(a) != loop.envision_plan_hash(plan([rec("130.00")]))


def test_execute_without_store_stays_blocked(capsys):
    assert loop.main(["--execute"]) == 2
    assert loop.BLOCK_MSG in capsys.readouterr().out


def test_execute_with_store_and_no_ack_refuses_and_writes_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(loop, "load_env_local", lambda: None)
    monkeypatch.setattr(loop, "woo_session", lambda: (None, "x"))
    monkeypatch.setattr(loop, "read_recommendation_tab", lambda: [rec("132.00")])
    monkeypatch.setattr(loop, "envision_catalog", lambda: {KEY: 77})
    monkeypatch.setattr(loop, "fetch_live_prices", lambda s, a: {77: Decimal("100")})
    monkeypatch.setattr(loop, "fresh_offer_ages", lambda: {KEY: 2})
    monkeypatch.setattr(loop, "REPORT_DIR", tmp_path)
    calls = []
    monkeypatch.setattr(loop, "write_envision", lambda *a: calls.append(a) or [])
    assert loop.main(["--store", loop.ENVISION_STORE, "--execute"]) == 2
    assert not calls
    assert json.loads(capsys.readouterr().out)["refused"]


def test_execute_with_a_good_ack_writes_only_write_rows_and_honours_limit(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(loop, "load_env_local", lambda: None)
    monkeypatch.setattr(loop, "woo_session", lambda: (None, "x"))
    monkeypatch.setattr(loop, "read_recommendation_tab", lambda: [rec("132.00"), rec("400.00", ean="4006381333931")])
    other = loop.ean_key("4006381333931")
    monkeypatch.setattr(loop, "envision_catalog", lambda: {KEY: 77, other: 78})
    monkeypatch.setattr(loop, "fetch_live_prices", lambda s, a: {77: Decimal("100"), 78: Decimal("100")})
    monkeypatch.setattr(loop, "fresh_offer_ages", lambda: {KEY: 2, other: 2})
    monkeypatch.setattr(loop, "REPORT_DIR", tmp_path)
    written = []
    monkeypatch.setattr(loop, "write_envision", lambda s, a, rows: written.extend(rows) or [])
    digest = loop.envision_plan_hash(loop.plan_envision([rec("132.00"), rec("400.00", ean="4006381333931")], {KEY: 77, other: 78}, {77: Decimal("100"), 78: Decimal("100")}, {KEY: 2, other: 2}))
    ack = tmp_path / "ack.json"
    ack.write_text(json.dumps({**good_ack(digest), "date": loop.datetime.now(loop.timezone.utc).strftime("%Y-%m-%d")}), encoding="utf-8")
    assert loop.main(["--store", loop.ENVISION_STORE, "--execute", "--ack", str(ack)]) == 0
    assert [r["id"] for r in written] == [77]
    out = json.loads(capsys.readouterr().out)
    assert out["counts"]["hold"] == 1 and out["written"] == 1


def test_write_sends_price_only():
    class Fake:
        def __init__(self):
            self.payloads = []

        def post(self, url, json, timeout):  # noqa: A002
            self.payloads.append(json)
            return type("R", (), {"raise_for_status": lambda s: None})()

        def get(self, url, params, timeout):
            return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: [{"id": 77, "regular_price": "110.00"}]})()

    fake = Fake()
    assert loop.write_envision(fake, "x", [{"id": 77, "regular_price": "110.00"}]) == []
    assert fake.payloads == [{"update": [{"id": 77, "regular_price": "110.00"}]}]


def test_read_back_mismatch_is_reported():
    class Fake:
        def post(self, url, json, timeout):  # noqa: A002
            return type("R", (), {"raise_for_status": lambda s: None})()

        def get(self, url, params, timeout):
            return type("R", (), {"raise_for_status": lambda s: None, "json": lambda s: [{"id": 77, "regular_price": "99.00"}]})()

    assert loop.write_envision(Fake(), "x", [{"id": 77, "regular_price": "110.00"}]) == [77]
