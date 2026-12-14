"""Meta replacement feeds must contain verified rows or retain the previous tab."""
import copy
import json
import sys
from pathlib import Path

import pytest

DYN = Path(__file__).resolve().parents[2] / "scripts/t2x_envision/launch48h/dynamic"
sys.path.insert(0, str(DYN))
import ads_engine as e


def cfg():
    return json.loads((DYN / "dyn_config.json").read_text(encoding="utf-8"))


def decision(**changes):
    page = dict(status="publish", name="Dell laptop", price="10", moq="2", stock=20,
                sku="SKU1", image="image", url="https://example.test/item", tags=[])
    page.update(changes)
    return {**e.decide(1, page, {}, {}, cfg()), "upi": "U1"}


def gate(monkeypatch, unreadable=0, empty=False, unit_inc=12.34):
    def check(ds, fetch, **_):
        for i, d in enumerate(ds):
            if not d["include"]:
                continue
            d["reasons"].append("copy only")
            d["live"] = not empty and i >= unreadable
            d["unit_inc"] = unit_inc
        return {"checked": sum(d["include"] for d in ds), "unreadable": unreadable}
    monkeypatch.setattr(e.price_gate, "live_price_gate", check)
    monkeypatch.setattr(e.price_gate, "make_fetcher", lambda: None)


@pytest.mark.parametrize("halted", [True, False])
def test_off_feed_and_originals_unchanged(monkeypatch, halted):
    gate(monkeypatch)
    ds = [decision()]
    before = copy.deepcopy(ds)
    rows, state, error = e.meta_feed_rows(ds, halted)
    assert not error and state == dict(mode="off", candidates=1, rows=1, unreadable=0)
    assert rows[0][3] == "out of stock" and rows[0][9] == "ads_off"
    assert rows[0][5] == "12.34 GBP" and ds == before


@pytest.mark.parametrize("changes", [dict(status="private"), dict(status="draft"),
    dict(name="German laptop"), dict(enquiry_only=True), dict(price=""), dict(price="0"),
    dict(price="-1"), dict(moq="0"), dict(image="")])
def test_non_public_candidates_excluded(monkeypatch, changes):
    gate(monkeypatch)
    d = decision(**changes)
    assert d["meta_candidate"] is False
    rows, state, error = e.meta_feed_rows([d], True)
    assert not rows and state["candidates"] == 0 and error


def test_live_feed_unchanged_and_no_extra_reads(monkeypatch):
    def fail(*args):
        pytest.fail("unexpected page read")
    monkeypatch.setattr(e.price_gate, "live_price_gate", fail)
    d = dict(decision(), live=True, unit_inc=12.34)
    rows, state, error = e.meta_feed_rows([d], False)
    assert rows == [e.meta_row(d)] and state["mode"] == "live" and not error
    assert e.meta_feed_rows([d], True, heartbeat_only=True)[0] == []


@pytest.mark.parametrize("n,bad,empty,held", [(10, 1, False, False), (9, 1, False, True),
                                                (1, 0, True, True), (0, 0, False, True)])
def test_unsafe_replacement_held(monkeypatch, n, bad, empty, held):
    gate(monkeypatch, bad, empty)
    rows, state, error = e.meta_feed_rows([decision() for _ in range(n)], True)
    assert (state["mode"] == "held") == held
    assert bool(error) == held and bool(rows) != held
    assert state["unreadable"] == bad


@pytest.mark.parametrize("empty,incomplete", [(False, False), (True, False), (False, True)])
def test_main_publishes_other_tabs_and_never_header_only_meta(monkeypatch, tmp_path, empty, incomplete):
    gate(monkeypatch, empty=empty)
    config = cfg()
    config["spreadsheet_id"] = "fake"
    monkeypatch.setattr(sys, "argv", ["ads_engine", "--execute"])
    monkeypatch.setattr(e, "HERE", tmp_path)
    monkeypatch.setattr(e, "load_cfg", lambda: config)
    monkeypatch.setattr(e.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(e, "sheets", lambda: object())
    monkeypatch.setattr(e, "read_perf_checked", lambda *a, **kw: ({}, None))
    monkeypatch.setattr(e.ledger_producer, "refresh", lambda *a: "")
    monkeypatch.setattr(e, "ad_list", lambda c: (None, set(), ""))
    monkeypatch.setattr(e, "universe", lambda *a: {1: "lane", **({2: "lane"} if incomplete else {})})
    monkeypatch.setattr(e, "latest_plan_rows", lambda *a: {})
    monkeypatch.setattr(e, "store_read", lambda *a: {1: {}})
    original = decision()
    monkeypatch.setattr(e, "decide", lambda *a: copy.deepcopy(original))
    monkeypatch.setattr(e.price_gate, "write_candidates", lambda *a: "")
    monkeypatch.setattr(e, "sync_tags", lambda *a: {})
    tabs_seen = []
    def publish(service, sid, tabs, *args, **kwargs):
        tabs_seen.extend(tabs)
        return [name for name, rows in tabs] + ["control_meta"], []
    monkeypatch.setattr(e, "publish_control", publish)
    held = empty or incomplete
    assert e.main() == 0
    assert [name for name, _ in tabs_seen] == (["google_control"] +
        ([] if held else ["meta_feed"]) + ["chatgpt_pages", "decisions"])
    assert all(len(rows) > 1 for name, rows in tabs_seen if name == "meta_feed")
    receipt = json.loads(next((tmp_path / "runs").glob("engine_*.json")).read_text())["receipt"]
    assert receipt["meta_feed"]["mode"] == ("held" if held else "off")
    assert bool(receipt["meta_feed"].get("held_reason")) == held
    assert receipt["errors"] == []


@pytest.mark.parametrize("count,held", [(97, True), (98, False), (100, False)])
def test_universe_coverage_boundary(monkeypatch, count, held):
    gate(monkeypatch)
    rows, state, reason = e.meta_feed_rows([decision() for _ in range(count)], True,
                                          expected_count=100)
    assert (state["mode"] == "held") == held
    assert bool(reason) == held
    assert bool(rows) != held


@pytest.mark.parametrize("count,held", [(97, True), (98, False), (100, False)])
def test_live_universe_coverage_boundary(count, held):
    decisions = [dict(decision(), live=True, unit_inc=12.34) for _ in range(count)]
    rows, state, reason = e.meta_feed_rows(decisions, False, expected_count=100)
    assert state["mode"] == ("held" if held else "live")
    assert reason == ("meta_feed held: decisions cover less than 98% of universe" if held else "")
    assert len(rows) == (0 if held else count)


def test_extra_fetch_deadline_counts_unreadable_and_holds(monkeypatch):
    clock = [0]
    calls = []
    monkeypatch.setattr(e.time, "monotonic", lambda: clock[0])

    def fetch(url):
        calls.append(url)
        clock[0] = e.META_FEED_READ_DEADLINE_SECONDS
        return "page"

    monkeypatch.setattr(e.price_gate, "make_fetcher", lambda: fetch)

    def check(ds, read, **_):
        unreadable = 0
        for d in ds:
            try:
                read(d["url"])
            except TimeoutError:
                unreadable += 1
                continue
            d.update(live=True, unit_inc=12.34)
        return {"unreadable": unreadable}

    monkeypatch.setattr(e.price_gate, "live_price_gate", check)
    rows, state, reason = e.meta_feed_rows([decision() for _ in range(10)], True)
    assert len(calls) == 1
    assert state["unreadable"] == 9 and state["mode"] == "held"
    assert not rows and reason


def test_fetch_deadline_raises_without_starting_request(monkeypatch):
    clock = [10]
    monkeypatch.setattr(e.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(e.price_gate, "make_fetcher", lambda: lambda url: "page")
    read = e.meta_feed_fetcher()
    clock[0] = 309
    assert read("url") == "page"
    clock[0] = 310
    with pytest.raises(TimeoutError):
        read("url")


def test_real_price_gate_counts_expired_reads_as_unreadable(monkeypatch):
    clock = [0]
    monkeypatch.setattr(e.time, "monotonic", lambda: clock[0])

    def factory():
        clock[0] = e.META_FEED_READ_DEADLINE_SECONDS
        return lambda url: pytest.fail("request started after deadline")

    monkeypatch.setattr(e.price_gate, "make_fetcher", factory)
    rows, state, reason = e.meta_feed_rows([decision() for _ in range(3)], True)
    assert state["unreadable"] == 3 and state["mode"] == "held"
    assert not rows and reason


@pytest.mark.parametrize("halted", [False, True])
def test_meta_text_has_only_product_name_and_no_commercial_terms(monkeypatch, halted):
    gate(monkeypatch, unit_inc=100.33)
    d = dict(decision(name="Orchid Quasar Router", price="83.61", moq="47", stock=141),
             include=True, live=True, unit_inc=100.33)
    rows, state, error = e.meta_feed_rows([d], halted)
    assert not error and state["mode"] == ("off" if halted else "live")
    row = rows[0]
    # Distinct name and numbers make these negative controls catch leaked terms.
    for text in [row[2], *row[9:12]]:
        for forbidden in ("47", "83.61", "100.33", "3,929.67", "\u00a3", "ex vat", "min ", "moq", "delivery", "trade lot"):
            assert forbidden not in text.lower()
    assert row[2] == "Orchid Quasar Router."
    assert row[11] == "" and len(row) == 12
    assert row[5] == "100.33 GBP"  # structured price remains
    assert row[9] == ("ads_off" if halted else "ads_on")


@pytest.mark.parametrize("stock,availability", [(None, "out of stock"), (0, "out of stock"),
                                                 (46, "out of stock"), (47, "in stock"), (141, "in stock")])
def test_unhalt_restores_live_stock_availability(monkeypatch, stock, availability):
    gate(monkeypatch)
    d = dict(decision(moq="47", stock=stock), include=True, live=True, unit_inc=12.34)
    before = copy.deepcopy(d)
    halted, _, error = e.meta_feed_rows([d], True)
    assert not error and halted[0][3] == "out of stock" and halted[0][9] == "ads_off"
    live, state, error = e.meta_feed_rows([d], False)
    assert not error and state["mode"] == "live"
    assert live[0][3] == availability and live[0][9] == "ads_on"
    assert d == before


@pytest.mark.parametrize("readable,held", [(89, True), (90, False), (0, True)])
def test_live_feed_held_when_over_ten_percent_unreadable(monkeypatch, readable, held):
    gate(monkeypatch)
    ds = [dict(decision(), live=i < readable, unit_inc=12.34) for i in range(100)]
    rows, state, reason = e.meta_feed_rows(ds, False, expected_count=100,
                                           live_read={"checked": 100, "unreadable": 100 - readable})
    assert (state["mode"] == "held") == held
    assert bool(reason) == held and bool(rows) != held
    assert state["unreadable"] == (100 - readable if held else 0)


def test_main_passes_its_page_read_counts_to_the_meta_hold(monkeypatch, tmp_path):
    seen = {}

    def spy(decisions, halted, heartbeat_only=False, expected_count=None, live_read=None):
        seen.update(live_read or {})
        return [], {"mode": "held"}, "held"

    gate(monkeypatch, unreadable=1)
    config = cfg()
    config["spreadsheet_id"] = "fake"
    monkeypatch.setattr(sys, "argv", ["ads_engine"])
    monkeypatch.setattr(e, "HERE", tmp_path)
    monkeypatch.setattr(e, "load_cfg", lambda: config)
    monkeypatch.setattr(e.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(e, "sheets", lambda: object())
    monkeypatch.setattr(e, "read_perf_checked", lambda *a, **kw: ({}, None))
    monkeypatch.setattr(e, "ad_list", lambda c: (None, set(), ""))
    monkeypatch.setattr(e, "universe", lambda *a: {1: "lane"})
    monkeypatch.setattr(e, "latest_plan_rows", lambda *a: {})
    monkeypatch.setattr(e, "store_read", lambda *a: {1: {}})
    original = dict(decision(), include=True)
    monkeypatch.setattr(e, "decide", lambda *a: copy.deepcopy(original))
    monkeypatch.setattr(e.price_gate, "write_candidates", lambda *a: "")
    monkeypatch.setattr(e, "sync_tags", lambda *a: {})
    monkeypatch.setattr(e, "meta_feed_rows", spy)
    assert e.main() == 0
    assert seen == {"checked": 1, "unreadable": 1}
