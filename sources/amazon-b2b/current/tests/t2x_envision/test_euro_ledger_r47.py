"""R47 item 2 (Controller work order, 3 Dec 2026; ADS-STRATEGY-NO-PRICE section 4): the euro control ledger.
Ceiling = max(EUR 75, 10% of counted margin); counted = 90% of margin matured 30 days (bank) / 120 days (card, wallet, unknown) after delivery,
GBP x 1.10; each order once; reversals remove margin; class shares; reservations; no-order pauses; enquiries never unlock money."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))

import euro_ledger as el  # noqa: E402
import ten_to_one as t  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
G, M = "google_envision", "meta_envision"
CFG = {"tranche_start_utc": (NOW - timedelta(days=3)).isoformat(), "committed_pre_seed_eur": 8.93, "committed_through": "2026-12-01"}


def order(oid, cls="own_name", gbp=1000.0, days=40, method="bank", click=None, **kw):
    return {"order_id": oid, "ad_class": cls, "click_id": click if click is not None else "clk-" + oid,
            "paid_utc": (NOW - timedelta(days=days + 1)).isoformat(), "delivered_utc": (NOW - timedelta(days=days)).isoformat(), "payment_method": method, "margin_gbp": gbp,
            "store_id": "0" if cls == "own_name" else "", **kw}


def ledger(orders=(), g_today=1, **kw):
    return {"updated_utc": NOW.isoformat(), "orders": list(orders), "qualified_enquiries": kw.pop("qualified", {}),
            "accounts": {G: {"spend_total_eur": 0, "spend_today_eur": g_today}, M: {"spend_total_eur": 0, "spend_today_eur": 0}}, **kw}


def ev(orders=(), spend=0.0, perf=None, cfg=CFG, led=None, crm=None):
    return t.evaluate(cfg, led if led is not None else ledger(orders), spend, perf or {}, NOW, crm_brand=crm)


def counted(orders, **cfg):
    return el.count_orders(orders if orders is None else list(orders), NOW, cfg)


# ---------- the numbers the Controller fixed ----------
def test_the_constants_are_the_controllers_and_the_tranche_machinery_is_gone():
    d = t.DEFAULTS
    assert (d["ceiling_floor_eur"], d["margin_share"], d["counted_fraction"], d["bank_mature_days"], d["card_mature_days"], d["eur_per_gbp"],
            d["product_pause_eur"]) == (75.0, 0.10, 0.9, 30, 120, 1.10, 13.5)
    assert d["class_shares_eur"] == {"own_name": 15.0, "returning": 15.0, "shopping": 36.07}
    assert not {"tranche1_eur", "tranche_days", "release_max_cpqe_eur", "release_min_qualified"} & set(d)
    live = json.loads((DYN / "dyn_config.json").read_text(encoding="utf-8"))["ten_to_one"]
    assert live["committed_pre_seed_eur"] == 8.93 and live["class_shares_eur"] == {"own_name": 15, "returning": 15, "shopping": 36.07}
    assert live["ceiling_floor_eur"] == 75 and live["eur_per_gbp"] == 1.10 and live["generic_search_cleared"] is False
    assert not {"tranche1_eur", "tranche_days", "release_max_cpqe_eur", "release_min_qualified"} & set(live)
    # the floor is exactly the billed spend plus the three class shares
    assert round(8.93 + sum(d["class_shares_eur"].values()), 2) == 75.0


def test_a_clean_start_reserves_the_three_class_totals_and_never_more_than_the_ceiling():
    v = ev(spend=0.0)
    assert v["ceiling_eur"] == 75.0 and v["total_spend_eur"] == 8.93 and v["armed"] is True
    assert v["reservations"] == {"own_name": 15.0, "returning": 15.0, "shopping": 36.07}
    assert round(v["total_spend_eur"] + v["reserved_total_eur"], 2) == 75.0   # billed + reservations = the ceiling exactly


def test_reservations_plus_all_other_spend_never_exceed_the_ceiling_whatever_the_state():
    for spend in (0, 10, 40, 55, 66.07, 80):
        for own in (0, 5, 14, 15):
            for ret in (0, 7):
                perf = {"0": {"cost": own}, "returning": {"cost": ret}}
                v = ev(spend=max(spend, own + ret), perf=perf)
                if v["ceiling_eur"] is None:
                    continue
                other = v["total_spend_eur"] - own - ret                  # billed + unclassified spend
                if v["total_spend_eur"] <= v["ceiling_eur"]:
                    assert round(v["reserved_total_eur"] + other, 2) <= v["ceiling_eur"] + 0.01, (spend, own, ret, v["reservations"])
                else:
                    assert all(r == own or r == ret or r == 0 for r in v["reservations"].values())   # nothing new reserved above the ceiling


# ---------- counted margin ----------
def test_ceiling_is_ten_percent_of_ninety_percent_of_matured_margin_in_euro_and_never_below_75():
    big = ev([order("A", gbp=10000.0)])
    assert big["counted_margin_eur"] == 9900.0 and big["ceiling_eur"] == 990.0          # 10000 GBP x 0.9 x 1.10 = 9900 EUR; 10% = 990
    small = ev([order("A", gbp=100.0)])
    assert small["counted_margin_eur"] == 99.0 and small["ceiling_eur"] == 75.0          # 9.90 is under the floor
    assert ev([])["ceiling_eur"] == 75.0


def test_maturity_is_30_days_for_bank_transfer_and_120_for_card_wallet_or_unknown_from_delivery():
    for method, wait in (("bank", 30), ("bank_transfer", 30), ("card", 120), ("paypal", 120), ("wallet", 120), ("", 120), ("something", 120)):
        before, after = counted([order("A", days=wait - 1, method=method)]), counted([order("A", days=wait, method=method)])
        assert (before["counted_gbp"], before["pending_gbp"]) == (0.0, 1000.0), (method, wait)
        assert (after["counted_gbp"], after["matured_gbp"]) == (900.0, 1000.0), (method, wait)   # 90% of matured margin counts


def test_an_order_not_yet_delivered_or_with_an_unreadable_delivery_date_is_pending_never_counted():
    for bad in (None, "", "garbage", 5):
        r = counted([order("A", delivered_utc=bad)])
        assert r["counted_gbp"] == 0.0 and r["pending_gbp"] == 1000.0, bad


def test_a_reversed_order_never_counts_whether_it_was_undone_before_or_after_maturity():
    for days in (5, 400):
        r = counted([order("A", days=days, reversed_utc=NOW.isoformat())])
        assert r["counted_gbp"] == 0.0 and r["pending_gbp"] == 0.0 and r["reversed"] == 1 and r["orders"] == 0, days


def test_a_late_reversal_removes_the_margin_and_halts_all_paid_ads_when_spend_is_above_the_ceiling():
    live = [order("A", gbp=10000.0)]                                   # ceiling EUR 990
    ok = ev(live, spend=200.0)
    assert ok["ceiling_eur"] == 990.0 and ok["halted_accounts"] == [M] and ok["brand_exact_allowed"] is True
    undone = ev([order("A", gbp=10000.0, reversed_utc=NOW.isoformat())], spend=200.0)         # ceiling falls back to EUR 75: spend is above it
    assert undone["ceiling_eur"] == 75.0 and G in undone["halted_accounts"] and undone["brand_exact_allowed"] is False
    assert any("above the ceiling" in r for r in undone["global_halt"])


def test_each_order_counts_once_and_only_with_a_click_id():
    r = counted([order("A", click=""), order("B", click="   "), order("C"), order("D", click="clk-C")])
    assert r["untied"] == 2 and r["duplicate_click"] == 1 and r["orders"] == 1 and r["counted_gbp"] == 900.0     # only C counts
    assert counted([{**order("A"), "click_id": None}])["untied"] == 1


def test_a_repeated_order_id_an_unknown_class_or_a_bad_margin_makes_the_ledger_invalid_and_halts():
    for rows, text in (([order("A"), order("A")], "twice"), ([order("A", cls="generic")], "class"), ([order("A", gbp=float("nan"))], "margin"),
                       ([order("A", gbp="x")], "margin"), ([{"ad_class": "own_name", "margin_gbp": 5}], "order id"), (["x"], "object")):
        v = ev(rows)
        assert any(r.startswith("ledger_invalid") and text in r for r in v["global_halt"]) and G in v["halted_accounts"], rows
        assert v["brand_exact_allowed"] is False
    assert ev([order("A"), order("B")])["global_halt"] == []                                       # negative control: distinct orders are fine
    assert any("orders list" in x for x in counted(None)["invalid"])


def test_a_ledger_without_orders_is_invalid_when_armed_and_a_stale_ledger_fails_closed():
    led = ledger()
    del led["orders"]
    assert any(r.startswith("ledger_invalid") for r in ev(led=led)["global_halt"])
    stale = ledger()
    stale["updated_utc"] = (NOW - timedelta(hours=4)).isoformat()
    assert any(r.startswith("ledger_unknown") for r in ev(led=stale)["global_halt"])
    assert any(r.startswith("ledger_unknown") for r in t.evaluate(CFG, None, 0, {}, NOW)["global_halt"])


# ---------- the ceiling stops ----------
def test_spend_at_or_above_the_ceiling_halts_everything_and_below_it_does_not():
    just_under = ev(spend=66.06)                    # 66.06 + 8.93 billed = 74.99
    assert just_under["halted_accounts"] == [M] and just_under["brand_exact_allowed"] is True
    at = ev(spend=66.07)
    assert G in at["halted_accounts"] and any("reached the ceiling" in r for r in at["global_halt"]) and at["brand_exact_allowed"] is False
    assert all(r == 0.0 for r in at["reservations"].values())
    over = ev(spend=80.0)
    assert any("above the ceiling" in r for r in over["global_halt"])


def test_class_remainder_and_ceiling_room_limit_each_class_and_a_spent_share_stops_it():
    v = ev(spend=14.0, perf={"0": {"cost": 14.0}})
    own = v["classes"]["own_name"]
    assert own["remainder_eur"] == 1.0 and own["limit_eur"] == 1.0 and own["reservation_eur"] == 15.0 and own["stopped"] is False
    spent = ev(spend=15.0, perf={"0": {"cost": 15.0}})["classes"]["own_name"]
    assert spent["limit_eur"] == 0.0 and spent["stopped"] is True
    tight = ev(spend=60.0)["classes"]                        # 60 + 8.93 = 68.93: only 6.07 of room is left under the ceiling for everyone
    assert tight["own_name"]["limit_eur"] == 6.07 and tight["returning"]["limit_eur"] == 0.0 and tight["shopping"]["limit_eur"] == 0.0
    unreadable = ev(spend=5.0, perf={"0": {"cost": "x"}})["classes"]["own_name"]
    assert unreadable["stopped"] is True and unreadable["limit_eur"] == 0.0           # a class whose spend cannot be read has no room


def test_margin_funded_room_above_75_is_not_given_to_any_class_until_the_controller_sets_larger_shares():
    v = ev([order("A", gbp=10000.0)], spend=0.0)             # ceiling EUR 990, but the shares still sum to the EUR 75 floor
    assert v["ceiling_eur"] == 990.0 and v["reservations"] == {"own_name": 15.0, "returning": 15.0, "shopping": 36.07}
    bigger = ev([order("A", gbp=10000.0)], cfg={**CFG, "class_shares_eur": {"own_name": 15, "returning": 15, "shopping": 100}})
    assert bigger["reservations"]["shopping"] == 100.0


# ---------- no-order pauses (enquiries never unlock money) ----------
def test_a_product_at_13_50_with_no_order_is_paused_and_enquiries_never_unlock_it():
    perf = {111: {"cost": 13.5}, 222: {"cost": 13.5}, 333: {"cost": 13.49}}
    v = ev(spend=40.0, perf=perf, led=ledger(qualified={"111": 9, "222": 9, "333": 9}, orders=[order("A", cls="shopping", store_id="222")]))
    assert v["paused_store_ids"] == ["111"]       # 222 has an ORDER; 111 has only enquiries; 333 is under the limit
    assert ev(spend=40.0, perf={111: {"cost": 13.5}})["paused_store_ids"] == ["111"] and ev(spend=40.0, perf={111: {"cost": 13.49}})["paused_store_ids"] == []


def test_a_product_in_a_class_with_no_room_left_is_paused_at_once_and_one_with_room_at_13_50():
    full = ev(spend=15.0, perf={"returning": {"cost": 15.0}, 7: {"cost": 0.0, "class": "returning"}, 8: {"cost": 0.0, "class": "shopping"}})
    assert "7" in full["paused_store_ids"] and "8" not in full["paused_store_ids"]          # returning is spent; shopping still has room
    room = ev(spend=0.0, perf={"returning": {"cost": 3.0}, 7: {"cost": 13.49, "class": "returning"}, 8: {"cost": 13.5, "class": "returning"}})
    assert room["paused_store_ids"] == ["8"]
    assert "returning" not in ev(spend=0.0, perf={"returning": {"cost": 99.0}})["paused_store_ids"]   # a class campaign is not a product


def test_an_unreadable_or_non_finite_product_cost_pauses_the_product():
    v = ev(spend=0.0, perf={7: {"cost": float("nan")}, 8: {"cost": 1.0}})
    assert v["paused_store_ids"] == ["7"]


def test_the_brand_campaign_pauses_at_13_50_with_no_order_and_keeps_running_with_one():
    def brand(cost, orders=(), **kw):
        return ev(spend=cost, perf={"0": {"cost": cost}}, orders=orders, **kw)["brand"]
    assert brand(13.49)["pause"] is False
    b = brand(13.5)
    assert b["pause"] is True and b["orders"] == 0 and "no order" in b["reason"] and "enquiries" in b["reason"]
    assert brand(14.0, [order("A", days=1)])["pause"] is False, "an order tied to the own-name class keeps it running until its share is spent"
    assert brand(15.0, [order("A", days=1)])["pause"] is True, "the share itself is the hard limit"
    assert brand(7.6)["pause"] is False, "the whole class is one campaign: it is not paused at half its share"


def test_enquiries_and_the_crm_qualified_count_never_keep_the_brand_campaign_running():
    crm = {"count": 5, "fresh": True, "why": "", "since": t._utc(CFG["tranche_start_utc"])}
    v = ev(spend=20.0, perf={"0": {"cost": 20.0}}, led=ledger(qualified={"brand": 7}, qualified_enquiries_total=7), crm=crm)
    assert v["brand"]["pause"] is True and v["qualified_enquiries_total"] == 7           # reported, never unlocking


def test_a_stale_or_invalid_ledger_counts_as_no_order_and_pauses_the_brand_campaign():
    perf = {"0": {"cost": 14.0}}
    stale = ledger([order("A", days=1)])
    stale["updated_utc"] = (NOW - timedelta(hours=30)).isoformat()
    b = ev(spend=14.0, perf=perf, led=stale)["brand"]
    assert b["pause"] is True and b["orders"] == 0
    assert ev(spend=14.0, perf=perf, orders=[order("A", days=1)])["brand"]["pause"] is False                 # negative control
    assert ev(spend=14.0, perf=perf, orders=[order("A"), order("A")])["brand"]["pause"] is True              # invalid ledger


def test_an_unreadable_brand_cost_pauses_and_nothing_brand_happens_while_unarmed():
    r = ev(spend=0.0, perf={0: {"store_id": "0", "cost": "unreadable"}})
    assert r["brand"]["pause"] is True and "0" not in r["paused_store_ids"]
    unarmed = {k: v for k, v in CFG.items() if k != "tranche_start_utc"}
    assert ev(spend=99.0, perf={"0": {"cost": 99.0}}, cfg=unarmed)["brand"]["pause"] is False


def test_the_brand_class_stops_when_its_share_or_the_ceiling_room_is_gone():
    assert ev(spend=66.07, perf={"0": {"cost": 6.07}}, orders=[order("A", days=1)])["brand"]["pause"] is True       # no room under the ceiling, even with an order
    assert ev(spend=1.0, perf={"0": {"cost": 1.0}}, orders=[order("A", days=1)])["brand"]["pause"] is False


# ---------- config, arming ----------
def test_bad_money_settings_halt_instead_of_raising():
    shares = {"own_name": 15, "returning": 15, "shopping": 36.07}
    for bad in ({"ceiling_floor_eur": 0}, {"ceiling_floor_eur": float("inf")}, {"counted_fraction": 0}, {"counted_fraction": 1.5}, {"eur_per_gbp": 0},
                {"eur_per_gbp": 9}, {"eur_per_gbp": "x"}, {"margin_share": 0}, {"bank_mature_days": 200}, {"bank_mature_days": -1}, {"product_pause_eur": 0},
                {"class_shares_eur": {"own_name": 15}}, {"class_shares_eur": {**shares, "shopping": -1}}, {"class_shares_eur": {**shares, "other": 1}},
                {"class_shares_eur": {**shares, "own_name": float("nan")}}, {"class_shares_eur": [1, 2, 3]}, {"halt_at_fraction": 2},
                {"committed_pre_seed_eur": -1}, {"committed_pre_seed_eur": 600}, {"account_currency": "GBP"}, {"daily_cap_eur": -1}):
        v = ev(cfg={**CFG, **bad})
        assert any(r.startswith("config_error") for r in v["global_halt"]) and G in v["halted_accounts"], bad
        assert v["brand_exact_allowed"] is False and v["ceiling_eur"] is None, bad


def test_arming_no_longer_needs_a_gbp_rate_and_a_start_date_is_still_required():
    v = ev(spend=0.0, perf={"0": {"cost": 1.0}})
    assert v["gbp_per_eur"] is None and not any("arming_refused" in r for r in v["global_halt"]) and v["brand_exact_allowed"] is True
    assert ev(cfg={k: x for k, x in CFG.items() if k != "tranche_start_utc"})["armed"] is False
    assert any(r.startswith("not_started") for r in ev(cfg={**CFG, "tranche_start_utc": (NOW + timedelta(days=1)).isoformat()})["global_halt"])


def test_there_is_no_end_date_the_campaign_total_budget_and_the_ceiling_are_the_limits():
    old = ev(cfg={**CFG, "tranche_start_utc": (NOW - timedelta(days=400)).isoformat()}, spend=0.0, perf={"0": {"cost": 1.0}})
    assert old["global_halt"] == [] and old["brand_exact_allowed"] is True


def test_the_committed_spend_is_billed_inside_the_ceiling_but_in_no_class():
    v = ev(spend=10.0)
    assert v["committed_pre_seed_eur"] == 8.93 and v["total_spend_eur"] == 18.93 and v["accounts"][G]["spend_total_eur"] == 18.93
    assert all(c["spend_eur"] == 0.0 for c in v["classes"].values())
    unreadable = t.evaluate(CFG, ledger(), None, {}, NOW)
    assert unreadable["accounts"][G]["spend_total_eur"] is None and G in unreadable["halted_accounts"]       # committed spend never hides an unreadable figure


def test_negative_or_non_finite_spend_is_unknown_not_a_credit():
    led = ledger()
    led["accounts"][M]["spend_total_eur"] = -1000
    v = t.evaluate(CFG, led, 120, {}, NOW)
    assert any(r.startswith("spend_unknown") for r in v["global_halt"]) and G in v["halted_accounts"]
    assert t.evaluate(CFG, ledger(), -5, {}, NOW)["global_halt"] and t.evaluate(CFG, ledger(), float("nan"), {}, NOW)["global_halt"]


def test_the_receipt_and_the_stop_text_state_the_ceiling_and_reservations():
    import ads_engine as eng
    v = ev(spend=0.0)
    assert {"ceiling_eur", "counted_margin_eur", "reservations", "classes", "reserved_total_eur", "matured_margin_gbp", "pending_margin_gbp",
            "orders_counted", "ledger_invalid"} <= set(v)
    text = eng.google_stop_text(True, {"state": "not_armed"}, ev(cfg={k: x for k, x in CFG.items() if k != "tranche_start_utc"}))
    assert "ceiling" in text and "reservations" in text and "tranche" not in text.lower()
    assert eng.brand_stop_text({"brand": {"pause": True, "reason": "brand campaign: EUR 20.00 spent with no order"}}).startswith("brand campaign")
    assert eng.brand_stop_text({"brand": {"pause": False, "reason": ""}}) == "" and eng.brand_stop_text({}) == ""


def test_the_demo_shows_every_rule(capsys):
    assert t._demo() == 0
    out = capsys.readouterr().out
    for rule in ("not armed", "ceiling EUR 75 reached", "bank-transfer", "not matured", "reversed order", "without a click id", "twice",
                 "late reversal", "no order pauses", "keeps running", "no order pauses (enquiries never unlock it)", "daily cap", "stale ledger"):
        assert rule in out, rule


def test_r22_scope_is_unchanged_only_the_brand_campaign_on_google_is_cleared():
    v = t.evaluate(CFG, ledger(), 0, {"0": {"cost": 1.0}}, NOW)
    assert v["scope"] == "brand_exact_only" and v["generic_search_allowed"] is False and v["halted_accounts"] == [M]
    ds = [{"include": True, "store_id": "1"}]
    t.apply_to_decisions(ds, v)
    assert ds[0]["include"] is False and t.meta_halted(v) is True


# ---------- the CRM hand-off: scripts/marketing/ledger.py engine_orders -> the engine ----------
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "marketing"))
import ledger as lg  # noqa: E402


def _sale(i, channel="google_ads", margin=1000, paid="1", **kw):
    return {"sale_id": f"S{i}", "channel": channel, "revenue_gbp": "9000", "net_margin_gbp": str(margin), "paid": paid, "date_paid": (NOW - timedelta(days=41)).isoformat(), **kw}


def test_the_handoff_turns_paid_google_sales_into_order_rows_the_engine_counts_once():
    d = (NOW - timedelta(days=40)).isoformat()
    sales = [_sale(1, ad_class="shopping", click_id="gclid-1", delivered_date=d, payment_method="Bank", store_id="55"),
             _sale(2, utm_campaign="g3-brand-exact", has_click_id="1", delivered_date=d, payment_method="card"),
             _sale(3, paid="0"), _sale(4, channel="seo"), _sale(5, channel="meta_ads")]
    led = lg.engine_ledger(sales, {G: {"spend_total_eur": 0, "spend_today_eur": 1}, M: {"spend_total_eur": 0, "spend_today_eur": 0}}, {}, NOW.isoformat())
    rows = led["orders"]
    assert [r["order_id"] for r in rows] == ["S1", "S2"] and rows[0]["ad_class"] == "shopping" and rows[1]["ad_class"] == "own_name"
    assert rows[0]["click_id"] == "gclid-1" and rows[1]["click_id"] == "hasclick:S2" and rows[0]["payment_method"] == "bank"
    r = el.count_orders(rows, NOW, {})
    assert r["invalid"] == [] and r["orders"] == 2 and r["counted_gbp"] == 900.0 and r["pending_gbp"] == 1000.0     # bank matured, card (120 d) pending
    assert r["orders_by_class"] == {"own_name": 1, "returning": 0, "shopping": 1} and r["orders_by_store"]["55"] == 1
    assert ev(led=led, spend=0.0)["ceiling_eur"] == 99.0          # 900 GBP counted x 1.10 = 990 EUR; 10% = 99


def test_the_handoff_passes_bad_rows_on_so_the_engine_halts_instead_of_dropping_them():
    sales = [_sale(1, margin="nan", utm_campaign="g3-brand-exact"), _sale(2), _sale(3, utm_campaign="g3-brand-exact", ad_class="")]
    rows = lg.engine_orders(sales)
    assert rows[0]["margin_gbp"] is None and rows[1]["ad_class"] == ""
    led = lg.engine_ledger(sales, {G: {"spend_total_eur": 0, "spend_today_eur": 1}, M: {"spend_total_eur": 0, "spend_today_eur": 0}}, {}, NOW.isoformat())
    v = ev(led=led)
    assert any(r.startswith("ledger_invalid") for r in v["global_halt"]) and G in v["halted_accounts"]
    twice = lg.engine_orders([_sale(1, ad_class="shopping"), _sale(1, ad_class="shopping")])
    assert len(twice) == 2 and any("twice" in x for x in el.count_orders(twice, NOW, {})["invalid"])
    assert lg.engine_orders([{**_sale(1), "kind": "test"}]) == []

def test_codex_r47d_an_unpaid_delivered_order_stays_pending_and_the_product_pause_follows_the_room_it_started_with():
    paid, unpaid = counted([order("P")]), counted([order("U", paid_utc=None)])
    assert paid["matured_gbp"] == 1000.0 and unpaid["matured_gbp"] == 0.0 and unpaid["pending_gbp"] == 1000.0
    future = counted([order("F", paid_utc=(NOW + timedelta(days=1)).isoformat())])
    assert future["matured_gbp"] == 0.0 and future["pending_gbp"] == 1000.0, "a future-dated payment stays pending"
    p = el.plan(None, 0.0, 74.0, {"own_name": 0.0, "returning": 0.0, "shopping": 0.0})
    assert p["classes"]["own_name"]["product_pause_at_eur"] == 1.0, "EUR 1 left under the ceiling: an orderless product pauses at 1, not 13.50"


def test_r47_ruling_an_order_with_a_null_margin_counts_as_an_order_with_zero_margin():
    rows = [order("A", gbp=1000.0), order("B", gbp=None), order("C", gbp=""), order("D", gbp=500.0)]
    r = counted(rows)
    assert r["invalid"] == [] and r["orders"] == 4 and r["matured_gbp"] == 1500.0 and r["margin_unknown"] == 2
    assert counted([order("X", gbp="abc")])["invalid"], "negative control: a garbage margin still invalidates the ledger"
    assert counted([order("N", gbp=float("nan"))])["invalid"]


def test_r47_a_products_pause_room_never_regrows_as_the_class_spends():
    rooms = []
    for other_spend in (0.0, 20.0, 30.0, 35.0):
        p = el.plan(None, 0.0, 8.93 + other_spend, {"own_name": 0.0, "returning": 0.0, "shopping": other_spend})
        rooms.append(min(13.5, p["classes"]["shopping"]["limit_eur"] + 0.0))
    assert rooms == sorted(rooms, reverse=True) and rooms[0] == 13.5 and rooms[-1] < 13.5, rooms


def test_r47_the_handoff_keeps_provenance_blank_margin_is_unknown_zero_but_a_bad_number_is_invalid():
    rows = lg.engine_orders([_sale(i, ad_class="shopping", click_id=f"c{i}", **kw) for i, kw in ((1, {"margin": "nan"}), (2, {"margin": ""}), (3, {"carrier_extra_gbp": "oops"}), (4, {"margin": 250}))])
    assert [r["margin_state"] for r in rows] == ["invalid", "unknown", "invalid", "ok"]
    r = counted(rows)
    assert len(r["invalid"]) == 2, "nan and a bad carrier extra invalidate the ledger"
    ok = counted([rows[1], rows[3]])
    assert ok["invalid"] == [] and ok["orders"] == 2 and ok["margin_unknown"] == 1, "negative control: blank + valid is fine"


def test_r47_margin_state_is_checked_independently_of_the_margin_value():
    for label, kw in (("numeric margin but state invalid", {"gbp": 100.0, "margin_state": "invalid"}), ("numeric margin but state unknown", {"gbp": 100.0, "margin_state": "unknown"}),
                      ("blank margin but state ok", {"gbp": None, "margin_state": "ok"}), ("unrecognised state", {"gbp": 100.0, "margin_state": "weird"})):
        assert counted([order("Z", **kw)])["invalid"], label
    for kw in ({"gbp": 100.0, "margin_state": "ok"}, {"gbp": None, "margin_state": "unknown"}, {"gbp": None}, {"gbp": 100.0}):
        assert counted([order("Z", **kw)])["invalid"] == [], kw


def test_pp7_test_order_137348_is_excluded_by_the_flag_and_by_the_second_guard_when_the_flag_is_missing():
    row = lambda sale_id="137348", **kw: {**_sale(1, ad_class="own_name", utm_campaign="g3-brand-exact", click_id="gclid-test", **kw), "sale_id": sale_id}   # noqa: E731
    G, M = "google_envision", "meta_envision"
    accts = ({G: {"spend_total_eur": 0, "spend_today_eur": 1}, M: {"spend_total_eur": 0, "spend_today_eur": 0}}, {}, NOW.isoformat())
    assert lg.engine_orders([row(kind="test")]) == [] and lg.engine_orders([row(is_test="1")]) == [], "the authoritative flag excludes it"
    assert lg.engine_orders([row()]) == [], "flag missing: the id list is the second guard (exact 137348 row)"
    assert lg.engine_orders([row(sale_id="woo-137348")]) == [], "whole-token match on a prefixed id"
    other = lg.engine_orders([row(sale_id="137349")])
    assert len(other) == 1 and other[0]["ad_class"] == "own_name", "negative control: a real order with a different id is counted"
    assert lg.engine_ledger([row()], *accts)["orders"] == []
    assert lg.qualified_brand_enquiries([{"enq_id": "137348", "qualified": "1", "utm_campaign": "g3-brand-exact"}]) == 0
