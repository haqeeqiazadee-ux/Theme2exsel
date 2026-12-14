"""R47 item 3: bid formula, 10-order rise gate with a one-sided 95% lower bound, paid eligibility, keyword refusal."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"))
import ad_bids as ab  # noqa: E402


def test_start_bids_match_the_strategy_table():
    assert ab.bid_eur("own_name", None) == 0.20
    assert ab.bid_eur("returning", 140) == 0.308 and ab.bid_eur("shopping", 140) == 0.077
    assert ab.bid_eur("shopping", 250) == 0.1375, "scales with the lot margin"
    assert ab.bid_eur("generic", 140) == 0.0 and ab.bid_eur("shopping", 0) == 0.0 and ab.bid_eur("shopping", float("nan")) == 0.0


def test_a_bid_does_not_rise_before_ten_delivered_orders_even_on_lucky_data():
    lucky = ab.bid_eur("shopping", 140, delivered_orders=9, clicks=20)   # 45% raw share
    assert lucky == 0.077, "9 orders: the start share stands"
    assert ab.order_share("shopping", 10, 20) != 0.005, "negative control: 10 orders unlock the data-based share"


def test_from_ten_orders_the_share_is_the_one_sided_lower_bound_never_the_raw_average():
    raw = 10 / 1000
    lb = ab.order_share("returning", 10, 1000)
    assert 0 < lb < raw and abs(lb - 0.005987) < 1e-5
    assert ab.bid_eur("returning", 140, 10, 1000) == round(0.1 * 140 * 1.1 * lb, 4)
    assert ab.order_share("returning", 10, 5) == ab.START_SHARE["returning"], "impossible counts (orders > clicks) keep the start share"


def test_paid_eligibility_needs_every_rule_and_a_known_value_for_each():
    ok = {"margin_gbp": 140, "lot_total_gbp": 1500, "supplier_stock": 200, "moq": 80}
    assert ab.paid_reasons(ok, True, False, 2) == [], "negative control: a clean lot passes"
    bad = [({**ok, "margin_gbp": 99}, True, False, 2), ({**ok, "margin_gbp": 100, "lot_total_gbp": 1700}, True, False, 2),
           ({**ok, "supplier_stock": 159}, True, False, 2), (ok, True, True, 2), (ok, True, None, 2), (ok, True, False, 1), (ok, True, False, None),
           (ok, False, False, 2), (ok, None, False, 2), ({**ok, "moq": None}, True, False, 2), ({}, True, False, 2)]
    for args in bad:
        assert ab.paid_reasons(*args), args
    assert ab.paid_reasons({**ok, "margin_gbp": 100, "lot_total_gbp": 1666}, True, False, 2) == [], "exactly GBP 100 and 6.0% pass"


def test_the_real_pricing_files_yield_an_eligibility_list_and_missing_files_yield_none(tmp_path):
    top = tmp_path / "top.csv"
    top.write_text("store_id,brand,mpn,moq,lot_total_inc_vat_gbp,margin_per_moq_order_gbp,margin_pct_of_lot,supplier_stock\n"
                   "1,A,a,10,1000,120,12,40\n2,B,b,10,1000,120,12,40\n3,C,c,10,1000,90,9,40\n", encoding="utf-8")
    risky = tmp_path / "risky.csv"
    risky.write_text("store_id,why\n2,volatile price\n", encoding="utf-8")
    assert set(ab.load_paid_eligibility(top, risky)) == {"1"}, "2 is risky, 3 has margin under 100"
    assert ab.load_paid_eligibility(top, tmp_path / "nope.csv") == {} and ab.load_paid_eligibility(tmp_path / "nope.csv", risky) == {}


def test_only_exact_own_brand_terms_may_be_built_as_keywords():
    brands = ["envision connect", "envision-connect", "envisionconnect"]
    assert ab.keyword_allowed("[Envision  Connect]", brands) and ab.keyword_allowed('"envisionconnect"', brands)
    for term in ("logitech m185", "m185 bulk", "wholesale printers", "envision connect cheap", "", None):
        assert not ab.keyword_allowed(term, brands), term


def test_no_product_keyword_is_built_and_class_stats_feed_the_rise_gate(tmp_path):
    import ads_engine
    assert ads_engine.keywords("Logitech M185 Wireless Mouse", "M185") == [] and ads_engine.keywords("x", "123") == []
    from datetime import datetime, timezone
    now = datetime(2026, 12, 10, tzinfo=timezone.utc)
    rows = [{"order_id": f"O{i}", "ad_class": "shopping", "click_id": f"c{i}", "paid_utc": "2026-11-01T00:00:00Z", "delivered_utc": "2026-11-05T00:00:00Z"} for i in range(10)]
    rows += [{**rows[0], "order_id": "dup-click"}, {**rows[1], "order_id": "O1"}, {**rows[2], "order_id": "rev", "click_id": "cx", "reversed_utc": "2026-11-20T00:00:00Z"},
             {**rows[3], "order_id": "unpaid", "click_id": "cy", "paid_utc": None}, {**rows[4], "order_id": "future", "click_id": "cz", "delivered_utc": "2027-01-01T00:00:00Z"}]
    st = ab.class_stats(rows, {"shopping": {"clicks": 500}, "9": {"clicks": 7, "class": "shopping"}}, now)
    assert st["shopping"] == {"delivered_orders": 10, "clicks": 507}, "duplicates, reversed, unpaid and future-delivered orders are not counted"
    assert ab.bid_eur("shopping", 140, **{"delivered_orders": 10, "clicks": 507}) != ab.bid_eur("shopping", 140), "negative control: ten orders move the bid"


def test_a_risky_or_top_file_without_its_columns_fails_closed(tmp_path):
    top, risky = tmp_path / "t.csv", tmp_path / "r.csv"
    top.write_text("store_id,moq,lot_total_inc_vat_gbp,margin_per_moq_order_gbp,supplier_stock\n1,10,1000,120,40\n", encoding="utf-8")
    risky.write_text("store_id,why\n", encoding="utf-8")
    assert set(ab.load_paid_eligibility(top, risky)) == {"1"}, "negative control: a header-only risky file with its store_id column is a valid empty list"
    risky.write_text("id,why\n1,x\n", encoding="utf-8")
    assert ab.load_paid_eligibility(top, risky) == {}
    risky.write_text("store_id,why\n", encoding="utf-8")
    top.write_text("store_id,moq\n1,10\n", encoding="utf-8")
    assert ab.load_paid_eligibility(top, risky) == {}


def test_class_stats_reads_the_real_perf_shape_and_shopping_stays_at_the_start_share_without_its_own_clicks():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 10, tzinfo=timezone.utc)
    rows = [{"order_id": f"O{i}", "ad_class": "shopping", "click_id": f"c{i}", "paid_utc": "2026-11-01T00:00:00Z", "delivered_utc": "2026-11-05T00:00:00Z"} for i in range(12)]
    perf = {0: {"store_id": "0", "clicks": 40.0, "cost": 8.0}, 7: {"store_id": "7", "clicks": 900.0, "cost": 50.0}}   # read_perf_checked: int keys, no class field
    st = ab.class_stats(rows, perf, now)
    assert st["own_name"]["clicks"] == 40.0 and st["shopping"] == {"delivered_orders": 12, "clicks": 0}
    assert ab.bid_eur("shopping", 140, **st["shopping"]) == 0.077, "12 orders but no readable Shopping clicks: the start share stands (fail safe)"
