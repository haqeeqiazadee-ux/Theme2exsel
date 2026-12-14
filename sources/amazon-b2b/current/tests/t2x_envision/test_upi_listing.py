"""UPI identity on the ads engine: a listing's product is its UPI, and a registry problem never changes which ads run."""
import sys
from contextlib import nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "scripts" / "cloud", ROOT / "scripts" / "t2x_envision" / "launch48h" / "dynamic"):
    sys.path.insert(0, str(p))

import ads_engine  # noqa: E402
import pytest
import upi_consumer  # noqa: E402
import upi_listing  # noqa: E402


def fake_registry(monkeypatch, answers, links):
    def resolve_many(_conn, items):
        out = []
        for kind, value, _scope in items:
            if not value:
                out.append(upi_consumer.UpiResult(None, "INVALID", ()))
            else:
                key, status = answers.get((kind, value), (None, "UNKNOWN"))
                out.append(upi_consumer.UpiResult(key, status, ()))
        return out

    class Cursor:
        def __init__(self, keys):
            self.rows = [(k, links[k]) for k in keys if k in links]

        def fetchall(self):
            return self.rows

    monkeypatch.setattr(upi_consumer, "resolve_many", resolve_many)
    monkeypatch.setattr(upi_consumer, "as_runtime", lambda _c: nullcontext())
    monkeypatch.setattr(upi_consumer, "_execute", lambda _c, _sql, params: Cursor(params[0]))


def test_universal_id_first_then_gtin_and_only_a_linked_resolved_key_gets_a_upi(monkeypatch):
    fake_registry(monkeypatch, {("universal_id", "U1"): (1, "RESOLVED"), ("gtin", "08809446653113"): (2, "RESOLVED"),
                                ("universal_id", "U3"): (None, "CONFLICT"), ("universal_id", "U5"): (9, "RESOLVED")},
                  {1: "GTIN-00000000000001", 2: "GTIN-08809446653113"})
    got = upi_listing.listing_upis(object(), {
        10: {"exsel_universal_id": "U1"},
        20: {"envision_gtin14": "0880-9446653113"},
        30: {"exsel_universal_id": "U3", "envision_gtin14": "08809446653113"},   # a conflict is not papered over by the GTIN
        40: {},
        50: {"exsel_universal_id": "U5"},
    })
    assert got == {10: ("GTIN-00000000000001", "RESOLVED"), 20: ("GTIN-08809446653113", "RESOLVED"),
                   30: ("", "CONFLICT"), 40: ("", "INVALID"), 50: ("", "NO_UPI")}


def test_an_unreachable_registry_leaves_every_decision_as_it_was(monkeypatch):
    def down(*_a, **_k):
        raise RuntimeError("postgresql://user:secret@host/db")

    monkeypatch.setattr(upi_consumer, "crm_connect", down)
    decisions = [{"store_id": 1, "include": True, "reasons": []}]
    state = ads_engine.attach_upi(decisions, {1: {}})
    assert state == {"error": "RuntimeError", "resolved": 0, "unresolved": 1}
    assert decisions == [{"store_id": 1, "include": True, "reasons": [], "upi": ""}]


def test_a_large_universe_is_resolved_in_chunks(monkeypatch):
    sizes = []
    monkeypatch.setattr(upi_consumer, "crm_connect", lambda **_k: type("C", (), {"close": lambda self: None, "execute": lambda self, *a: None})())
    import upi_listing

    monkeypatch.setattr(upi_listing, "listing_upis", lambda conn, metas, store: sizes.append(len(metas)) or {i: (f"U{i}", "RESOLVED") for i in metas})
    decisions = [{"store_id": i} for i in range(1, 251)]
    state = ads_engine.attach_upi(decisions, {i: {} for i in range(1, 251)})
    assert sizes == [100, 100, 50] and state == {"resolved": 250, "unresolved": 0} and decisions[-1]["upi"] == "U250"


def test_a_slow_registry_stops_at_the_budget_and_resolves_nothing(monkeypatch):
    monkeypatch.setattr(upi_consumer, "crm_connect", lambda **_k: type("C", (), {"close": lambda self: None, "execute": lambda self, *a: None})())
    monkeypatch.setattr(ads_engine, "UPI_BUDGET_S", -1.0)
    decisions = [{"store_id": 1}]
    assert ads_engine.attach_upi(decisions, {1: {}})["error"] == "TimeoutError" and decisions[0]["upi"] == ""


@pytest.mark.parametrize("halted", [False, True])
def test_a_product_with_no_upi_stays_in_the_meta_feed_as_out_of_stock(monkeypatch, halted):
    def gate(ds, fetch, require_upi=True):
        assert require_upi is False
        for d in ds:
            d["live"], d["unit_inc"] = True, 2.0
        return {"checked": len(ds), "unreadable": 0}

    monkeypatch.setattr(ads_engine.price_gate, "live_price_gate", gate)
    monkeypatch.setattr(ads_engine, "meta_feed_fetcher", lambda: None)
    base = {"meta": "M1", "name": "Widget", "moq": 1, "url": "https://x/p", "stock": 9, "image": "i", "segment": "s", "meta_candidate": True}
    known = {**base, "store_id": 1, "item_id": "A", "upi": "U1", "include": True, "live": True, "unit_inc": 2.0}
    unknown = {**base, "store_id": 2, "item_id": "B", "upi": "", "include": False, "live": False}
    rows, _state, why = ads_engine.meta_feed_rows([known, unknown], halted, live_read={"checked": 1, "unreadable": 0})
    got = {r[0]: (r[3], r[9]) for r in rows}
    assert why == "" and got["B"] == ("out of stock", "ads_off") and set(got) == {"A", "B"}


@pytest.mark.parametrize("bad,published", [(1, True), (3, False)])
def test_a_few_unreadable_unidentified_pages_do_not_freeze_the_live_feed(monkeypatch, bad, published):
    def gate(ds, fetch, require_upi=True):
        for i, d in enumerate(ds):
            d["live"], d["unit_inc"] = i >= bad, 2.0
        return {"checked": len(ds), "unreadable": bad}

    monkeypatch.setattr(ads_engine.price_gate, "live_price_gate", gate)
    monkeypatch.setattr(ads_engine, "meta_feed_fetcher", lambda: None)
    base = {"meta": "M1", "name": "Widget", "moq": 1, "url": "https://x/p", "stock": 9, "image": "i", "segment": "s", "meta_candidate": True}
    known = [{**base, "store_id": i, "item_id": f"K{i}", "upi": "U", "include": True, "live": True, "unit_inc": 2.0} for i in range(15)]
    unknown = [{**base, "store_id": 100 + i, "item_id": f"N{i}", "upi": "", "include": False, "live": False} for i in range(5)]
    rows, _state, why = ads_engine.meta_feed_rows(known + unknown, False, live_read={"checked": 15, "unreadable": 0})
    assert bool(rows) is published and (why == "") is published


def test_the_upi_is_the_last_google_column_and_is_never_public():
    d = {"store_id": 7, "include": True, "google": "G1", "meta": "M1", "name": "Widget", "moq": 5, "url": "https://x/p",
         "max_cpc": 0.1, "target_cpa": 1, "reasons": [], "upi": "GTIN-00000000000001", "sku": "S", "item_id": "S",
         "price_ex": 1.0, "image": "i", "meta_candidate": True, "segment": "home", "stock": 9}
    row = ads_engine.google_row(d, "S")
    assert row[-1] == "GTIN-00000000000001"
    assert not any("GTIN-00000000000001" in str(v) for v in row[:-1])
    assert "GTIN-00000000000001" not in str(ads_engine.meta_row(d, "S"))


def test_a_failed_upi_lookup_leaves_the_item_map_blank_and_reports_the_type_only(monkeypatch):
    def down(*_a, **_k):
        raise TimeoutError("postgresql://user:secret@host/db")

    monkeypatch.setattr(upi_listing, "upis_for_keys", down)
    rows = [{"product_key": 1}]
    assert upi_listing.add_upis(object(), rows) == "TimeoutError"
    assert rows == [{"product_key": 1, "upi": ""}]


def test_the_store_listing_mapping_is_asked_first_and_stamps_only_for_the_rest(monkeypatch):
    fake_registry(monkeypatch, {("universal_id", "U2"): (2, "RESOLVED"), ("universal_id", "U3"): (2, "RESOLVED")},
                  {1: "GTIN-00000000000001", 2: "GTIN-00000000000002"})

    class Rows:
        def __init__(self, rows):
            self.rows = rows

        def fetchall(self):
            return self.rows

    links = {1: "GTIN-00000000000001", 2: "GTIN-00000000000002"}

    def execute(_c, sql, params):
        if sql == upi_listing.STORE_LISTING_BATCH_SQL:
            assert params == (["10", "20", "30"], "envision-connect.com")
            return Rows([(1, 1, None, "RESOLVED", []), (2, None, None, "UNKNOWN", []), (3, None, None, "CONFLICT", [])])
        return Rows([(k, links[k]) for k in params[0] if k in links])

    monkeypatch.setattr(upi_consumer, "c1e_live", lambda *_a: True)
    monkeypatch.setattr(upi_consumer, "_execute", execute)
    got = upi_listing.listing_upis(object(), {10: {}, 20: {"exsel_universal_id": "U2"}, 30: {"exsel_universal_id": "U3"}},
                                   "envision-connect.com")
    assert got == {10: ("GTIN-00000000000001", "RESOLVED"), 20: ("GTIN-00000000000002", "RESOLVED"), 30: ("", "CONFLICT")}


def test_a_hung_lookup_cannot_overrun_the_cap(monkeypatch):
    import threading
    import time

    release = threading.Event()
    monkeypatch.setattr(upi_consumer, "crm_connect", lambda **_k: release.wait(30) and None)
    monkeypatch.setattr(ads_engine, "UPI_BUDGET_S", 0.2)
    decisions = [{"store_id": 1}]
    started = time.monotonic()
    state = ads_engine.attach_upi(decisions, {1: {}})
    release.set()
    assert state["error"] == "TimeoutError" and decisions[0]["upi"] == "" and time.monotonic() - started < 5
