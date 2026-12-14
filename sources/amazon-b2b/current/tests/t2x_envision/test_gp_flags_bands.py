"""PR-A / audit P08: the per-market RED / AMBER thresholds have an effect on generated bands (flag only, never a hold)."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

import test_strategy_bands as tsb


def _band(monkeypatch, thresholds):
    gp = tsb.settings()
    if thresholds is not None:
        gp = gp | {"THRESHOLDS": {m: {"RED_BELOW": D(r), "AMBER_BELOW": D(a), "FIN_SALE_FEE_V": gp["V"]}
                                  for m, (r, a) in thresholds.items()}}
    monkeypatch.setattr(tsb, "settings", lambda: gp)
    return tsb.generate([tsb.row()])["bands"][0]


def test_baseline_band_exists_and_carries_no_flag_without_thresholds(monkeypatch):
    b = _band(monkeypatch, None)
    assert b["with_band"] and b["gp_flag"] is None and b["gp_flag_reason"] == "gp_thresholds_unavailable"


@pytest.mark.parametrize("red,amber,flag", [("99", "99.5", "RED"), ("0", "99.5", "AMBER"), ("0", "0.0001", "GREEN")])
def test_supplier_market_thresholds_band_the_margin(monkeypatch, red, amber, flag):
    plain = _band(monkeypatch, None)
    b = _band(monkeypatch, {"EU": (red, amber), "UK": ("0", "0.0001")})   # the row's supplier is EU: EU lines apply
    assert b["gp_flag"] == flag and b["requires_manager_approval"] is (flag == "RED")
    # flag only: the band itself (prices, quantity, with_band, flags) is unchanged
    for key in ("with_band", "band_upper", "band_lower", "floor", "band_quantity", "flags"):
        assert b[key] == plain[key]


def test_other_market_thresholds_do_not_apply(monkeypatch):
    b = _band(monkeypatch, {"UK": ("99", "99.5")})          # only UK lines: the EU-supplier row has none
    assert b["gp_flag"] is None and b["gp_flag_reason"] == "gp_thresholds_unavailable"


def test_flag_cost_is_fin_cost3_only(monkeypatch):
    """Opus P2-2: the flag's unit cost is FIN Cost 3 = Cost 2 + import VAT + shipping per unit; duty, channel cost and
    contract conversion (in the kernel floor) are not in it."""
    seen = []
    real = tsb.sp.gp_flags.band_gp_flag
    monkeypatch.setattr(tsb.sp, "gp_unit_cost", lambda *a, **k: (D(7), D(2), D(".012347")))
    monkeypatch.setattr(tsb.sp, "strategy_channel_cost", lambda route, price: D(50))
    monkeypatch.setattr(tsb.sp.gp_flags, "band_gp_flag", lambda price, unit, vat, inputs, **k: seen.append(unit) or real(price, unit, vat, inputs, **k))
    r = tsb.row()
    r["workings"]["duty_unit_gbp"] = "3"
    b = _band_row(monkeypatch, r, {"EU": ("0", "0.0001")})
    assert b["with_band"] and seen and set(seen) == {D(9)}


def _band_row(monkeypatch, r, thresholds):
    gp = tsb.settings()
    gp = gp | {"THRESHOLDS": {m: {"RED_BELOW": D(a), "AMBER_BELOW": D(b), "FIN_SALE_FEE_V": gp["V"]}
                              for m, (a, b) in thresholds.items()}}
    monkeypatch.setattr(tsb, "settings", lambda: gp)
    return tsb.generate([r])["bands"][0]


# Ruling (B) 2026-12-12: the flag stays on the kernel's import-VAT routes; its detail also records FIN's own value
# (Code.gs clCalc_: import VAT = Buy x VD x the FIN market's rate, its own Cost 3) so the founder sees the gap.
def _thresholds(gp, red, amber, fin_rate=None):
    t = {"RED_BELOW": D(red), "AMBER_BELOW": D(amber), "FIN_SALE_FEE_V": gp["V"]}
    return t if fin_rate is None else t | {"FIN_IMPORT_VAT": D(fin_rate)}


def _band_fin(monkeypatch, red, amber, fin_rate, r=None):
    gp = tsb.settings()
    gp = gp | {"THRESHOLDS": {"EU": _thresholds(gp, red, amber, fin_rate), "UK": _thresholds(gp, "0", "0.0001", fin_rate)}}
    monkeypatch.setattr(tsb, "settings", lambda: gp)
    seen = []
    real = tsb.sp.gp_unit_cost
    monkeypatch.setattr(tsb.sp, "gp_unit_cost", lambda buy, g, **k: seen.append((buy, g, k)) or real(buy, g, **k))
    return tsb.generate([r or tsb.row()])["bands"][0], gp, seen


def test_detail_records_kernel_and_fin_values_equal_when_rates_match(monkeypatch):
    gp = tsb.settings()
    b, _, _ = _band_fin(monkeypatch, "0", "0.0001", gp["IMPORT_VAT"])   # EU supplier, inbound: same formula, same rate
    d = b["gp_flag_detail"]
    assert b["gp_flag"] == "GREEN" and d["kernel"]["gp_flag"] == d["fin"]["gp_flag"] == "GREEN"
    assert d["kernel"]["gp_pct"] == d["fin"]["gp_pct"] and d["gap_pct_points"] == "0.0000"
    assert d["kernel"]["import_vat_unit"] == d["fin"]["import_vat_unit"]


def test_fin_value_recorded_beside_kernel_flag_which_stays_canonical(monkeypatch):
    plain = _band(monkeypatch, {"EU": ("0", "0.0001"), "UK": ("0", "0.0001")})
    b, gp, seen = _band_fin(monkeypatch, "0", "0.0001", "0.9")           # FIN rate far above the kernel's
    d = b["gp_flag_detail"]
    q = b["band_quantity"]
    buy = next(s[0] for s in seen)
    vd = next(s[1]["VOLUME_DISCOUNT"] for s in seen)
    assert D(d["fin"]["import_vat_unit"]) == (buy * vd * D("0.9")).quantize(D("0.0001"))   # Buy x VD x FIN rate
    assert D(d["fin"]["gp_pct"]) < D(d["kernel"]["gp_pct"])
    assert D(d["gap_pct_points"]) == D(d["fin"]["gp_pct"]) - D(d["kernel"]["gp_pct"])
    # the flag itself follows the kernel only: unchanged band, flag and approval
    for key in ("with_band", "band_upper", "band_lower", "floor", "band_quantity", "flags", "gp_flag",
                "requires_manager_approval", "gp_flag_reason"):
        assert b[key] == plain[key], key
    assert q == plain["band_quantity"] and d["kernel"]["gp_flag"] == b["gp_flag"]


def test_fin_flag_can_differ_from_the_kernel_flag(monkeypatch):
    k, _, _ = _band_fin(monkeypatch, "0", "0.0001", "0.9")
    kernel_pct, fin_pct = D(k["gp_flag_detail"]["kernel"]["gp_pct"]), D(k["gp_flag_detail"]["fin"]["gp_pct"])
    line = str((kernel_pct + fin_pct) / 2)                              # a RED line between the two values
    b, _, _ = _band_fin(monkeypatch, line, "100", "0.9")
    assert b["gp_flag"] == "AMBER" and b["requires_manager_approval"] is False          # kernel: above the line
    assert b["gp_flag_detail"]["fin"]["gp_flag"] == "RED"                               # FIN: below it, recorded only


def test_detail_without_fin_rate_keeps_the_kernel_flag(monkeypatch):
    b, _, _ = _band_fin(monkeypatch, "0", "0.0001", None)
    assert b["gp_flag"] == "GREEN"
    assert b["gp_flag_detail"]["fin"] == {"gp_pct": None, "gp_flag": None, "import_vat_unit": None,
                                          "reason": "fin_import_vat_unavailable"}
    assert b["gp_flag_detail"]["gap_pct_points"] is None


def test_gp_detail_only_in_the_internal_report_never_in_the_sales_summary(monkeypatch, tmp_path):
    import argparse
    import hashlib
    import io
    import json
    from test_h04_producer import contract_row
    gp = tsb.settings()
    gp = gp | {"THRESHOLDS": {m: _thresholds(gp, "0", "0.0001", "0.5") for m in ("UK", "EU")}}
    export = tsb.spine_settings()
    plan = {"as_of": tsb.NOW.isoformat(), "settings_version": export["settings_version"],
            "profile_version": export["profile_version"], "rows": [contract_row()]}
    plan["content_sha256"] = hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":"),
                                                       ensure_ascii=False).encode()).hexdigest()
    monkeypatch.setattr(tsb.sp.sys, "stdin", io.StringIO(json.dumps({"settings": export, "plan": plan,
                                                                     "input_receipt_ids": ["offer", "cost"]})))
    monkeypatch.setattr(tsb.sp, "strategy_gp_settings", lambda: (gp, "file"))
    monkeypatch.setattr(tsb.sp, "now_stamp", lambda: (tsb.NOW, "gpdetail"))
    real = tsb.sp.generate_strategy_bands           # a banded synthetic row through the real kernel, same settings
    monkeypatch.setattr(tsb.sp, "generate_strategy_bands", lambda rows, ids, _g, **kw: real(
        [tsb.row()], {"0730143315555": {"upi_status": "RESOLVED", "product_key": 17}}, gp, now=tsb.NOW,
        public_prices={(tsb.row()["store_id"], "UK"): D("1000")}, pricing_settings=tsb.spine_settings()))
    summary = tsb.sp.run_bands(argparse.Namespace(out=str(tmp_path), spine_input=True, keepa_refresh=False,
                                                  provisional_runner_basis=False))
    text = json.dumps(summary, default=str)
    assert not any(k in text for k in ("gp_flag", "gp_pct", "import_vat_unit", "requires_manager_approval"))
    internal = json.loads((tmp_path / "bands_gpdetail.json").read_text(encoding="utf-8"))
    banded = [b for b in internal["bands"] if b.get("band_quantity")]
    assert banded and all(b["gp_flag_detail"]["fin"]["gp_pct"] for b in banded)   # the internal report has both values
