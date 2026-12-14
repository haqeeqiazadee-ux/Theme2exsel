"""R44 (founder, 3 Dec 2026): ads and website always show the same price. The ads engine reads the live store page at every run; the
hourly watchdog compares page, ad text, feed endpoint and Merchant diagnostics. Each rule has a negative control."""
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))
sys.path.insert(0, str(DYN.parents[1]))
sys.path.insert(0, str(DYN.parents[3] / "scripts" / "cloud"))

import ads_engine as ae  # noqa: E402
import ad_copy as ac  # noqa: E402
import ad_copy as ac  # noqa: E402
import live_price as lp  # noqa: E402
import price_gate as pg  # noqa: E402
import price_watchdog as pw  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
URL = "https://envision-connect.com/product/xerox-toner-006r04377-black/"


def page(unit_ex="178.24", unit_inc="213.89", moq=4, lot_ex="712.96", lot_inc="855.56", sku="006R04377", ld_price=None, ld_qty=None, css=True, omit_qty=False, omit_sku=False, note=True):
    ld = {"@context": "https://schema.org", "@graph": [{"@type": "OnlineStore"}, {"@type": "Product", **({} if omit_sku else {"sku": sku}), "offers": {
        "@type": "Offer", "price": ld_price or lot_inc.replace(",", ""), "priceCurrency": "GBP",
        "priceSpecification": {"@type": "UnitPriceSpecification", "price": ld_price or lot_inc.replace(",", ""), "priceCurrency": "GBP",
                               "valueAddedTaxIncluded": True, **({} if omit_qty else {"eligibleQuantity": {"@type": "QuantitativeValue", "minValue": ld_qty or moq}})}}}]}
    amt = lambda v: f'<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">&pound;</span>{v}</bdi></span>'  # noqa: E731
    return ((".t2x-price__main{color:red}" if css else "") + f'<script type="application/ld+json">{json.dumps(ld)}</script>'
            f'<div class="t2x-price t2x-price--net_plus_vat"><span class="t2x-price__main">{amt(unit_ex)} excl. VAT</span> '
            f'<span class="t2x-price__line t2x-price__line--vat">VAT {amt("35.65")}</span> '
            f'<span class="t2x-price__line t2x-price__line--gross">Total incl. VAT {amt(unit_inc)}</span></div>'
            + (f'<p class="v2price__moq bb__note">Minimum order: {moq} units, total £{lot_inc} incl. VAT (£{lot_ex} excl. VAT)</p>' if note else ""))


ENQUIRY = '<div class="price">Price on enquiry</div><p>Ask for a quote and we reply with trade pricing. Minimum order: 12 units</p>'


DESC = lambda d: "desc"


def FP(d):
    return pg.fingerprint(d["store_id"], d.get("url", ""), DESC(d))


def decision(sid=73510, price=178.24, moq=4, sku="006R04377", include=True):
    return {"store_id": sid, "sku": sku, "upi": "U-" + sku, "name": "Xerox B310 Toner", "url": URL + "?utm_source=google", "price_ex": price, "moq": moq,
            "order_ex": round(price * moq, 2), "include": include, "reasons": [], "segment": "trade_it", "google": "G1", "meta": "M3",
            "chatgpt": "C1", "tag": "t", "stock": 20, "image": "https://x/i.jpg", "item_id": sku, "route": "EU", "contribution": 100.0,
            "target_cpa": 70.0, "max_cpc": 1.0, "demand": {"monthly_sold": 50, "units_30d": 9, "rank_drops_30": 5, "sales_rank": 1},
            "google_perf": {"clicks": 0, "cost": 0, "conversions": 0, "avg_cpc": 0}, "plan": "p"}


def fetcher(body):
    return lambda url: body if isinstance(body, str) else body(url)


# ---------- the parser ----------
def test_the_page_figures_are_read_exactly_as_printed():
    f = lp.parse_page(page())
    assert (f.unit_ex, f.unit_inc, f.moq, f.lot_ex, f.lot_inc, f.sku) == (Decimal("178.24"), Decimal("213.89"), 4, Decimal("712.96"), Decimal("855.56"), "006R04377")


def test_a_lot_over_a_thousand_pounds_and_a_css_rule_naming_the_class_are_handled():
    f = lp.parse_page(page("69.12", "82.94", 15, "1,036.80", "1,244.10", css=True))
    assert (f.lot_ex, f.lot_inc) == (Decimal("1036.80"), Decimal("1244.10"))


@pytest.mark.parametrize("body", [
    "", None, ENQUIRY, "<html>no price here</html>",
    page(ld_price="999.99"),                      # the JSON-LD price and the printed total disagree
    page(ld_qty=9),                               # the JSON-LD quantity and the printed minimum disagree
    page(omit_qty=True),                          # the JSON-LD carries no quantity: the MOQ cannot be cross-checked, so no price
    page(lot_ex="700.00"),                        # unit x MOQ != printed lot
    page(lot_inc="900.00", ld_price="900.00"),    # incl-VAT unit x MOQ != printed lot
    page(unit_ex="0.00", unit_inc="0.00", lot_ex="0.00", lot_inc="0.00"),
])
def test_negative_control_an_unreadable_or_inconsistent_page_gives_no_price(body):
    assert lp.parse_page(body) is None


def one_unit(**kw):   # a one-unit listing prints no "Minimum order" line and its JSON-LD carries no quantity
    return page("622.29", "746.75", 1, "622.29", "746.75", omit_qty=True, note=False, **kw)


def test_a_one_unit_listing_is_read_with_the_unit_as_the_lot():
    f = lp.parse_page(one_unit())
    assert (f.moq, f.lot_ex, f.lot_inc) == (1, Decimal("622.29"), Decimal("746.75"))
    d = decision(price=622.29, moq=1)
    assert pg.live_price_gate([d], fetcher(one_unit()))["ok"] == 1 and d["order_ex"] == 622.29


def test_negative_control_a_missing_minimum_order_line_on_a_multi_unit_listing_is_not_read_as_one_unit():
    assert lp.parse_page(page(note=False, ld_qty=4)) is None, "the JSON-LD says 4: refuse"
    d = decision(moq=4)   # JSON-LD silent too: read as one unit, which the store record (MOQ 4) contradicts
    out = pg.live_price_gate([d], fetcher(page(note=False, omit_qty=True)))
    assert d["include"] is False and out["paused_n"] == 1, "unreadable (the JSON-LD lot price is not the unit) or a MOQ disagreement: paused either way"


def test_the_page_sku_is_the_part_number_and_matches_the_stores_punctuation_free_sku():
    d = decision(sku="0100301400")
    assert pg.live_price_gate([d], fetcher(page(sku="010-03014-00")))["ok"] == 1 and lp.norm("3JA30AE#LS1") == "3ja30aels1"
    d2 = decision(sku="0100301499")
    assert pg.live_price_gate([d2], fetcher(page(sku="010-03014-00")))["wrong_page"] == 1


def test_a_large_lot_with_penny_rounded_unit_figures_is_read_not_falsely_paused():
    # 40 units: unit 15.26 ex x 40 = 610.40 but the shop prints 610.50 (its unit is 15.2625 before rounding): within 0.005 x MOQ + 0.02
    f = lp.parse_page(page("15.26", "18.31", 40, "610.50", "732.40", ld_price="732.40"))
    assert f is not None and f.moq == 40
    assert lp.parse_page(page("15.26", "18.31", 40, "612.00", "732.40", ld_price="732.40")) is None, "negative control: a real disagreement is still refused"


def test_a_fetch_failure_is_not_a_price():
    def boom(_):
        raise TimeoutError("x")
    figs, why = lp.read_live(URL, boom)
    assert figs is None and "not fetched" in why and "TimeoutError" in why


# ---------- the engine gate ----------
@pytest.mark.parametrize("upi", ["", "  ", None])
def test_a_product_with_no_upi_is_not_advertised_and_its_page_is_not_read(upi):
    d = decision()
    d["upi"] = upi

    def fetch(url):
        raise AssertionError("page read for a product with no identity")

    out = pg.live_price_gate([d], fetch)
    assert not d["include"] and out["no_upi"] == 1 and out["checked"] == 0 and out["paused_ids"] == [73510]


def test_r45_a_price_change_between_runs_never_changes_the_ad_text():
    d1 = decision(price=178.24)
    pg.live_price_gate([d1], fetcher(page()))
    row1 = ae.google_row(d1, d1["sku"])
    # Set Prices re-priced the store between runs: the page and the record now say 178.30 (and the MOQ moved too)
    d2 = decision(price=178.30)
    pg.live_price_gate([d2], fetcher(page("178.30", "213.96", 4, "713.20", "855.84", ld_price="855.84")))
    row2 = ae.google_row(d2, d2["sku"])
    d3 = decision(price=59.99, moq=9)
    pg.live_price_gate([d3], fetcher(page("59.99", "71.99", 9, "539.91", "647.89", ld_price="647.89", ld_qty=9)))
    row3 = ae.google_row(d3, d3["sku"])
    assert row1[8:10] == row2[8:10] == row3[8:10], "headlines and descriptions are byte-identical across price and MOQ changes"
    assert row1[2] == row2[2] == row3[2] == "TRUE"
    assert ae.ad_text_of(d1) == ae.ad_text_of(d2) == ae.ad_text_of(d3)


def test_negative_control_a_stale_store_record_against_a_changed_page_pauses_the_group():
    d = decision(price=178.24)   # the record still says 178.24
    out = pg.live_price_gate([d], fetcher(page("178.30", "213.96", 4, "713.20", "855.84", ld_price="855.84")))
    assert d["include"] is False and out["price_differs"] == 1 and "disagree" in d["reasons"][-1]
    assert ae.google_row(d, d["sku"])[2] == "FALSE", "the control row tells the Ads script to pause this group"


def test_a_penny_of_rounding_between_record_and_page_is_not_a_mismatch():
    d = decision(price=178.23)
    out = pg.live_price_gate([d], fetcher(page()))
    assert d["include"] is True and out["ok"] == 1 and d["price_ex"] == 178.24, "the page's printed figure wins"


@pytest.mark.parametrize("body,key", [(ENQUIRY, "unreadable"), (page(sku="OTHER-SKU"), "wrong_page"), (page(omit_sku=True), "wrong_page"), (page(moq=6, lot_ex="1069.44", lot_inc="1283.34", ld_price="1283.34", unit_inc="213.89"), None)])
def test_negative_control_unreadable_wrong_or_moq_changed_pages_pause_the_group(body, key):
    d = decision()
    out = pg.live_price_gate([d], fetcher(body))
    assert d["include"] is False and out["paused_n"] == 1
    if key:
        assert out[key] == 1


def test_a_store_record_with_no_sku_cannot_prove_the_page_is_its_product():
    d = decision(sku="")
    out = pg.live_price_gate([d], fetcher(page()))
    assert d["include"] is False and out["wrong_page"] == 1


def test_each_worker_thread_gets_its_own_http_session(monkeypatch):
    import threading
    import requests
    made = []

    class S:
        def __init__(self):
            self.headers = {}
            made.append(threading.get_ident())

        def get(self, url, timeout):
            class R:
                text = "x"
                def raise_for_status(self): pass  # noqa: E704
            return R()
    monkeypatch.setattr(requests, "Session", S)
    fetch = pg.make_fetcher()
    threads = [threading.Thread(target=lambda: (fetch("u"), fetch("u"))) for _ in range(3)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(made) == 3 and len(set(made)) == 3, "one session per thread, reused within the thread"


def test_an_unfetchable_page_pauses_the_group_and_is_reported():
    d = decision()

    def boom(_):
        raise ConnectionError("down")
    out = pg.live_price_gate([d], boom)
    assert d["include"] is False and out["unreadable"] == 1 and out["paused_ids"] == [73510]


def test_products_already_excluded_are_not_fetched_and_stay_excluded():
    d = decision(include=False)
    calls = []
    out = pg.live_price_gate([d], lambda u: calls.append(u) or page())
    assert calls == [] and out["checked"] == 0 and d["include"] is False and not d.get("live")


def test_the_meta_price_is_the_pages_printed_unit_figure_incl_vat_and_only_live_items_reach_the_feed():
    d = decision()
    pg.live_price_gate([d], fetcher(page()))
    assert ae.meta_row(d)[5] == "213.89 GBP", "the page's own incl-VAT unit figure, not price x 1.2 (213.888)"
    src = (DYN / "ads_engine.py").read_text(encoding="utf-8")
    assert 'if d.get("live") and d["image"]' in src


# ---------- holds and the watchdog heartbeat ----------
def test_the_hold_list_stops_only_the_listed_products(tmp_path):
    a, b = decision(1), decision(2)
    f = tmp_path / pg.HOLD_NAME
    f.write_text(json.dumps({"items": {"1": "feed price differs"}}), encoding="utf-8")
    st = pg.apply_price_holds([a, b], f)
    assert a["include"] is False and "parity hold" in a["reasons"][-1] and b["include"] is True and st == {"state": "holds", "held": 1}


def test_no_hold_file_means_no_holds_but_a_corrupt_one_holds_everything(tmp_path):
    a = decision(1)
    assert pg.apply_price_holds([a], tmp_path / "none.json")["state"] == "none" and a["include"] is True
    bad = tmp_path / pg.HOLD_NAME
    bad.write_text("{not json", encoding="utf-8")
    st = pg.apply_price_holds([a], bad)
    assert a["include"] is False and st["state"] == "unreadable"


@pytest.mark.parametrize("doc,paused", [
    (None, True),                                                               # no receipt
    ({"utc": (NOW - timedelta(hours=1)).isoformat(), "status": "ok", "held": 0, "validated_fp": [FP(decision())]}, False),   # fresh and clean
    ({"utc": (NOW - timedelta(hours=1)).isoformat(), "status": "diffs"}, True),   # diffs but no matching hold list on disk: nothing advertises (matching list: see the hold-list test)
    ({"utc": (NOW - timedelta(hours=4)).isoformat(), "status": "ok"}, True),    # stale
    ({"utc": (NOW + timedelta(hours=2)).isoformat(), "status": "ok"}, True),    # wrong clock
    ({"utc": (NOW - timedelta(hours=1)).isoformat(), "status": "error"}, True),  # did not finish
    ({"utc": (NOW - timedelta(hours=1)).isoformat(), "status": "source_unreadable"}, True),  # a source could not be read: not clean, even with the hold file absent
    ({"utc": "garbage", "status": "ok"}, True),
])
def test_once_required_nothing_advertises_unless_the_watchdog_ran_cleanly_in_3h(tmp_path, doc, paused):
    f = tmp_path / pg.WATCHDOG_NAME
    if doc is not None:
        f.write_text(json.dumps(doc), encoding="utf-8")
    d = decision()
    st = pg.watchdog_gate([d], True, f, NOW, DESC)
    assert (d["include"] is False) == paused and st["required"] is True


def test_negative_control_the_watchdog_gate_does_nothing_while_not_required(tmp_path):
    d = decision()
    assert pg.watchdog_gate([d], False, tmp_path / "missing.json", NOW, DESC) == {"required": False} and d["include"] is True


# ---------- the watchdog ----------
def control_row(sid="73510", price_text=None, include="TRUE"):
    d = decision(int(sid))
    pg.live_price_gate([d], fetcher(page()))
    row = ae.google_row(d, d["sku"])
    desc = row[9] if price_text is None else price_text
    return {"store_id": sid, "include": include, "final_url": URL + "?utm_source=google", "headlines": row[8], "descriptions": desc}


def feed_csv(price):
    return f"id\ttitle\tprice\n006R04377\tToner\t{price} GBP\n"


def test_a_clean_hour_has_no_diffs():
    r = pw.run([control_row()], fetcher(page()), {}, NOW)
    assert r["status"] == "ok" and r["held"] == 0 and r["advertised"] == 1 and r["feed"]["state"] == "not_configured"


def test_r45_a_repriced_page_does_not_touch_a_price_free_ad_but_a_price_in_the_ad_text_holds_the_group():
    moved = fetcher(page("178.30", "213.96", 4, "713.20", "855.84", ld_price="855.84"))
    r = pw.run([control_row()], moved, {}, NOW)
    assert r["status"] == "ok" and r["held"] == 0, "the page price moved: the ad carries no price, nothing to disagree"
    for text in ("\u00a3178.24 ex VAT each, minimum 4 units|x", "Trade lots, 10% below Amazon|x", "From 99 pounds|x", "EUR 5 a unit|x"):
        bad = pw.run([control_row(price_text=text)], fetcher(page()), {}, NOW)
        assert bad["status"] == "diffs" and bad["ad_text_diffs"] == 1 and "carries a price" in bad["items"]["73510"], text
    head = control_row()
    head["headlines"] = head["headlines"] + "|Only \u00a3178 Each"
    assert pw.run([head], fetcher(page()), {}, NOW)["items"]["73510"].startswith("ad text carries a price"), "headlines are checked too"


def test_an_advertised_page_that_cannot_be_read_holds_the_group():
    r = pw.run([control_row()], fetcher(ENQUIRY), {}, NOW)
    assert r["status"] == "diffs" and r["page_unreadable"] == 1 and "cannot be confirmed" in r["items"]["73510"]


def test_rows_that_are_not_advertised_are_not_checked():
    r = pw.run([control_row(include="FALSE"), {"store_id": "#end", "include": ""}], fetcher(ENQUIRY), {}, NOW)
    assert r["status"] == "ok" and r["advertised"] == 0


def test_the_feed_must_carry_the_pages_lot_price_incl_vat_full_and_canary():
    cfg = {"price_watchdog": {"feed_url": "https://envision-connect.com/feed/merchant"}}
    good = lambda u: page() if "/product/" in u else feed_csv("855.56")  # noqa: E731
    assert pw.run([control_row()], good, cfg, NOW)["status"] == "ok"
    bad = lambda u: page() if "/product/" in u else feed_csv("855.50")  # noqa: E731
    r = pw.run([control_row()], bad, cfg, NOW)
    assert r["status"] == "diffs" and "feed" in r["items"]["73510"]
    canary_only = lambda u: page() if "/product/" in u else feed_csv("855.56" if "set=canary" not in u else "1.00")  # noqa: E731
    assert pw.run([control_row()], canary_only, cfg, NOW)["status"] == "diffs"


def test_an_unreadable_source_takes_status_precedence_over_a_page_diff():
    cfg = {"price_watchdog": {"feed_url": "https://envision-connect.com/feed/merchant"}}
    r = pw.run([control_row()], lambda u: ENQUIRY if "/product/" in u else "<html>503</html>", cfg, NOW)   # page unreadable AND feed unreadable
    assert r["status"] == "source_unreadable" and "73510" in r["items"]


def test_an_advertised_item_missing_from_the_feed_is_a_diff_and_an_unreadable_feed_is_reported_not_matched():
    cfg = {"price_watchdog": {"feed_url": "https://envision-connect.com/feed/merchant"}}
    other = lambda u: page() if "/product/" in u else "id\tprice\nOTHER\t1.00 GBP\n"  # noqa: E731
    assert pw.run([control_row()], other, cfg, NOW)["items"]["73510"] == "advertised item is not in the feed"
    junk = lambda u: page() if "/product/" in u else "<html>503</html>"  # noqa: E731
    r = pw.run([control_row()], junk, cfg, NOW)
    assert r["status"] == "source_unreadable" and r["feed"]["state"] == "unreadable" and r["unread_sources"] == ["feed"]
    assert list(r["items"]) == ["73510"] and "source unreadable" in r["items"]["73510"], "fail closed: every advertised item is held while a configured source cannot be read"
    # negative control: a clean feed holds nothing
    ok = lambda u: page() if "/product/" in u else feed_csv("855.56")  # noqa: E731
    assert pw.run([control_row()], ok, cfg, NOW)["held"] == 0


def test_the_canary_is_a_subset_so_an_item_absent_from_it_is_not_a_diff_but_a_wrong_canary_price_is():
    cfg = {"price_watchdog": {"feed_url": "https://envision-connect.com/feed/merchant"}}
    def feed(u):
        if "/product/" in u:
            return page()
        return "id\tprice\nOTHER\t1.00 GBP\n" if "set=canary" in u else feed_csv("855.56")
    assert pw.run([control_row()], feed, cfg, NOW)["status"] == "ok"


def write_diag(f, items, at=NOW, raw=None):
    import os
    f.write_text(raw if raw is not None else json.dumps({"exported_utc": at.isoformat(), "items": items}), encoding="utf-8")
    os.utime(f, (at.timestamp(), at.timestamp()))


def test_merchant_center_price_issues_hold_the_item_other_issues_do_not(tmp_path):
    f = tmp_path / "diag.json"
    write_diag(f, [{"id": "006R04377", "issue": "Mismatched value (page and feed): price"}, {"id": "ZZZ", "issue": "price"}])
    r = pw.run([control_row()], fetcher(page()), {}, NOW, f)
    assert r["items"] == {"73510": "Merchant Center reports a price issue"}, "mapped by the item id; ids that are not advertised are ignored"
    write_diag(f, [{"id": "006R04377", "issue": "Missing image"}])
    assert pw.run([control_row()], fetcher(page()), {}, NOW, f)["status"] == "ok"
    write_diag(f, [])   # the explicit 'no issues' export is clean
    assert pw.run([control_row()], fetcher(page()), {}, NOW, f)["status"] == "ok"


@pytest.mark.parametrize("raw", ["{{{", "[]", "{}", '{"items": []}', '{"exported_utc": "2026-12-20T11:00:00Z", "items": {}}',
                                 '{"exported_utc": "2026-12-20T11:00:00", "items": []}',          # no time zone
                                 '{"exported_utc": "2026-12-20T11:00:00Z", "items": [{"id": "A"}]}',   # a row without an issue column
                                 "id,issue\n", "foo,bar\n1,2\n", "just one line"])
def test_a_malformed_or_truncated_merchant_export_is_unreadable_never_clean(tmp_path, raw):
    f = tmp_path / "diag.json"
    write_diag(f, None, raw=raw)
    assert pw.check_merchant(f, NOW) == ({}, "unreadable")


def test_a_csv_export_with_rows_and_the_right_columns_is_read(tmp_path):
    f = tmp_path / "diag.csv"
    write_diag(f, None, raw="id,issue\n006R04377,Price mismatch\n")
    assert pw.check_merchant(f, NOW) == ({"006r04377": "Merchant Center reports a price issue"}, "ok")


def test_a_stale_or_unreadable_merchant_export_is_reported_never_taken_as_clean(tmp_path):
    f = tmp_path / "diag.json"
    write_diag(f, [], at=NOW - timedelta(hours=30))
    assert pw.run([control_row()], fetcher(page()), {}, NOW, f)["merchant"]["state"] == "stale"
    write_diag(f, None, raw="{{{")
    r = pw.run([control_row()], fetcher(page()), {}, NOW, f)
    assert r["merchant"]["state"] == "unreadable" and r["status"] == "source_unreadable" and r["held"] == 1
    # a configured path with no file is not a clean result either; an unset path is simply not configured
    assert pw.run([control_row()], fetcher(page()), {}, NOW, tmp_path / "gone.json")["merchant"]["state"] == "unreadable"
    assert pw.run([control_row()], fetcher(page()), {}, NOW, None)["merchant"]["state"] == "not_configured"


def test_a_future_dated_export_inside_a_fresh_file_is_stale(tmp_path):
    f = tmp_path / "diag.json"
    write_diag(f, [], at=NOW)   # file time is fine, but the export claims to be from the future
    f.write_text(json.dumps({"exported_utc": (NOW + timedelta(days=30)).isoformat(), "items": []}), encoding="utf-8")
    assert pw.check_merchant(f, NOW) == ({}, "stale")


@pytest.mark.parametrize("armed,republish_ok,halt_ok,held,expect", [
    (True, True, True, 1, "republished"),      # armed: the hold is published at once
    (True, False, True, 1, "halted"),          # the republish failed: the pilot is halted through control_meta
    (True, False, False, 1, "halt_failed"),    # neither worked: reported loudly (exit 3)
    (False, True, True, 1, "unarmed"),         # unarmed: nothing is published as a go, so nothing to retract
    (True, True, True, 0, ""),                 # no parity failure: nothing to do
])
def test_a_detected_parity_failure_is_published_or_the_pilot_is_halted(armed, republish_ok, halt_ok, held, expect):
    calls = []

    def halt(why):
        calls.append(("halt", why))
        if not halt_ok:
            raise RuntimeError("sheets down")
    assert pw.enforce(held, armed, lambda: calls.append("pub") or republish_ok, halt) == expect
    assert ("halt" in [c[0] if isinstance(c, tuple) else c for c in calls]) == (expect in ("halted", "halt_failed"))


def test_a_republish_that_raises_also_halts():
    def boom():
        raise OSError("x")
    halted = []
    assert pw.enforce(1, True, boom, halted.append) == "halted" and halted


def test_the_watchdogs_hold_list_is_exactly_what_the_engine_consumes(tmp_path):
    r = pw.run([control_row()], fetcher(ENQUIRY), {}, NOW)
    pw.write_outputs(r, tmp_path)
    d, other = decision(73510), decision(1)
    st = pg.apply_price_holds([d, other], tmp_path / pg.HOLD_NAME)
    assert d["include"] is False and other["include"] is True and st["held"] == 1
    last = json.loads((tmp_path / pg.WATCHDOG_NAME).read_text(encoding="utf-8"))
    assert last["status"] == "diffs" and "items" not in last, "the heartbeat receipt carries counts only"
    assert not list(tmp_path.glob("*.tmp")), "written atomically"


# ---------- the engine run, end to end ----------
def _run_engine(monkeypatch, tmp_path, body, cfg_extra=None):
    cfg = json.loads(ae.CFG_PATH.read_text(encoding="utf-8")) | (cfg_extra or {}) | {"spreadsheet_id": "SID"}
    published = {}
    monkeypatch.setattr(ae, "HERE", tmp_path)
    monkeypatch.setattr(ae, "load_cfg", lambda: cfg)
    monkeypatch.setattr(ae.moq_sync, "moq_load_env", lambda: None)
    monkeypatch.setattr(ae, "sheets", lambda: object())
    monkeypatch.setattr(ae, "read_perf_checked", lambda *a, **k: ({}, None))
    monkeypatch.setattr(ae, "ad_list", lambda c: (None, set(), "list"))
    monkeypatch.setattr(ae, "universe", lambda *a, **k: {73510: "trade_it"})
    monkeypatch.setattr(ae, "certified_ids", lambda c: set())
    monkeypatch.setattr(ae, "latest_plan_rows", lambda h: {73510: {"verdict": "price", "moq": 4, "margin_total": 400, "supplier_location": "EU",
                                                                    "engine": {"signals": {"monthly_sold": 50}}, "_plan": "p"}})
    monkeypatch.setattr(ae, "store_read", lambda ids: {73510: {"sku": "006R04377", "name": "Xerox Toner", "url": URL, "status": "publish", "price": "178.24",
                                                              "stock": 40, "moq": "4", "enquiry_only": False, "image": "https://x/i.jpg", "tags": [], "category": "Toner Cartridges"}})
    monkeypatch.setattr(ae.price_gate, "make_fetcher", lambda: fetcher(body))
    monkeypatch.setattr(ae, "attach_upi", lambda ds, pages: [d.update(upi="U1") for d in ds] and {"resolved": len(ds)})
    monkeypatch.setattr(ae, "publish_control", lambda svc, sid, tabs, *a, **k: published.update(dict(tabs)) or (["google_control"], []))
    monkeypatch.setattr(ae, "sync_tags", lambda *a, **k: {})
    monkeypatch.setattr(ae.sys, "argv", ["ads_engine.py", "--execute"])
    ae.main()
    receipt = json.loads(next((tmp_path / "runs").glob("engine_*.json")).read_text(encoding="utf-8"))["receipt"]
    return published, receipt


def test_engine_run_publishes_price_free_copy_and_pauses_a_group_whose_page_cannot_be_read(monkeypatch, tmp_path):
    pub, rec = _run_engine(monkeypatch, tmp_path, page())
    row = pub["google_control"][1]
    assert rec["live_price"]["ok"] == 1 and not lp.carries_price(row[8] + "|" + row[9]) and "Bulk Lots Only, Not Singles" in row[8]
    # negative control: same run, the page is now unreadable
    tmp2 = tmp_path / "b"
    tmp2.mkdir()
    pub2, rec2 = _run_engine(monkeypatch, tmp2, ENQUIRY)
    assert pub2["google_control"][1][2] == "FALSE" and rec2["live_price"]["unreadable"] == 1
    assert "live page price unreadable" in pub2["google_control"][1][10]


def test_engine_run_with_the_watchdog_required_and_absent_advertises_nothing(monkeypatch, tmp_path):
    pub, rec = _run_engine(monkeypatch, tmp_path, page(), {"price_watchdog_required": True})
    assert pub["google_control"][1][2] == "FALSE" and rec["live_price"]["watchdog"]["ok"] is False


def _hold(tmp_path, utc, items):
    (tmp_path / pg.HOLD_NAME).write_text(json.dumps({"generated_utc": utc, "items": items}), encoding="utf-8")


def test_a_diffs_receipt_needs_the_matching_hold_list_or_nothing_advertises(tmp_path):
    utc = (NOW - timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    receipt = {"utc": utc, "status": "diffs", "held": 1, "validated_fp": [FP(decision())]}
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps(receipt), encoding="utf-8")
    f = tmp_path / pg.WATCHDOG_NAME
    d = decision()
    assert pg.watchdog_gate([d], True, f, NOW, DESC)["ok"] is False and d["include"] is False, "hold file absent"
    for bad in ({"73510": "x", "2": "y"}, {}):      # wrong count
        d = decision()
        _hold(tmp_path, utc, bad)
        assert pg.watchdog_gate([d], True, f, NOW, DESC)["ok"] is False
    d = decision()
    _hold(tmp_path, "2026-01-01T00:00:00Z", {"73510": "x"})   # another run's list
    assert pg.watchdog_gate([d], True, f, NOW, DESC)["ok"] is False
    d = decision()
    _hold(tmp_path, utc, {"73510": "x"})                      # negative control: the matching list passes the gate (the item itself is then held by apply_price_holds)
    assert pg.watchdog_gate([d], True, f, NOW, DESC)["ok"] is True


class _Svc:
    def __init__(self, vals):
        self.vals = vals

    def spreadsheets(self):
        return self

    def values(self):
        return self

    def get(self, **kw):
        return self

    def execute(self):
        return {"values": self.vals}


HEAD = ["store_id", "campaign", "include", "final_url", "descriptions", "generation"]


@pytest.mark.parametrize("vals", [
    [],                                                                             # empty sheet
    [HEAD],                                                                         # header only: no trailer
    [HEAD, ["1", "G1", "TRUE", "u", "d", "g1"]],                                    # product rows, no '#end' (truncated)
    [HEAD, ["1", "G1", "TRUE", "u", "d", "g1"], ["#end", "", "", "", "", "g2"]],    # rows from another publish
    [["a", "b"], ["#end", "g"]],                                                    # no valid header
])
def test_an_empty_truncated_or_mixed_google_control_is_an_error_not_nothing_advertised(vals):
    with pytest.raises(ValueError):
        pw.read_control(_Svc(vals), "SID")


def test_negative_control_a_complete_snapshot_reads_and_an_empty_complete_one_advertises_nothing():
    rows = pw.read_control(_Svc([HEAD, ["1", "G1", "TRUE", "u", "d", "g1"], ["#end", "", "", "", "", "g1"]]), "SID")
    assert [r["store_id"] for r in rows] == ["1"]
    assert pw.read_control(_Svc([HEAD, ["#end", "", "", "", "", "g1"]]), "SID") == []


@pytest.mark.parametrize("doc,hold", [
    ({"status": "diffs", "held": 0}, {}),                          # diffs reported but zero held and an empty matching list
    ({"status": "ok", "held": 2}, {"1": "x", "2": "y"}),           # clean status with held items
    ({"status": "diffs", "held": "1"}, {"73510": "x"}),            # non-integer held count
    ({"status": "diffs", "held": True}, {"73510": "x"}),           # bool is not a count
    ({"status": "ok"}, None),                                      # no held field at all
    ({"status": "ok", "held": 0, "naive": True}, None),            # time zone missing
])
def test_malformed_or_inconsistent_receipts_fail_closed_without_raising(tmp_path, doc, hold):
    utc = (NOW - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if doc.pop("naive", False):
        utc = (NOW - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S")
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps({"utc": utc, **doc}), encoding="utf-8")
    if hold is not None:
        _hold(tmp_path, utc, hold)
    d = decision()
    st = pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)
    assert st["ok"] is False and d["include"] is False


def test_negative_control_a_clean_receipt_with_an_integer_zero_held_count_passes(tmp_path):
    utc = (NOW - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps({"utc": utc, "status": "ok", "held": 0, "validated_fp": [FP(decision())]}), encoding="utf-8")
    d = decision()
    assert pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)["ok"] is True and d["include"] is True


@pytest.mark.parametrize("price", ["855.56 USD", "855.56", "EUR 855.56", "855.56 GBP "[:-1] + "X"])
def test_a_feed_price_without_an_explicit_gbp_currency_makes_the_feed_unusable(price):
    assert pw.parse_feed(f"id\tprice\n006R04377\t{price}\n") is None


def test_negative_control_gbp_feed_rows_parse_with_thousands_separators():
    assert pw.parse_feed("id\tprice\nA\t1,244.10 GBP\n") == {"a": Decimal("1244.10")}


def test_a_merchant_file_or_export_dated_in_the_future_is_stale_with_no_skew_tolerance(tmp_path):
    import os
    f = tmp_path / "diag.json"
    write_diag(f, [])
    base = f.stat().st_mtime
    for ahead in (86400 * 400, 120):   # a year ahead, and two minutes ahead: both refused
        os.utime(f, (base + ahead, base + ahead))
        assert pw.check_merchant(f, NOW) == ({}, "stale")
    os.utime(f, (base, base))           # negative control: dated exactly now is fresh
    assert pw.check_merchant(f, NOW) == ({}, "ok")
    f.write_text(json.dumps({"exported_utc": (NOW + timedelta(minutes=2)).isoformat(), "items": []}), encoding="utf-8")
    os.utime(f, (base, base))
    assert pw.check_merchant(f, NOW) == ({}, "stale")


@pytest.mark.parametrize("issue", ["", "   ", None, 5])
def test_a_merchant_record_without_a_substantive_issue_is_unreadable(tmp_path, issue):
    f = tmp_path / "diag.json"
    write_diag(f, [{"id": "006R04377", "issue": issue}])
    assert pw.check_merchant(f, NOW) == ({}, "unreadable")


@pytest.mark.parametrize("items", [{"73510": ""}, {"73510": "   "}, {"73510": None}, {"73510": 5}, {"": "x"}, {" ": "x"}, ["73510"], "x"])
def test_a_hold_list_with_a_blank_or_non_string_entry_holds_everything_and_never_passes_the_gate(tmp_path, items):
    utc = (NOW - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps({"utc": utc, "status": "diffs", "held": 1}), encoding="utf-8")
    _hold(tmp_path, utc, items)
    d = decision()
    assert pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)["ok"] is False
    d2 = decision()
    assert pg.apply_price_holds([d2], tmp_path / pg.HOLD_NAME)["state"] == "unreadable" and d2["include"] is False


def test_a_future_dated_watchdog_receipt_never_authorises_advertising(tmp_path):
    for ahead in (timedelta(seconds=1), timedelta(minutes=5)):
        (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps({"utc": (NOW + ahead).strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "ok", "held": 0}), encoding="utf-8")
        d = decision()
        assert pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)["ok"] is False


@pytest.mark.parametrize("rid", [5, 73510, None, "", "  "])
def test_a_merchant_record_whose_id_is_not_a_non_blank_string_is_unreadable(tmp_path, rid):
    f = tmp_path / "diag.json"
    write_diag(f, [{"id": rid, "issue": "price"}])
    assert pw.check_merchant(f, NOW) == ({}, "unreadable")


def test_duplicate_feed_ids_with_different_prices_make_the_feed_unusable_identical_ones_do_not():
    N, T = chr(10), chr(9)
    assert pw.parse_feed(f"id{T}price{N}A{T}1.00 GBP{N}A{T}2.00 GBP{N}") is None
    assert pw.parse_feed(f"id{T}price{N}A{T}1.00 GBP{N}a-{T}1.00 GBP{N}") == {"a": Decimal("1.00")}, "negative control: the same price twice is harmless"


def test_a_failure_to_write_the_outputs_still_halts_the_pilot_when_a_diff_was_found(monkeypatch, tmp_path):
    halts = []
    fake_engine = type("E", (), {"load_cfg": staticmethod(lambda: {"spreadsheet_id": "S"}), "sheets": staticmethod(lambda: object()),
                                  "write_control_meta": staticmethod(lambda svc, sid, why, st: halts.append(why)),
                                  "moq_sync": type("M", (), {"moq_load_env": staticmethod(lambda: None)})})
    monkeypatch.setitem(sys.modules, "ads_engine", fake_engine)
    monkeypatch.setattr(pw, "HERE", tmp_path)
    (tmp_path / "EXECUTE_OK").write_text("", encoding="utf-8")
    monkeypatch.setattr(pw, "read_control", lambda svc, sid: [control_row()])
    monkeypatch.setattr(pw.price_gate, "make_fetcher", lambda: fetcher(ENQUIRY))   # page unreadable -> a diff
    def boom(receipt, folder):
        raise PermissionError("disk")
    monkeypatch.setattr(pw, "write_outputs", boom)
    assert pw.main([]) == 3 and halts and "could not be published" in halts[0]
    # negative control: a clean hour whose outputs fail to write does not halt (only reported)
    halts.clear()
    monkeypatch.setattr(pw.price_gate, "make_fetcher", lambda: fetcher(page()))
    assert pw.main([]) == 3 and not halts


def test_one_arming_signal_for_the_engine_and_the_watchdog(tmp_path):
    assert pg.is_armed(tmp_path, {}) is False, "unarmed: neither marker nor flag"
    assert pg.is_armed(tmp_path, {"price_watchdog_required": True}) is True
    (tmp_path / "EXECUTE_OK").write_text("", encoding="utf-8")
    assert pg.is_armed(tmp_path, {}) is True, "EXECUTE_OK alone arms the price rules: the pilot cannot be live while the watchdog is optional"


def test_engine_run_with_execute_ok_present_requires_the_watchdog_without_the_config_flag(monkeypatch, tmp_path):
    (tmp_path / "EXECUTE_OK").write_text("", encoding="utf-8")
    pub, rec = _run_engine(monkeypatch, tmp_path, page())   # price_watchdog_required stays false in the config
    assert pub["google_control"][1][2] == "FALSE" and rec["live_price"]["watchdog"]["required"] is True and rec["live_price"]["watchdog"]["ok"] is False


def _receipt(tmp_path, validated, status="ok", held=0, minutes=5):
    utc = (NOW - timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps({"utc": utc, "status": status, "held": held, "validated_fp": validated}), encoding="utf-8")


def test_a_fresh_receipt_covers_only_the_products_it_validated(tmp_path):
    _receipt(tmp_path, [FP(decision(73510))])
    old, new = decision(73510), decision(99999)
    st = pg.watchdog_gate([old, new], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)
    assert old["include"] is True and new["include"] is False and st["unvalidated"] == 1 and "not yet checked" in new["reasons"][-1]


@pytest.mark.parametrize("validated", [None, "abc", [73510], {}])
def test_a_receipt_without_a_well_formed_validated_list_never_authorises(tmp_path, validated):
    utc = (NOW - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {"utc": utc, "status": "ok", "held": 0}
    if validated is not None:
        doc["validated_fp"] = validated
    (tmp_path / pg.WATCHDOG_NAME).write_text(json.dumps(doc), encoding="utf-8")
    d = decision()
    assert pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)["ok"] is False and d["include"] is False


def test_the_candidate_list_round_trips_and_a_stale_or_future_or_broken_one_is_ignored(tmp_path):
    d = decision()
    pg.live_price_gate([d], fetcher(page()))
    assert pg.write_candidates([d, decision(2, include=False)], tmp_path, NOW, lambda x: "desc") == ""
    rows = pg.read_candidates(tmp_path, NOW)
    assert rows == [{"store_id": "73510", "url": URL, "ad_text": "desc", "fp": pg.fingerprint("73510", URL, "desc")}], "only live-checked, included products; the page url without utm"
    assert pg.read_candidates(tmp_path, NOW + timedelta(hours=4)) == [], "stale"
    assert pg.read_candidates(tmp_path, NOW - timedelta(minutes=1)) == [], "future-dated"
    (tmp_path / pg.CANDIDATES_NAME).write_text("{bad", encoding="utf-8")
    assert pg.read_candidates(tmp_path, NOW) == []


def test_the_watchdog_validates_the_products_the_engine_is_about_to_advertise_before_it_may_advertise_them():
    d = decision(99999)
    pg.live_price_gate([d], fetcher(page()))
    new_row = {"store_id": "99999", "url": URL, "ad_text": ae.ad_text_of(d)}
    r = pw.run([], fetcher(page()), {}, NOW, None, [new_row])
    assert r["validated_ids"] == ["99999"] and r["advertised"] == 1 and r["status"] == "ok"
    bad = pw.run([], fetcher(ENQUIRY), {}, NOW, None, [new_row])
    assert bad["status"] == "diffs" and "99999" in bad["items"], "a candidate whose page cannot be read is held before it ever advertises"
    priced = dict(new_row, ad_text=new_row["ad_text"] + "|Only \u00a39")
    assert "carries a price" in pw.run([], fetcher(page()), {}, NOW, None, [priced])["items"]["99999"], "a candidate with a price in its text is held"


def test_required_sources_that_are_not_configured_make_the_check_unclean_but_unrequired_ones_stay_neutral():
    cfg = {"price_watchdog": {"require_sources": ["feed", "merchant"]}}
    r = pw.run([control_row()], fetcher(page()), cfg, NOW)
    assert r["status"] == "source_unreadable" and r["unread_sources"] == ["feed", "merchant"] and r["held"] == 1
    assert pw.run([control_row()], fetcher(page()), {}, NOW)["status"] == "ok", "negative control: nothing required, nothing missing"


def test_engine_run_writes_its_candidates_for_the_watchdog_and_waits_for_validation(monkeypatch, tmp_path):
    utc = (NOW).strftime("%Y-%m-%dT%H:%M:%SZ")
    pub, rec = _run_engine(monkeypatch, tmp_path, page(), {"price_watchdog_required": True})
    cand = json.loads((tmp_path / pg.CANDIDATES_NAME).read_text(encoding="utf-8"))["rows"]
    assert [c["store_id"] for c in cand] == ["73510"] and not lp.carries_price(cand[0]["ad_text"]) and "Bulk Lots Only, Not Singles" in cand[0]["ad_text"]
    assert pub["google_control"][1][2] == "FALSE", "no receipt yet: the candidate waits"


def test_a_receipt_authorises_one_exact_ad_text_never_just_the_id(tmp_path):
    """Round 12 P1: the engine's text moved after the watchdog validated the old one (a price change between :55 and :45)."""
    _receipt(tmp_path, [FP(decision(73510))])
    d = decision(73510)
    st = pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW, lambda x: "desc with the NEW price")
    assert d["include"] is False and st["unvalidated"] == 1, "same id, changed ad text: not covered by the old receipt"
    d2 = decision(73510)
    assert pg.watchdog_gate([d2], True, tmp_path / pg.WATCHDOG_NAME, NOW, DESC)["unvalidated"] == 0 and d2["include"] is True, "negative control: identical text passes"


def test_a_gate_without_the_ad_text_function_never_authorises(tmp_path):
    _receipt(tmp_path, [FP(decision(73510))])
    d = decision(73510)
    assert pg.watchdog_gate([d], True, tmp_path / pg.WATCHDOG_NAME, NOW)["unvalidated"] == 1 and d["include"] is False


def test_the_watchdog_validates_both_the_control_row_and_a_different_candidate_with_the_same_id():
    d = decision(73510)
    pg.live_price_gate([d], fetcher(page()))
    good = ae.ad_text_of(d)
    control = control_row()
    stale = dict(control, descriptions="\u00a31.00 ex VAT each, minimum 4 units (\u00a34.00 order)|x")
    cand = {"store_id": "73510", "url": URL, "ad_text": good}
    r = pw.run([stale], fetcher(page()), {}, NOW, None, [cand])
    assert r["advertised"] == 2, "the candidate is not discarded because the control sheet holds the same id"
    assert pg.fingerprint("73510", URL, good) in r["validated_fp"] and r["status"] == "diffs", "the stale control text still holds the id"


# ---------- R45: no prices in search ads ----------
import re as _re   # noqa: E402
import shutil      # noqa: E402
import subprocess  # noqa: E402
from pathlib import Path   # noqa: E402

DYN = Path(ae.__file__).resolve().parent
SAMPLE_PRICES = ["\u00a312.34", "$5", "\u20ac9", "12 GBP", "EUR 5", "USD 3", "5 pounds", "10%", "10 percent", "20 per cent", "from 5", "From 12 units",
                 "5 below Amazon", "cheaper than Amazon", "cheapest toner", "lowest price", "discount lots", "save on toner", "sale", "20 off", "ex VAT each",
                 "excl. VAT", "inc VAT", "incl. VAT", "lot total", "order value", "Order total", "per unit",
                 # round 1 holes: bare amounts, glued codes, pence, hyphenated VAT basis, price words, other symbols
                 "12.99", "1,299.00", "toner 5,50", "GBP5", "EUR9", "5GBP", "5p", "99 p", "ex-VAT", "inc-VAT", "excluding VAT", "including VAT", "\u00a5500", "\u20b9300",
                 "Trade prices", "Great pricing", "lowest cost", "Bargain toner", "Clearance lots", "Special offer", "Hot deals", "half price", "twenty pounds", "50 quid"]
SAMPLE_CLEAN = ["European Trade Desk", "Eurasia Imports", "Toner 006R04377", "Part 1080p Monitor", "USB 3.2 Hub", "Wi-Fi 6 Router", "Trade IT Hardware UK", "Trade Supply, UK VAT Invoice", "UK Delivery Included", "Order Details On The Page", "Order By Part Number",
                "Xerox Toner 006R04377 Black", "Sign In With Google To Buy", "Live Stock On The Page", "Talk To Our Trade Desk",
                "Order details and live stock on every product page. UK delivery included."]


@pytest.mark.parametrize("text", SAMPLE_PRICES)
def test_r45_the_price_pattern_catches_every_form_of_price_text(text):
    assert lp.carries_price(text) is True, text


@pytest.mark.parametrize("text", SAMPLE_CLEAN)
def test_r45_negative_control_the_price_pattern_lets_the_real_copy_through(text):
    assert lp.carries_price(text) is False, text


def test_r47_every_text_the_engine_can_generate_is_on_the_approved_list_and_price_free_for_every_segment_and_shape():
    """Line 1 (the product name) plus the approved lists: no combination may match the price or forbidden-claim patterns."""
    texts = list(ae.SHARED_IT) + list(ae.SHARED_BEAUTY) + [ae.DESC1_STATIC] + list(ae.DESC_SHARED)
    assert all(not ac.claim_problem(t) for t in texts), [t for t in texts if ac.claim_problem(t)]
    assert all(len(h) <= 30 for h in ae.SHARED_IT + ae.SHARED_BEAUTY) and all(len(x) <= 90 for x in [ae.DESC1_STATIC] + ae.DESC_SHARED)
    for google in ("G1", "G2"):
        for price, moq in ((178.24, 4), (12345.67, 250)):
            d = {**decision(price=price, moq=moq), "google": google, "order_ex": round(price * moq, 2)}
            row = ae.google_row(d, d["sku"])
            assert not ac.claim_problem(row[8] + "|" + row[9]) and row[2] == "TRUE", row[10]
            assert row[8].split("|")[1] == ac.LINE2, "line 2 is the fixed line"
            assert not _re.search(r"\d+\.\d{2}", row[9]), "no amount in any description"
    one = {**decision(price=0.99, moq=1), "google": "G1"}
    row = ae.google_row(one, one["sku"])
    assert row[2] == "FALSE" and "minimum order is 1" in row[10], "a MOQ-1 lot cannot honestly carry 'Bulk Lots Only, Not Singles': no ad"


def test_r47_a_product_name_that_carries_a_price_or_a_forbidden_claim_gets_no_ad_a_clean_name_does():
    for bad in ("Wella Koleston 20% Off Offer \u00a35 Colour", "Official Xerox Toner Black", "Best Toner Black", "Authorised Canon Toner"):
        d = decision()
        d["name"] = bad
        pg.live_price_gate([d], fetcher(page()))
        row = ae.google_row(d, d["sku"])
        assert row[2] == "FALSE" and "R47" in row[10], bad
    ok = decision()
    ok["name"] = "Xerox Toner 006R04377 Black"
    pg.live_price_gate([ok], fetcher(page()))
    row = ae.google_row(ok, ok["sku"])
    assert row[2] == "TRUE" and "Xerox" in row[8], "negative control: a clean name stays the first headline"


def test_r47_copy_that_would_carry_a_price_is_never_published_even_if_someone_edits_the_lists(monkeypatch):
    monkeypatch.setattr(ac, "DESCRIPTION_POOL", [ac.DESCRIPTION_POOL[0], ("Only \u00a39.99 a unit", False)])
    d = decision()
    pg.live_price_gate([d], fetcher(page()))
    row = ae.google_row(d, d["sku"])
    assert row[2] == "FALSE" and "R47" in row[10]


def test_r45_the_engine_no_longer_has_any_price_to_ad_text_path():
    src = (DYN / "ads_engine.py").read_text(encoding="utf-8")
    body = src[src.index("def google_row"):src.index("def item_id")]
    assert "price_ex" not in body and "order_ex" not in body and "unit_inc" not in body and "unit_ex" not in body, "google_row reads no price field (R47 reads only the lot's minimum order, to know which lines are true)"
    assert not hasattr(lp, "ad_matches_page") and not hasattr(lp, "ad_text_figures"), "the price-in-ad-text parity code is gone"


def test_r45_the_ads_script_cannot_rebuild_an_ad_because_of_a_price_and_mirrors_the_price_pattern():
    js = (DYN / "google_ads_script.js").read_text(encoding="utf-8")
    assert "refreshAd" not in js and "live price" not in js.lower() and "current-price" not in js
    assert "/" + lp.PRICE_IN_TEXT.pattern + "/i" in js, "the script's PRICE_RE is the engine's pattern, verbatim"
    assert "\u00a3" not in js.replace(lp.PRICE_IN_TEXT.pattern, ""), "no price text is written anywhere else in the script"
    assert "paused: ad text would carry a price (R45)" in js and "function syncAd" in js


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_r45_the_ads_script_regex_agrees_with_python_on_every_sample(tmp_path):
    js = (DYN / "google_ads_script.js").read_text(encoding="utf-8")
    line = next(x for x in js.splitlines() if x.startswith("var PRICE_RE"))
    probe = tmp_path / "probe.js"
    probe.write_text(line + "\nvar t = " + json.dumps(SAMPLE_PRICES + SAMPLE_CLEAN) + ";\nconsole.log(JSON.stringify(t.map(function (x) { return PRICE_RE.test(x); })));\n", encoding="utf-8")
    out = subprocess.run(["node", str(probe)], capture_output=True, text=True, timeout=60, check=True).stdout
    assert json.loads(out) == [lp.carries_price(x) for x in SAMPLE_PRICES + SAMPLE_CLEAN]
    assert all(json.loads(out)[:len(SAMPLE_PRICES)]) and not any(json.loads(out)[len(SAMPLE_PRICES):])


def test_r45_a_receipt_stays_valid_across_a_price_move_because_the_ad_copy_did_not_change(tmp_path):
    d1 = decision(price=178.24)
    pg.live_price_gate([d1], fetcher(page()))
    _receipt(tmp_path, [pg.fingerprint(d1["store_id"], d1["url"], ae.ad_text_of(d1))])
    d2 = decision(price=178.30)
    pg.live_price_gate([d2], fetcher(page("178.30", "213.96", 4, "713.20", "855.84", ld_price="855.84")))
    st = pg.watchdog_gate([d2], True, tmp_path / pg.WATCHDOG_NAME, NOW, ae.ad_text_of)
    assert st["unvalidated"] == 0 and d2["include"] is True, "a price move needs no new watchdog validation"
    d3 = decision(price=178.30)
    pg.live_price_gate([d3], fetcher(page("178.30", "213.96", 4, "713.20", "855.84", ld_price="855.84")))
    assert pg.watchdog_gate([d3], True, tmp_path / pg.WATCHDOG_NAME, NOW, lambda x: ae.ad_text_of(x) + "|new line")["unvalidated"] == 1, "negative control: a copy change does"


# ---------- R45 round 1: the Ads script's migration, ad-currency and inventory behaviour (real script in node, fakes) ----------
SYNC_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const sc = JSON.parse(process.argv[3]);
const out = {removed: [], paused: [], enabled: [], built: 0};
function it(arr) { let i = 0; return {hasNext: () => i < arr.length, next: () => arr[i++]}; }
const mk = (a) => ({asType: () => ({responsiveSearchAd: () => ({getHeadlines: () => a.heads.map((t, i) => ({text: t, pinning: a.pins ? a.pins[i] : (a.unpinned || t !== 'Bulk Lots Only, Not Singles' ? null : 'HEADLINE_2')})), getDescriptions: () => a.descs.map((t) => ({text: t})),
  getPath1: () => (a.paths || ['trade', ''])[0], getPath2: () => (a.paths || ['trade', ''])[1]})}),
  remove: () => out.removed.push(a.id), pause: () => out.paused.push(a.id), enable: () => out.enabled.push(a.id), getType: () => a.type || 'RESPONSIVE_SEARCH_AD'});
const all = sc.ads.map(mk);
const ag = {
  ads: () => { const c = {conds: [], withCondition(x) { this.conds.push(x); return this; },
    get() { const paused = this.conds.some((x) => x.indexOf("Status = PAUSED") >= 0); const enabled = this.conds.some((x) => x.indexOf("Status = ENABLED") >= 0);
      return it(all.filter((x, i) => paused ? sc.ads[i].status === 'PAUSED' : enabled ? sc.ads[i].status === 'ENABLED' : true)); }}; return c; },
  newAd: () => ({responsiveSearchAdBuilder: () => { const b = {withHeadlines: () => b, withDescriptions: () => b, withFinalUrl: () => b, withPath1: () => b,
    build: () => ({isSuccessful: () => { if (!sc.buildFails) out.built++; return !sc.buildFails; }})}; return b; }}),
  keywords: () => ({withCondition: () => ({get: () => it([])})}),
};
const ctx = {Logger: {log() {}}, Utilities: {}, AdsApp: {}, SpreadsheetApp: {}, Date: Date};
vm.createContext(ctx);
vm.runInContext(src, ctx);
const r = {descriptions: [sc.marker, 'd2'], headlines: ['h1', 'h2', 'h3'], url: 'https://x/'};
if (sc.mode === 'sync') out.result = vm.runInContext('syncAd', ctx)(ag, r);
if (sc.mode === 'enable') vm.runInContext('enableParts', ctx)(ag, r);
console.log(JSON.stringify(out));
"""


def _sync(tmp_path, **sc):
    (tmp_path / "h.js").write_text(SYNC_HARNESS, encoding="utf-8")
    (tmp_path / "s.js").write_text((DYN / "google_ads_script.js").read_text(encoding="utf-8").replace("PASTE_CONTROL_SHEET_ID_HERE", "SHEET"), encoding="utf-8")
    sc.setdefault("marker", ae.DESC1_STATIC)
    run = subprocess.run(["node", str(tmp_path / "h.js"), str(tmp_path / "s.js"), json.dumps(sc)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


GOOD_HEADS = ["Toner 057H", ac.LINE2, "Live Stock On The Page"]
GOOD_DESCS = [ae.DESC1_STATIC, ae.DESC_SHARED[0]]
CLEAN = {"id": "clean", "status": "ENABLED", "heads": GOOD_HEADS, "descs": GOOD_DESCS, "paths": ["trade", ""]}
PRICED_SAME_MARKER = {"id": "priced", "status": "ENABLED", "heads": ["Only \u00a39 each", ac.LINE2, "Live Stock On The Page"], "descs": GOOD_DESCS, "paths": ["trade", ""]}
OLD_PRICE_AD = {"id": "old", "status": "ENABLED", "heads": ["h1", "h2", "h3"], "descs": ["\u00a3178.24 ex VAT each, minimum 4 units (\u00a3712.96 order). UK delivery included.", "d2"], "paths": ["trade", ""]}
node_only = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


@node_only
def test_r45_a_clean_ad_with_the_marker_is_current_nothing_is_built_or_removed(tmp_path):
    out = _sync(tmp_path, mode="sync", ads=[CLEAN])
    assert out["result"] is True and out["built"] == 0 and out["removed"] == []


@node_only
@pytest.mark.parametrize("bad", [
    PRICED_SAME_MARKER,
    {**PRICED_SAME_MARKER, "heads": GOOD_HEADS, "descs": [ae.DESC1_STATIC, "Only 12.99 a unit"]},
    {**PRICED_SAME_MARKER, "heads": GOOD_HEADS, "paths": ["trade", "5GBP"]},
    # R47: same marker line, no price, but text that is not allowed
    {**PRICED_SAME_MARKER, "heads": ["Official Toner 057H", ac.LINE2, "Live Stock On The Page"]},
    {**PRICED_SAME_MARKER, "heads": ["Toner 057H", ac.LINE2, "Sign In With Google To Buy"]},
    {**PRICED_SAME_MARKER, "heads": ["Toner 057H", ac.LINE2, "Fast Friendly Trade Service"]},
    {**PRICED_SAME_MARKER, "heads": GOOD_HEADS, "descs": [ae.DESC1_STATIC, "Need a mix? WhatsApp our trade desk for one quote."]},
    {**PRICED_SAME_MARKER, "heads": GOOD_HEADS, "descs": [ae.DESC1_STATIC, "Great stock for every business buyer."]},
])
def test_r45_an_ad_that_shares_the_marker_line_but_states_a_price_anywhere_is_replaced_not_kept(tmp_path, bad):
    out = _sync(tmp_path, mode="sync", ads=[bad])
    assert out["result"] is True and out["built"] == 1 and out["removed"] == ["priced"]


@node_only
def test_r45_pre_r45_price_ads_are_replaced_once_the_price_free_ad_exists_and_never_before(tmp_path):
    out = _sync(tmp_path, mode="sync", ads=[OLD_PRICE_AD])
    assert out["result"] is True and out["built"] == 1 and out["removed"] == ["old"]
    failed = _sync(tmp_path, mode="sync", ads=[OLD_PRICE_AD], buildFails=True)
    assert failed["result"] is False and failed["removed"] == [], "no new ad -> the group is paused by the caller and the old ad is not removed yet"


@node_only
def test_r45_a_paused_ad_that_states_a_price_is_never_re_enabled_but_a_current_one_is(tmp_path):
    out = _sync(tmp_path, mode="enable", ads=[{**PRICED_SAME_MARKER, "status": "PAUSED"}, {**CLEAN, "id": "ok", "status": "PAUSED"}])
    assert out["enabled"] == ["ok"], out
