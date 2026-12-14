"""PR-3 (final QA 2026-12-03, rounds 1 and 2): every product is made non-purchasable and feed-excluded (verified by read-back) BEFORE anything is
written to it; its update lands without the price; the price is released only after a complete match. A failure after the hold leaves it held."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision"))
import set_prices as sp  # noqa: E402

API = "https://x/wp-json/wc/v3"
M = sp.QUARANTINE_MARKER_KEY
BEFORE = {"regular_price": "9.00", "sale_price": "", "manage_stock": True, "stock_quantity": 3,
          "meta_data": [{"id": 1, "key": sp.META_PRICE_EX_SHIP, "value": "7.50"}, {"id": 2, "key": sp.META_SHIP_UNIT, "value": "1.00"}]}


def update(pid: int) -> dict:
    return {"id": pid, "regular_price": "12.00", "sale_price": "", "manage_stock": True, "stock_quantity": 40,
            "meta_data": sp.ladder_meta(None) + [{"key": sp.META_PRICE_EX_SHIP, "value": "10.00"}, {"key": sp.META_SHIP_UNIT, "value": "2.00"}]
            + [{"key": sp.MAX_ORDER_KEY, "value": ""}]}


def kind(item: dict, n_apply: int) -> str:
    if item == sp.quarantine_item(item["id"]):
        return "hold"
    if set(item) == {"id", "regular_price", "meta_data"} and [m["key"] for m in item["meta_data"]] == [M]:
        return "release"
    return "apply" if n_apply == 0 else "restore"


class Woo:
    """A tiny WooCommerce. `drop` = {(kind, pid)} writes that are silently lost; `lands` = the fields the first apply write really changes;
    `boom` = {kind} whose POST raises. `trace` records (price, stock) of every product after every POST."""

    def __init__(self, ids, lands=None, drop=(), boom=()):
        self.p = {i: {**BEFORE, "meta_data": [dict(m) for m in BEFORE["meta_data"]]} for i in ids}
        self.lands, self.drop, self.boom = lands, set(drop), set(boom)
        self.applies: dict[int, int] = {}
        self.posts: list = []
        self.trace: list = []
        self.max_held = 0

    def get(self, url, params=None, timeout=None):
        ids = [int(i) for i in str(params["include"]).split(",")]
        return type("R", (), {"json": lambda s_: [{"id": i, **self.p[i]} for i in ids], "raise_for_status": lambda s_: None})()

    def post(self, url, json=None, timeout=None):
        self.posts.append(json)
        for item in json["update"]:
            pid = item["id"]
            k = kind(item, self.applies.get(pid, 0))
            if k in ("apply", "restore") and (self.applies.get(pid, 0) == 0 and k == "apply"):
                self.applies[pid] = 1
            if k in self.boom:
                raise OSError(f"{k} failed")
            if (k, pid) in self.drop:
                continue
            first_apply = k == "apply"
            for key, v in item.items():
                if key in ("id", "meta_data") or (first_apply and self.lands is not None and key not in self.lands):
                    continue
                self.p[pid][key] = v
            if "meta_data" in item and (not first_apply or self.lands is None or "meta" in self.lands):
                held = {m["key"]: m for m in self.p[pid]["meta_data"]}
                for m in item["meta_data"]:
                    held[m["key"]] = {"key": m["key"], "value": m["value"]}
                self.p[pid]["meta_data"] = list(held.values())
        self.trace.append({i: (p["regular_price"], p["stock_quantity"]) for i, p in self.p.items()})
        self.max_held = max(self.max_held, sum(1 for p in self.p.values() if p["regular_price"] == ""))
        return type("R", (), {"json": lambda s_: {}, "raise_for_status": lambda s_: None})()


def vals(product):
    return {m["key"]: m["value"] for m in product["meta_data"]}


def never_mixed(woo, pid):
    """No state of the product ever showed the new price (or any price) next to the old stock after the hold began."""
    return ("12.00", 3) not in [t[pid] for t in woo.trace] and ("9.00", 40) not in [t[pid] for t in woo.trace]


def test_negative_control_a_complete_write_is_held_then_released_with_the_new_price_and_the_marker_back():
    woo = Woo([1])
    assert sp.write_store(woo, API, [update(1)]) == [] and sp.WRITE_OUTCOMES == []
    assert [kind(i, 0) for post in woo.posts for i in post["update"]] == ["hold", "apply", "release"]
    assert woo.trace[0][1][0] == ""                                           # held first
    assert "regular_price" not in woo.posts[1]["update"][0]                   # the apply carries no price
    p = woo.p[1]
    assert (p["regular_price"], p["stock_quantity"], vals(p)[M]) == ("12.00", 40, "")   # released: new price, marker back to its old (absent) value


@pytest.mark.parametrize("lands", [set(), {"stock_quantity", "manage_stock"}, {"meta"}], ids=["nothing-lands", "stock-only", "meta-only"])
def test_a_partial_apply_is_restored_and_released_at_the_old_price_never_mixed(lands):
    woo = Woo([1], lands)
    assert sp.write_store(woo, API, [update(1)]) == [1]                         # still named, exit non-zero
    assert {"id": 1, "action": "restored"} in sp.WRITE_OUTCOMES
    p = woo.p[1]
    assert (p["regular_price"], p["stock_quantity"]) == ("9.00", 3) and vals(p)[sp.META_PRICE_EX_SHIP] == "7.50"
    assert never_mixed(woo, 1)


def test_restore_fails_the_product_stays_held_non_purchasable_and_feed_excluded():
    woo = Woo([1], {"stock_quantity"}, drop={("restore", 1)})
    assert sp.write_store(woo, API, [update(1)]) == [1]
    assert any(o.get("action") == "held" for o in sp.WRITE_OUTCOMES)
    p = woo.p[1]
    assert p["regular_price"] == "" and vals(p)[M] == "1"                       # the mixed write is NOT purchasable
    assert not any(kind(i, 1) == "release" for post in woo.posts for i in post["update"])   # nothing released it


def test_a_hold_that_cannot_be_verified_means_the_product_is_not_touched_at_all():
    woo = Woo([1, 2], drop={("hold", 1)})
    bad = sp.write_store(woo, API, [update(1), update(2)])
    assert bad == [1] and {"id": 1, "action": "hold_unverified_not_written"} in sp.WRITE_OUTCOMES
    assert woo.p[1] == {**BEFORE, "meta_data": woo.p[1]["meta_data"]} and woo.p[1]["stock_quantity"] == 3 and woo.p[1]["regular_price"] == "9.00"
    assert woo.p[2]["regular_price"] == "12.00" and woo.p[2]["stock_quantity"] == 40   # the verified product went through


def test_a_release_that_fails_leaves_the_product_held_and_named():
    woo = Woo([1], drop={("release", 1)})
    assert sp.write_store(woo, API, [update(1)]) == [1]
    assert {"id": 1, "action": "release_failed_held"} in sp.WRITE_OUTCOMES
    p = woo.p[1]
    assert p["regular_price"] == "" and vals(p)[M] == "1" and p["stock_quantity"] == 40


def test_an_error_during_the_apply_restores_every_held_product_and_fails_the_run():
    woo = Woo([1, 2], boom={"apply"})
    bad = sp.write_store(woo, API, [update(1), update(2)])
    assert sorted(bad) == [1, 2] and any(o.get("apply_error") == "OSError" for o in sp.WRITE_OUTCOMES)
    assert all(woo.p[i]["regular_price"] == "9.00" and woo.p[i]["stock_quantity"] == 3 for i in (1, 2))   # back to the old state; the hold was released


def test_the_hold_window_is_one_small_batch_not_the_whole_run():
    woo = Woo(range(1, 26))
    assert sp.write_store(woo, API, [update(i) for i in range(1, 26)]) == []
    assert woo.max_held <= sp.HOLD_BATCH and len([p for p in woo.posts if kind(p["update"][0], 0) == "hold"]) == 3


def test_the_guard_allows_only_the_hold_the_apply_the_restore_and_the_release_of_a_product_in_this_write():
    sent = {1: update(1)}
    before = {1: {**BEFORE, "id": 1}}
    ok = [sp.quarantine_item(1), sp.apply_item(sent[1]), sp.restore_item(sent[1], before[1]), sp.release_for(sent[1], before[1]), sp.release_for(sent[1], before[1], old_state=True)]
    sp.assert_recovery_only({"update": ok}, sent, before)
    for bad in ({"id": 1, "meta_data": [{"key": "some_other_key", "value": "x"}]}, {"id": 2, "regular_price": ""},
                {**sp.restore_item(sent[1], before[1]), "stock_quantity": 999}, {"id": 1, "regular_price": "1.00"},
                sp.release_item(1, "1.00", "")):
        with pytest.raises(SystemExit):
            sp.assert_recovery_only({"update": [bad]}, sent, before)


def test_a_release_that_raises_after_landing_is_closed_again_named_and_fails_the_run():
    woo = Woo([1])
    # the release POST lands in the store and THEN raises
    orig = woo.post
    def post(url, json=None, timeout=None):
        landed = [i for i in json["update"] if kind(i, 1) == "release"]
        if landed:
            for i in landed:
                woo.p[i["id"]]["regular_price"] = i["regular_price"]
            woo.posts.append(json)
            raise OSError("release failed after landing")
        return orig(url, json=json, timeout=timeout)
    woo.post = post
    assert sp.write_store(woo, API, [update(1)]) == [1]
    assert {"id": 1, "action": "release_failed_held"} in sp.WRITE_OUTCOMES
    assert woo.p[1]["regular_price"] == "" and vals(woo.p[1])[M] == "1"     # closed again


def test_a_tier_only_update_without_a_price_gets_the_current_price_back_and_without_a_snapshot_is_not_touched():
    tier_only = {"id": 1, "meta_data": sp.ladder_meta(None)}
    woo = Woo([1])
    assert sp.write_store(woo, API, [tier_only]) == [] and woo.p[1]["regular_price"] == "9.00"     # released at the snapshotted price, not ""
    class NoSnap(Woo):
        def get(self, url, params=None, timeout=None):
            if "status" in (params or {}) and not self.posts:
                raise OSError("snapshot failed")
            return super().get(url, params, timeout)
    woo = NoSnap([1])
    assert sp.write_store(woo, API, [tier_only]) == [1] and woo.posts == [] and any(o.get("action") == "no_complete_snapshot_not_touched" for o in sp.WRITE_OUTCOMES)


def test_a_tier_only_update_gives_a_prior_sale_price_back():
    tier_only = {"id": 1, "meta_data": sp.ladder_meta(None)}
    woo = Woo([1])
    woo.p[1]["sale_price"] = "8.00"
    assert sp.write_store(woo, API, [tier_only]) == [] and (woo.p[1]["regular_price"], woo.p[1]["sale_price"]) == ("9.00", "8.00")
    woo = Woo([1], {"stock_quantity"})
    woo.p[1]["sale_price"] = "8.00"
    assert sp.write_store(woo, API, [{**update(1), "sale_price": "8.00"}]) == [1] and woo.p[1]["sale_price"] == "8.00"   # restored too


# ---- PR-6 (final QA round 3): no complete pre-state snapshot = nothing in the chunk is held or written; the marker is only restored from a value that was read ----

def marked(woo, pid, value="1"):
    woo.p[pid]["meta_data"].append({"id": 9, "key": M, "value": value})
    return woo


class SnapshotFails(Woo):
    def get(self, url, params=None, timeout=None):
        if "status" in (params or {}) and not self.posts:
            raise OSError("snapshot request failed")
        return super().get(url, params, timeout)


class SnapshotMisses(Woo):
    """The snapshot answers without a row for `missing`, or with a row that lacks a field."""

    def __init__(self, ids, missing=(), lacks=None):
        super().__init__(ids)
        self.missing, self.lacks = set(missing), lacks

    def get(self, url, params=None, timeout=None):
        r = super().get(url, params, timeout)
        if "status" in (params or {}) and not self.posts:
            rows = [x for x in r.json() if x["id"] not in self.missing]
            if self.lacks:
                rows = [{k: v for k, v in x.items() if k != self.lacks} for x in rows]
            return type("R", (), {"json": lambda s_: rows, "raise_for_status": lambda s_: None})()
        return r


def test_a_snapshot_request_that_fails_touches_nothing_and_an_hourly_lot_keeps_its_marker():
    woo = marked(SnapshotFails([1, 2]), 1)
    bad = sp.write_store(woo, API, [update(1), update(2)])
    assert sorted(bad) == [1, 2] and woo.posts == []                                      # not held, not written
    assert vals(woo.p[1])[M] == "1" and woo.p[1]["regular_price"] == "9.00"
    assert sp.WRITE_OUTCOMES[0]["snapshot_error"] == "OSError"


def test_a_snapshot_with_no_row_for_one_id_leaves_the_whole_chunk_untouched_and_the_marker_alone():
    woo = marked(SnapshotMisses([1, 2], missing={2}), 1)
    bad = sp.write_store(woo, API, [update(1), update(2)])
    assert sorted(bad) == [1, 2] and woo.posts == [] and vals(woo.p[1])[M] == "1"
    assert [o["snapshot_missing_or_partial"] for o in sp.WRITE_OUTCOMES] == [False, True]


@pytest.mark.parametrize("lacks", ["meta_data", "regular_price", "sale_price", "stock_quantity", "manage_stock"])
def test_a_snapshot_row_missing_any_hold_relevant_field_is_incomplete(lacks):
    woo = marked(SnapshotMisses([1], lacks=lacks), 1)
    assert sp.write_store(woo, API, [update(1)]) == [1] and woo.posts == [] and vals(woo.p[1])[M] == "1"


def test_the_marker_read_before_the_hold_is_what_the_release_puts_back_in_every_path():
    woo = marked(Woo([1]), 1)                                                              # complete write
    assert sp.write_store(woo, API, [update(1)]) == [] and vals(woo.p[1])[M] == "1"
    woo = marked(Woo([1], {"stock_quantity"}), 1, "0")                                     # restored at the old state
    assert sp.write_store(woo, API, [update(1)]) == [1] and vals(woo.p[1])[M] == "0" and woo.p[1]["regular_price"] == "9.00"
    woo = marked(Woo([1], {"stock_quantity"}, drop={("restore", 1)}), 1)                   # restore fails: stays held, marker on
    assert sp.write_store(woo, API, [update(1)]) == [1] and vals(woo.p[1])[M] == "1" and woo.p[1]["regular_price"] == ""


def test_a_release_or_marker_is_never_built_from_an_unread_snapshot():
    for bad in (None, {}, {"regular_price": "9", "sale_price": "", "manage_stock": True, "stock_quantity": 1}):
        with pytest.raises(SystemExit):
            sp.release_for(update(1), bad)
        with pytest.raises(SystemExit):
            sp.prior_marker(bad)
    with pytest.raises(SystemExit):
        sp.assert_recovery_only({"update": [sp.quarantine_item(1)]}, {1: update(1)}, {})    # no snapshot for the product: nothing may be written


def test_a_null_stock_quantity_read_before_is_restored_as_null():
    before = {**BEFORE, "id": 1, "manage_stock": False, "stock_quantity": None}
    assert sp.restore_item(update(1), before)["stock_quantity"] is None
    assert sp.field_matches("stock_quantity", None, None) and not sp.field_matches("stock_quantity", 5, None)


def test_a_read_back_that_omits_a_field_proves_nothing():
    item = sp.quarantine_item(1)
    full = {"id": 1, "regular_price": "", "sale_price": "", "meta_data": [{"key": M, "value": "1"}]}
    assert sp.restored_ok(item, full)
    for gone in ("regular_price", "sale_price", "meta_data"):
        assert not sp.restored_ok(item, {k: v for k, v in full.items() if k != gone})              # omitted = not verified
    assert not sp.restored_ok(item, {**full, "meta_data": [{"key": M}]})                           # marker entry without its value
    assert not sp.restored_ok(sp.restore_item(update(1), {**BEFORE, "id": 1, "manage_stock": False, "stock_quantity": None}),
                              {"id": 1, "sale_price": "", "manage_stock": False, "meta_data": []})   # stock_quantity omitted: a null is not proven


def test_a_snapshot_meta_entry_without_its_value_makes_the_snapshot_incomplete():
    row = {**BEFORE, "id": 1}
    assert sp.snapshot_complete(row)
    assert not sp.snapshot_complete({**row, "meta_data": row["meta_data"] + [{"key": M}]})
    assert not sp.snapshot_complete({**row, "meta_data": row["meta_data"] + ["junk"]})
