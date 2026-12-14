"""The ledger subtracts a per-order carrier extra (DHL Express shortfall + insurance) from net margin, so the 10-to-1 never counts it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "marketing"))
import ledger as lg  # noqa: E402


def sale(sid="S1", margin="100", extra=None, paid="1", channel="google_ads"):
    row = {"sale_id": sid, "date_paid": "2026-12-20", "kind": "order", "channel": channel, "campaign": "brand", "utm_source": "google",
           "utm_medium": "cpc", "utm_campaign": "brand", "has_click_id": "1", "enq_id": "E1", "ref_id": "O1", "revenue_gbp": "1000",
           "net_margin_gbp": margin, "paid": paid}
    if extra is not None:
        row["carrier_extra_gbp"] = extra
    return row


def test_the_dhl_estimates_match_the_dhl_session_figures():
    assert lg.dhl_express_extra_gbp(100) == 23 + 9.17                   # 1% of 100 is under the EUR 11 = GBP 9.17 minimum
    assert lg.dhl_express_extra_gbp(2000) == 23 + 20
    assert lg.dhl_express_extra_gbp(100, worst=True) == 30 + 9.17
    assert lg.dhl_express_extra_gbp(7200, worst=True) == 30 + 72        # the worst insurance seen was GBP 72


def test_the_carrier_extra_comes_off_the_margin_the_ten_to_one_sees():
    s = lg.summarize([sale(extra="32")], [], None, None)
    assert s["total"]["net_margin_gbp"] == 68.0 and s["attributed_paid_ads_margin_gbp"] == 68.0
    assert lg.summarize([sale(extra="0")], [], None, None)["total"]["net_margin_gbp"] == 100.0, "Economy Select: no extra"
    assert lg.summarize([sale()], [], None, None)["total"]["net_margin_gbp"] == 100.0, "no column: unchanged"
    assert lg.summarize([sale(extra="")], [], None, None)["total"]["net_margin_gbp"] == 100.0


def test_an_unreadable_or_negative_extra_is_not_counted_as_margin():
    for bad in ("x", "-5"):
        s = lg.summarize([sale(extra=bad)], [], None, None)
        assert s["total"]["sales"] == 0 and any("not a number" in p for p in s["problems"]), bad


def test_the_engine_hand_off_carries_the_reduced_margin():
    led = lg.engine_ledger([sale(extra="32")], {"google_envision": {"spend_total_eur": 10, "spend_today_eur": 1}}, {}, "2026-12-20T12:00:00Z")
    assert led["returns"] == [{"account": "google_envision", "paid": True, "margin_gbp": 68.0, "revenue_gbp": 1000.0}]


def test_an_unreadable_extra_on_an_unpaid_row_is_a_problem_not_silence():
    s = lg.summarize([sale(extra="x", paid="0")], [], None, None)
    assert s["unpaid"]["sales"] == 0 and any("unpaid" in p and "not a number" in p for p in s["problems"])
    ok = lg.summarize([sale(extra="5", paid="0")], [], None, None)
    assert ok["unpaid"]["sales"] == 1 and ok["unpaid"]["net_margin_gbp"] == 95.0 and not ok["problems"]
