"""Founder fee rulings of 2026-12-08; offline defaults and consumer checks."""
from decimal import Decimal as D
from pathlib import Path
import subprocess
import sys

import pytest
from test_wp6_channel_fees import NOW, bands, facts, profile, row, sp, tiktok_fees, calculator
import engine_variables


def test_committed_vectors_match_fresh_run():
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [sys.executable, "qa/tracker_gp_calculator/gen_feas_vectors.py", "--check"],
        cwd=root, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr


HANDLING = {
    "tiktok_uk_lastmile_gbp": D("4.78"),
    "tiktok_3pl_pick_pack_gbp": D("0.00"),
    "tiktok_3pl_storage_per_unit_gbp": D("0.50"),
}


@pytest.fixture(params=["registry", "fallback"])
def defaults(request, monkeypatch):
    # Exercise both real access paths without loading the live Engine Variables tab.
    if request.param == "fallback":
        def missing(name):
            raise KeyError(name)
        monkeypatch.setattr(tiktok_fees, "get_var", missing)
    else:
        monkeypatch.setattr(engine_variables, "VARS", {
            name: spec[0] for name, spec in engine_variables.REGISTRY.items()
        })
    return request.param


@pytest.mark.parametrize("name,want", HANDLING.items())
def test_founder_handling_defaults(defaults, name, want):
    values = (tiktok_fees._DEFAULTS if defaults == "fallback" else
              {key: spec[0] for key, spec in engine_variables.REGISTRY.items()})
    assert D(str(values[name])) == want
    assert D(str(tiktok_fees._var(name))) == want


def test_founder_handling_total(defaults):
    assert sum((D(str(tiktok_fees._var(name))) for name in HANDLING), D(0)) == D("5.28")


def test_founder_tiktok_band_cost_hand_computed(defaults):
    r = row()
    r.update(sales_channel="tiktok", channel_fee_inputs=facts(),
             supplier_location="UK", stock_location="UK", stock=1)
    r["supplier_choice"]["chosen"].update(country="UK", stock=1)
    cost, flag = sp.strategy_channel_fee(r, profile()["markets"][1], D(1000), NOW, 24)
    # GBP 50 commission + GBP 50 returns + GBP 5.28 parcel/handling/storage.
    assert flag is None and cost == D("105.28")
    assert cost - D(50) - D(50) == D("5.28")
    b = bands(r)[0]
    unit = D(10) * D("1.123457") * D(".876543")
    want = ((D(150) + unit + D("105.28")) / ((1-D(".012347"))/D("1.2")))
    assert b["floors"][0]["floor"] == want.quantize(D(".01"), rounding="ROUND_CEILING")


def test_founder_zero_pick_pack_does_not_block_tiktok(defaults, monkeypatch):
    original = tiktok_fees._var
    monkeypatch.setattr(tiktok_fees, "_var", lambda name:
                        0.0 if name == "tiktok_3pl_pick_pack_gbp" else original(name))
    r = row()
    r["sales_channel"] = "tiktok"
    b = bands(r)[0]
    assert b["with_band"] and b["floors"]
    assert "channel_fee_unavailable" not in b["flags"]


def test_founder_amazon_floor_excludes_discount_calculator_retains_it():
    fact = facts()[1]
    route = fact | {"sales_channel": "amazon_fba"}
    cost, flag = sp.strategy_channel_fee(
        {"sales_channel": "amazon_fba", "channel_fee_inputs": [fact]},
        profile()["markets"][1], D(1000), NOW, 24)
    # Computers: 7% referral + 2% of referral as DSF + GBP 1.70 FBA + GBP .01 storage.
    assert flag is None and cost == D("73.11")
    assert sp.strategy_channel_cost(route, D(1000)) == D("73.11")
    result = calculator.calculate(fact["category"], fact["size_tier"], 1000, 0)
    assert calculator.DEFAULTS["fee_discount"] == -2.5
    assert result["inputs"]["fee_discount"] == -2.5
    fees = result["breakdown"]
    discounted = sum((D(str(fees[key])) for key in (
        "total_amazon_selling_fees", "fba_fulfilment_cost", "storage_cost", "fee_discount")), D(0))
    assert discounted == D("70.61") and cost - discounted == D("2.50")


def test_founder_bulk_lane_uses_interim_handling(defaults):
    result = tiktok_fees.tiktok_net_profit_bulk(100, 20, 2, "laptop")
    assert result["status"] == "ok"
    assert {key: D(str(result[key])) for key in ("lastmile", "pick_pack", "storage")} == {
        "lastmile": D("4.78"), "pick_pack": D(0), "storage": D(".50")}
    # 100 - 20 COGS - 2 inbound - 5.28 handling - 5 fees - 5 returns - (73.22/6) VAT.
    assert result["vat_term"] == 12.2033
    assert result["net_profit"] == 50.5167
