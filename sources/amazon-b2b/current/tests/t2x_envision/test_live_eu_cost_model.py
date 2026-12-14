"""Live /set-prices paths use the same PR 957 cost model as the WP1 kernel (scripts/pricing/floor_inputs.py).

EU supplier lines: Cost 2 = Buy x F (the path's private real-price factor); VAT on goods = Buy x VD x rate, VD = 1 on these
paths (they have none). UK lines unchanged: Buy x F x (1 + rate). Synthetic factors come from conftest.py.
"""
from decimal import Decimal as D

import set_prices as sp
import set_prices_eu as eu
from scripts.pricing import floor_inputs as fi

BUY = D("100")


def test_one_cost_model_shared():
    assert fi.cost2_and_vat_base(BUY, market="EU", factor=D(".6")) == (D("60.0"), BUY)
    assert fi.cost2_and_vat_base(BUY, market="EU", factor=D(".6"), volume_discount=D(".9")) == (D("60.0"), D("90.0"))
    assert fi.cost2_and_vat_base(BUY, market="UK", factor=D(".9"), volume_discount=D(".8")) == (BUY * D(".8") * D(".9"),) * 2
    gp = {"F": D(".6"), "VOLUME_DISCOUNT": D(".9"), "V": D(0), "IMPORT_VAT": D(".2")}
    cost2, vat, _ = fi.gp_unit_cost(BUY, gp, market="EU", inbound=True)
    assert (cost2, vat) == (fi.cost2_and_vat_base(BUY, market="EU", factor=D(".6"), volume_discount=D(".9"))[0], D("90.0") * D(".2"))


def test_unit_economics_eu_import_vat_on_buy_not_factored_cost():
    eu_basis = sp.cost_basis("DE")
    econ = sp.unit_economics(BUY, D("200"), D(0), eu_basis)
    assert econ["real"] == BUY * eu_basis["factor"]
    assert econ["import_price"] == BUY * eu_basis["factor"] + BUY * sp.IMPORT_VAT


def test_unit_economics_uk_and_qogita_unchanged():
    uk = sp.cost_basis("GB")
    assert sp.unit_economics(BUY, D("200"), D(0), uk)["import_price"] == BUY * uk["factor"] * (1 + uk["vat"])
    q = sp.cost_basis("DE", sp.COST_RULE_QOGITA_UK)
    assert sp.unit_economics(BUY, D("200"), D(0), q)["import_price"] == BUY * q["factor"] * (1 + q["vat"])


def test_landed_goods_unit_feeds_ranking_and_engine_record():
    eu_basis, uk = sp.cost_basis("DE"), sp.cost_basis("GB")
    assert fi.landed_goods_unit(BUY, eu_basis) == BUY * eu_basis["factor"] + BUY * sp.IMPORT_VAT
    assert fi.landed_goods_unit(BUY, uk) == BUY * uk["factor"] + BUY * uk["factor"] * uk["vat"]
    src = open(sp.__file__, encoding="utf-8").read()
    assert 'basis["factor"] * (1 + basis["vat"])' not in src     # no second copy of the old goods formula


def test_eu_sale_vat_on_goods_uses_the_957_base():
    offer = {"cost": BUY, "basis": sp.cost_basis("DE"), "supplier_cc": "FR"}
    real, base = eu.offer_goods(offer)
    assert (real, base) == (BUY * offer["basis"]["factor"], BUY)
    uk_offer = {"cost": BUY, "basis": sp.cost_basis("GB"), "supplier_cc": "UK"}
    assert eu.offer_goods(uk_offer) == (BUY * uk_offer["basis"]["factor"], BUY)    # UK -> EU is an EU import: VAT on Buy
    vat = eu.route_vat("FR", "FR")
    assert vat["rate"] > 0
    net = eu.unit_net(real, D("200"), D("10"), vat, vat_base=base)
    assert net == D("200") - real - D("10") - vat["rate"] * BUY - eu.pe.PAY_FEE_ON_INC * D("200") - eu.pe.RESERVE_ON_EX * D("200")
    assert eu.unit_net(real, D("200"), D("10"), vat) == eu.unit_net(real, D("200"), D("10"), vat, vat_base=real)


def test_eu_callers_pass_the_957_base():
    src = open(eu.__file__, encoding="utf-8").read()
    assert 'unit_net(offer["cost"] * offer["basis"]["factor"]' not in src
    assert 'unit_net(first["cost"] * first["basis"]["factor"]' not in src


def test_profit_list_solves_shown_and_real_from_landed_with_the_957_model():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(sp.__file__).resolve().parent / "tier_pricing"))
    import profit_list
    eu_basis, uk = sp.cost_basis("DE"), sp.cost_basis("GB")
    for basis in (eu_basis, uk):
        landed = fi.landed_goods_unit(BUY, basis)
        shown, real = profit_list.shown_and_real(landed, basis)
        assert (round(shown, 10), round(real, 10)) == (BUY, round(BUY * basis["factor"], 10))
    landed = BUY * eu_basis["factor"] + BUY * sp.IMPORT_VAT          # EU: shown = landed / (F + vat), not / F(1 + vat)
    assert round(profit_list.shown_and_real(landed, eu_basis)[0], 10) == BUY
