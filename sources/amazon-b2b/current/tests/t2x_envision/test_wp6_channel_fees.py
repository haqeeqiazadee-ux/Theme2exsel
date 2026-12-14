"""B005: H04 marketplace fee facts, offline only."""
import copy
import hashlib
import json
import sys
from decimal import Decimal as D
from unittest.mock import patch

import pytest
from test_strategy_bands import NOW, generate, row, spine_settings, sp

sys.path.insert(0, str(sp.ROOT / "scripts"))
import tiktok_fees
from uk_revenue_calculator import calculator


def facts():
    common = dict(state="VALUE", observed_at=NOW.isoformat(), confidence=1, source="fixture",
                  direct=True, authoritative=True, source_id="fixture", value_type="string",
                  expected_value_type="string", unit="category")
    return [dict(common, channel="tiktok", category="laptop"),
            dict(common, channel="amazon_fba", category="Computers", size_tier=next(iter(calculator.FBA_TIERS)))]


def profile():
    p = spine_settings()
    p["sales_channels"] = ["direct", "tiktok", "amazon_fba"]
    return p


def pin_plan(packet):
    body = dict(packet['plan'], settings_version=packet['settings']['settings_version'],
                profile_version=packet['settings']['profile_version'])
    packet['plan'] = dict(body, content_sha256=hashlib.sha256(json.dumps(
        body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest())


@pytest.mark.parametrize('missing', ['direct', 'authoritative', 'source_id', 'value_type', 'expected_value_type', 'unit'])
def test_fee_reader_refuses_missing_supplied_provenance(missing):
    fact = dict(facts()[0], direct=True, authoritative=True, source_id='fixture',
                value_type='string', expected_value_type='string', unit='category')
    fact.pop(missing)
    cost, reason = sp.strategy_channel_fee(
        dict(sales_channel='tiktok', channel_fee_inputs=[fact]),
        dict(id='UK', currency='GBP'), D(30), NOW, 24)
    assert cost is None
    assert reason == {'direct':'input_state_not_value', 'authoritative':'input_state_not_value',
                      'source_id':'input_state_not_value', 'value_type':'input_type_mismatch',
                      'expected_value_type':'input_type_mismatch', 'unit':'input_unit_missing'}[missing]


def test_fee_provenance_refusals_are_counted():
    r = row()
    r['channel_fee_inputs'] = facts()
    r['channel_fee_inputs'][0].pop('direct')
    got = bands(r)
    assert sp.reader_refusal_counts([r], got)['INPUT_STATE_NOT_VALUE'] == 1


def bands(r=None, p=None):
    r = row() if r is None else r
    r.setdefault("channel_fee_inputs", facts())
    p = copy.deepcopy(p or profile())
    return generate([r], pricing_settings=p or profile(), profile_channels_only=r.get("sales_channel") == "direct")["bands"]


@pytest.mark.parametrize("mixed", [False, True])
def test_b005_unresolved_review_count_is_per_route_row(mixed):
    unresolved = row()
    unresolved.update(ean13="unresolved", store_id=2)
    resolved = row()
    resolved["channel_fee_inputs"] = facts()
    got = generate(([resolved] if mixed else []) + [unresolved], pricing_settings=profile(), profile_channels_only=True)
    assert got["review"] == [{"store_id": 2, "upi_status": "UNKNOWN"}]
    assert len(got["bands"]) == (3 if mixed else 0)


def test_b005_unresolved_saved_runner_nl_keeps_review_per_route():
    unresolved = row()
    unresolved.update(ean13="unresolved", nl=True)
    unresolved.pop("customer_location", None)
    got = generate([unresolved], pricing_settings=profile(), profile_channels_only=True)
    assert got["review"] == [{"store_id": unresolved["store_id"], "upi_status": "UNKNOWN"}] * 2
    assert not got["bands"]


def test_b005_three_channels_hand_checked_floors():
    r = row()
    r.update(supplier_location="UK", stock_location="UK", stock=1)
    r["supplier_choice"]["chosen"].update(country="UK", stock=1)
    got = bands(r)
    assert [b["channel"] for b in got] == ["direct", "tiktok", "amazon_fba"]
    # q=1, inbound cost=10*1.123457*.876543*1.198765, GP=150, VAT=.2, deduction=.012347.
    # TikTok: 1000*.05 commission + 1000*.05 returns + 5.28 delivery/3PL. FBA: 70*1.02+1.70+.01.
    unit = D(10)*D("1.123457")*D(".876543")
    a = (1-D(".012347"))/D("1.2")
    for b, extra in zip(got[1:], [D("105.28"), D("73.11")]):
        want = ((D(150)+unit+extra)/a).quantize(D(".01"), rounding="ROUND_CEILING")
        assert b["floors"][0]["floor"] == want
        assert b["binding_method"] == "bank" and b["bank_discount_max"] is None
        assert all(f["bank_discount_max"] is None for f in b["floors"])
    assert got[1]["floors"][0]["floor"] > got[0]["floors"][0]["floor"]


def test_b005_ink_toner_full_rate_and_returns_accessor():
    device = bands()[1]["floors"][0]["floor"]
    r = row(); r["channel_fee_inputs"] = facts(); r["channel_fee_inputs"][0]["category"] = "Printer Ink & Toner"
    ink = bands(r)[1]["floors"][0]["floor"]
    assert tiktok_fees.tiktok_fee_total(1000,"Printer Ink & Toner")["total"] == 90
    assert tiktok_fees.tiktok_fee_total(1000,"laptop")["total"] == 50
    assert ink > device
    original = tiktok_fees._var
    with patch.object(tiktok_fees,"_var",side_effect=lambda k: .10 if k=="tiktok_returns_provision_pct" else original(k)):
        assert bands()[1]["floors"][0]["floor"] > device


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
@pytest.mark.parametrize("change", ["missing", "state", "stale", "future", "confidence", "bool_confidence", "category", "unknown", "source", "extra", "duplicate", "wrong_type"])
def test_b005_fee_facts_fail_closed(channel, change):
    r = row(); r["sales_channel"] = channel; r["channel_fee_inputs"] = facts()
    f = next(f for f in r["channel_fee_inputs"] if f["channel"] == channel)
    if change == "missing": r["channel_fee_inputs"] = []
    elif change == "duplicate": r["channel_fee_inputs"].append(copy.deepcopy(f))
    elif change == "wrong_type": r["channel_fee_inputs"] = "bad"
    else:
        key, value = {"state": ("state","UNKNOWN"), "stale": ("observed_at","2020-01-01T00:00:00Z"),
            "future": ("observed_at","2099-01-01T00:00:00Z"), "confidence": ("confidence","1"),
            "bool_confidence": ("confidence",True), "category": ("category",""), "unknown": ("category","nonsense-unknown"),
            "source": ("source",None), "extra": ("amount",0)}[change]
        f[key] = value
    b = bands(r)[0]
    assert not b["floors"] and not b["with_band"]
    assert set(b["flags"]) & {"channel_fee_inputs_missing", "channel_fee_unavailable"}


@pytest.mark.parametrize("tier", [None, "", 1, "unknown"])
def test_b005_fba_size_tier_required(tier):
    r = row(); r["sales_channel"] = "amazon_fba"; r["channel_fee_inputs"] = facts()
    r["channel_fee_inputs"][1]["size_tier"] = tier
    assert not bands(r)[0]["floors"]


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_non_uk_or_non_gbp_unavailable(channel):
    r = row(); r["sales_channel"] = channel
    p = profile(); p["markets"][1]["currency"] = "EUR"
    b = bands(r,p)[0]
    assert "channel_fee_unavailable" in b["flags"] and not b["floors"]
    r["customer_location"] = "NL"
    assert "channel_fee_unavailable" in bands(r)[0]["flags"]


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_calculator_errors_are_blockers(channel):
    r = row(); r["sales_channel"] = channel
    target = (tiktok_fees,"tiktok_fee_total") if channel=="tiktok" else (calculator,"calculate")
    with patch.object(*target, side_effect=RuntimeError("private calculator detail")):
        b = bands(r)[0]
    assert b["flags"] == ["channel_fee_unavailable"] and not b["floors"] and not b["with_band"]


def test_b005_direct_golden_unchanged():
    got = generate([row()])
    for b in got['bands']:
        for key in ('band_upper', 'band_lower', 'floor', 'band_quantity'):
            b.pop(key)
        for key in ('gp_flag', 'requires_manager_approval', 'gp_flag_reason', 'gp_flag_detail'):   # PR-A P08 flag fields (gp_flags.py)
            b.pop(key, None)
    assert got["bands"][0].pop("channel") == "direct"
    # PR 957 (EU cost = Buy x F; import VAT on Buy x VD) moves ONLY these floor fields of this EU-supplier golden.
    # Each is asserted at its new value, then put back to the origin/main value so the ORIGINAL hash still pins every
    # other field (no hidden non-floor drift). (q, floor, floor_bank, raw_floor): new, then origin/main.
    band = got["bands"][0]
    new = [(1, "333.98", "319.53", "333.9747209946354529621330446"), (2, "175.23", "167.65", "175.2209286416264739814710047"),
           (3, "968.29", "927.03", "968.2835002191501533860729041"), (4, "730.33", "699.21", "730.3262368254951869237447562")]
    old = [(1, "332.49", "318.11", "332.4876317177057358037250450"), (2, "173.74", "166.23", "173.7338393646967568230630052"),
           (3, "966.80", "925.61", "966.7964109422204362276649046"), (4, "728.84", "697.79", "728.8391475485654697653367566")]
    assert [(f["q"], str(f["floor"]), str(f["floor_bank"]), str(f["raw_floor"])) for f in band["floors"]] == new
    assert str(band["floor_at_q_min"]) == "333.98"
    for f, (_q, floor, bank, raw) in zip(band["floors"], old):
        f["floor"], f["floor_bank"], f["raw_floor"] = D(floor), D(bank), D(raw)
    band["floor_at_q_min"] = D("332.49")
    assert hashlib.sha256(json.dumps(got,default=str,sort_keys=True).encode()).hexdigest() == "1c9af178ae06d8382e7b36f8aeb37672ffb1c7a5281679913cccecbbfe739829"
    r = row(); r["sales_channel"] = "envision"
    got = generate([r], pricing_settings=profile() | {'sales_channels': ['envision']})
    assert not got["bands"] and got["review"][0]["reason"] == "channel_cost_unavailable"


def test_b005_marketplace_floor_only_uses_bank():
    real = sp.pe.strategy_floor
    seen = []
    def spy(*a, **kw):
        seen.append(set(a[6])); return real(*a, **kw)
    r = row(); r["sales_channel"] = "tiktok"
    with patch.object(sp.pe,"strategy_floor",side_effect=spy): bands(r)
    assert seen and all(m == {"bank"} for m in seen)

def test_b005_spine_stdout_g14_and_receipt_facts_overwrite_plan(monkeypatch, capsys):
    import io
    import subprocess
    from types import SimpleNamespace
    from pathlib import Path
    from test_strategy_bands import settings
    r = row(); r["current_inc"] = "1000"
    r["channel_fee_inputs"] = [dict(facts()[0],category="forged")]
    packet = {"settings":profile(), "channel_fee_inputs":facts(), "channel_fee_product_id":"17", "channel_fee_market":"UK", "input_receipt_ids":["h01","h04"],
              "plan":{"rows":[r],"identities":{"0730143315555":{"upi_status":"RESOLVED","product_key":17}}}}
    pin_plan(packet)
    writes = {}
    # Reports stay in memory: this checks public stdout and internal route counts without external writes.
    monkeypatch.setattr(Path,"mkdir",lambda *a,**kw: None)
    def memory_write(p, text, **kw):
        writes[p.name] = text
        return len(text)
    monkeypatch.setattr(Path,"write_text",memory_write)
    monkeypatch.setattr(sp.sys,"stdin",io.StringIO(json.dumps(packet)))
    monkeypatch.setattr(sp,"strategy_gp_settings",lambda:(settings(),"file"))
    monkeypatch.setattr(sp,"now_stamp",lambda:(NOW,"fixture"))
    # Git metadata is not an economic fact. Pin this external port so an
    # incidental hexadecimal substring in HEAD cannot impersonate a fee leak.
    def git_metadata(command, **kwargs):
        assert command[-2:] == ['rev-parse', 'HEAD']
        return SimpleNamespace(stdout='a' * 40)
    monkeypatch.setattr(subprocess, 'run', git_metadata)
    assert sp.main(["bands","--spine-input","--out",str(sp.ROOT.parent/"wp6-memory-only")]) == 0
    output = capsys.readouterr().out
    result = json.loads(output)
    assert set(result) == {"settings_version","rows_in","with_band","review","config_hash","git_head","basis","gp_settings_source","bank_discount_label"}
    assert result["with_band"] == 3
    assert result['git_head'] == 'a' * 40
    assert not any(s in output for s in ["fee","category","size_tier","laptop","Computers","0.05","0.09","forged"])
    report = json.loads(writes["bands_fixture.json"])
    assert set(report["routes"]) == {"cross_market","cross_market:tiktok","cross_market:amazon_fba"}
    assert all(c["products"] == 1 for c in report["routes"].values())
    packet.pop("channel_fee_inputs")
    monkeypatch.setattr(sp.sys,"stdin",io.StringIO(json.dumps(packet)))
    assert sp.main(["bands","--spine-input","--out",str(sp.ROOT.parent/"wp6-memory-only")]) == 0
    assert json.loads(capsys.readouterr().out)["with_band"] == 1
    report = json.loads(writes["bands_fixture.json"])
    assert all(not b["floors"] and "channel_fee_inputs_missing" in b["flags"] for b in report["bands"][1:])


@pytest.mark.parametrize("channels", [None,[],["tiktok"],["direct","direct"],["direct","unknown"],["direct",{}]])
def test_b005_python_profile_refuses_invalid_channels(channels):
    p = profile(); p["sales_channels"] = channels
    got = generate([row()], pricing_settings=p, profile_channels_only=True)
    assert not got["bands"] and got["review"][0]["reason"] == "channel_cost_unavailable"


def test_b005_market_profile_expands_unavailable_foreign_channels():
    p = profile(); p["sales_channels"] = ["direct","tiktok","amazon_fba"]
    r = row(); r["customer_location"] = "NL"
    got = bands(r,p)
    assert [b["channel"] for b in got] == ["direct","tiktok","amazon_fba"]
    assert all("channel_fee_unavailable" in b["flags"] and not b["floors"] for b in got[1:])


def test_b005_fee_input_dates_require_iso_timezone():
    r = row(); r["sales_channel"] = "tiktok"; r["channel_fee_inputs"] = facts()
    r["channel_fee_inputs"][0]["observed_at"] = "2026-12-05T20:00:00"
    assert not bands(r)[0]["floors"]


def fix5_probe(channel):
    r = row()
    r.update(supplier_location="UK", stock_location="UK", stock=200,
             amazon_inc="30", sales_channel=channel, channel_fee_inputs=facts())
    r["supplier_choice"]["chosen"].update(country="UK", stock=200)
    r["quantity_proof"] = {"cap": 200, "base_uk": [
        {"from": 1, "to": 200, "dhl_total_top": "40", "ok": True}]}
    return r


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_fix5_same_market_floors_cover_bulk_costs(channel):
    r = fix5_probe(channel)
    b = sp.generate_strategy_bands([r], {r["ean13"]: {"upi_status": "RESOLVED", "product_key": 17}},
        __import__("test_strategy_bands").settings(), now=NOW, public_prices={(1, 'UK'): D(30)},
        pricing_settings=profile())["bands"][0]
    computed = [f for f in b["floors"] if f.get("floor") is not None]
    assert len(computed) == 200
    for f in computed:
        freight = float(sp.strategy_quote_total(r, f["q"]) / f["q"])
        if channel == "tiktok":
            profit = tiktok_fees.tiktok_net_profit_bulk(float(f["floor"]), 10, freight, "laptop")["net_profit"]
        else:
            fact = facts()[1]
            profit = calculator.calculate(fact["category"], fact["size_tier"], float(f["floor"]),
                10 + freight, fee_discount=0)["summary"]["net_profit_per_unit"]
        assert profit >= 0, (f["q"], f["floor"], profit)


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_fix5_same_market_requires_quote_direct_unchanged(channel):
    r = fix5_probe(channel)
    r["quantity_proof"] = {}
    b = bands(r)[0]
    assert not any(f.get("floor") is not None for f in b["floors"])
    assert not b["with_band"] and "g15_no_dhl" in b["flags"]
    r["sales_channel"] = "direct"
    direct = bands(r)[0]
    assert direct["with_band"] and direct["needs_quote_count"] == 0


@pytest.mark.parametrize("variable", ["tiktok_uk_lastmile_gbp", "tiktok_3pl_pick_pack_gbp", "tiktok_3pl_storage_per_unit_gbp"])
@pytest.mark.parametrize("bad", [None, float("nan"), float("inf"), -1])
def test_b005_fix5_invalid_3pl_variable_blocks(variable, bad):
    original = tiktok_fees._var
    with patch.object(tiktok_fees, "_var", side_effect=lambda k: bad if k == variable else original(k)):
        b = bands(fix5_probe("tiktok"))[0]
    assert "channel_fee_unavailable" in b["flags"] and not b["floors"] and not b["with_band"]


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_fix5_inbound_included_exempts_quote(channel):
    r = fix5_probe(channel); r["quantity_proof"] = {}
    p = profile(); p["markets"][1]["vat_regime"]["inbound_included"] = True
    b = bands(r, p)[0]
    assert b["with_band"] and b["needs_quote_count"] == 0


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_fix5_same_market_requires_freight_metadata(channel):
    r = fix5_probe(channel); r["input_metadata"].pop("dhl")
    b = bands(r)[0]
    assert not b["floors"] and not b["with_band"]


@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
@pytest.mark.parametrize("provisional", [False, True])
@pytest.mark.parametrize("cross", [False, True])
def test_b005_fix6_freight_separate_from_import(channel, provisional, cross):
    r = fix5_probe(channel)
    r["stock"] = 1
    r["supplier_choice"]["chosen"]["stock"] = 1
    if cross:
        r.update(supplier_location="NL", stock_location="NL")
        r["supplier_choice"]["chosen"]["country"] = "NL"
    captured = []
    real = sp.pe.strategy_floor
    def spy(*args, **kw):
        captured.append(args[0])
        return real(*args, **kw)
    with patch.object(sp.pe, "strategy_floor", side_effect=spy):
        sp.generate_strategy_bands([r], {r["ean13"]: {"upi_status": "RESOLVED", "product_key": 17}},
            None if provisional else __import__("test_strategy_bands").settings(),
            provisional=provisional, now=NOW, public_prices={(1, 'UK'): D(30)},
            pricing_settings=profile())
    freight = sp.strategy_quote_total(r, 1, "UK")
    fee, flag = sp.strategy_channel_fee(r, profile()["markets"][1], D(30), NOW, 24)
    assert flag is None
    if provisional:
        basis = sp.cost_basis("NL" if cross else "UK")
        parts = sp.unit_economics(D(10), D(0), freight, basis, D(0))
        expected = parts["import_price"] + freight + parts["import_vat_on_freight_duty"] + fee
    else:
        # PR 957: an EU (NL) supplier line costs Buy x F plus import VAT on Buy x VD; UK keeps Buy x VD x F.
        expected = (D(10)*D("1.123457")+D(10)*D(".876543")*D(".198765") if cross
                    else D(10)*D("1.123457")*D(".876543"))+freight+fee
    assert captured and captured[0] == expected


@pytest.mark.parametrize("claim,channels", [
    ("direct", ["direct", "tiktok", "amazon_fba"]),
    ("tiktok", ["direct"]),
])
def test_b005_fix7_spine_profile_alone_selects_channels(monkeypatch, capsys, claim, channels):
    import io
    from pathlib import Path
    from test_strategy_bands import settings
    r = row()
    r.update(sales_channel=claim, current_inc="1000")
    p = profile()
    p["sales_channels"] = channels
    packet = {"settings": p, "channel_fee_inputs": facts(), "channel_fee_product_id":"17", "channel_fee_market":"UK", "input_receipt_ids": ["h01", "h04"],
              "plan": {"rows": [r], "identities": {"0730143315555": {"upi_status": "RESOLVED", "product_key": 17}}}}
    pin_plan(packet)
    writes = {}
    monkeypatch.setattr(Path, "mkdir", lambda *a, **kw: None)
    monkeypatch.setattr(Path, "write_text", lambda path, text, **kw: writes.update({path.name: text}))
    monkeypatch.setattr(sp.sys, "stdin", io.StringIO(json.dumps(packet)))
    monkeypatch.setattr(sp, "strategy_gp_settings", lambda: (settings(), "file"))
    monkeypatch.setattr(sp, "now_stamp", lambda: (NOW, "fixture"))
    assert sp.main(["bands", "--spine-input", "--out", str(sp.ROOT.parent / "wp6-memory-only")]) == 0
    capsys.readouterr()
    report = json.loads(writes["bands_fixture.json"])
    assert [band["channel"] for band in report["bands"]] == channels
    assert packet["plan"]["rows"][0]["sales_channel"] == claim
    if channels == ["direct"]:
        expected = bands(row(), p)[0]
        assert report["bands"][0]["floors"] == json.loads(json.dumps(expected["floors"], default=str))


@pytest.mark.parametrize("spine", [False, True])
@pytest.mark.parametrize("declaration", ["missing", None, [], ["direct", "unknown"]])
def test_b005_no_declared_channels_reviews_without_floors(spine, declaration):
    p = profile()
    if declaration == "missing":
        p.pop("sales_channels")
    else:
        p["sales_channels"] = declaration
    got = generate([row()], pricing_settings=p, profile_channels_only=spine)
    assert got["bands"] == []
    assert got["review"][0]["reason"] == "channel_cost_unavailable"


def test_b005_declared_channel_without_product_fact_has_no_floor():
    p = profile()
    r = row(); r["channel_fee_inputs"] = [facts()[1]]
    got = generate([r], pricing_settings=p, profile_channels_only=True)["bands"]
    assert got[0]["floors"] and got[2]["floors"]
    assert got[1]["channel"] == "tiktok"
    assert not got[1]["floors"] and not got[1]["with_band"]
    assert "channel_fee_inputs_missing" in got[1]["flags"]


@pytest.mark.parametrize("channel", ["direct", "tiktok", "amazon_fba"])
@pytest.mark.parametrize("fault", ["origin", "legacy_price", "legacy_duty", "fx", "freight_unit", "supplier_age"])
def test_b005_merge2_base_refusals_apply_to_every_band(channel, fault):
    from datetime import timedelta
    r = row()
    r["channel_fee_inputs"] = facts()
    if fault == "origin":
        r.pop("supplier_location", None)
        r["supplier_choice"]["chosen"].pop("country")
        r["stock_location"] = "UK"
        flag = "origin_unavailable"
    elif fault == "legacy_price":
        r["supplier_choice"]["chosen"]["currency"] = "EUR"
        r["input_metadata"]["supplier_price"]["currency"] = "EUR"
        flag = "legacy_gbp_currency_unproven"
    elif fault == "legacy_duty":
        r["workings"].pop("duty_unit", None)
        r["workings"]["duty_unit_gbp"] = "5"
        r["input_metadata"]["duty"] = dict(r["input_metadata"]["public_price"], currency="EUR")
        flag = "legacy_gbp_currency_unproven"
    elif fault == "fx":
        r["supplier_choice"]["chosen"].pop("price_gbp")
        r["supplier_choice"]["chosen"].update(price="10", currency="EUR")
        r["input_metadata"]["supplier_price"]["currency"] = "EUR"
        flag = "g15_no_fx"
    elif fault == "freight_unit":
        r["input_metadata"]["dhl"]["currency"] = "EUR"
        flag = "input_unit_missing"
    else:
        r["input_metadata"]["supplier_price"]["observed_at"] = (NOW - timedelta(hours=168, microseconds=1)).isoformat()
        flag = "input_stale_or_unknown"
    got = generate([r], pricing_settings=profile(), profile_channels_only=True)["bands"]
    b = next(b for b in got if b["channel"] == channel)
    assert flag in b["flags"]
    assert not b["floors"] and not b["with_band"]


@pytest.mark.parametrize("role", ["supplier_price", "duty"])
@pytest.mark.parametrize("channel", ["tiktok", "amazon_fba"])
def test_b005_merge2_marketplace_proven_gbp_fx_matches_neutral_cost(role, channel):
    r = row()
    r.update(sales_channel=channel, channel_fee_inputs=facts())
    chosen = r["supplier_choice"]["chosen"]
    if role == "supplier_price":
        chosen.pop("price_gbp")
        chosen.update(price="5", currency="EUR", fx="2")
        r["input_metadata"][role]["currency"] = "EUR"
    else:
        r["workings"]["duty_unit_gbp"] = "5"
        r["workings"].pop("duty_unit", None)
        r["input_metadata"][role] = dict(r["input_metadata"]["public_price"])
    r["input_metadata"]["fx"] = dict(r["input_metadata"]["public_price"], from_currency="EUR", to_currency="GBP")
    b = bands(r)[0]
    neutral = copy.deepcopy(r)
    if role == "supplier_price":
        neutral["supplier_choice"]["chosen"].update(price="10", currency="GBP")
        neutral["input_metadata"][role]["currency"] = "GBP"
    else:
        neutral["workings"].pop("duty_unit_gbp")
        neutral["workings"]["duty_unit"] = "5"
    expected = bands(neutral)[0]
    assert b["with_band"] and expected["with_band"]
    assert b["floors"] == expected["floors"]


@pytest.mark.parametrize('case', ['stale', 'future_fold', 'fresh_fold'])
def test_b005_fix9_shared_input_gate_uses_utc(case):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    london = ZoneInfo('Europe/London')
    if case == 'stale':
        now = datetime(2026, 10, 25, 2, 30, tzinfo=london)
        observed = datetime(2026, 10, 25, 0, 30, tzinfo=london)
    elif case == 'future_fold':
        now = datetime(2026, 10, 25, 1, 45, tzinfo=london, fold=0)
        observed = datetime(2026, 10, 25, 1, 15, tzinfo=london, fold=1)
    else:
        now = datetime(2026, 10, 25, 1, 15, tzinfo=london, fold=1)
        observed = datetime(2026, 10, 25, 1, 45, tzinfo=london, fold=0)
    metadata = dict(row()['input_metadata']['supplier_price'], observed_at=observed)
    flags = sp.strategy_input_flags(metadata, 'GBP', now, 2)
    assert flags == ([] if case == 'fresh_fold' else ['input_stale_or_unknown'])


@pytest.mark.parametrize('channel', ['tiktok', 'amazon_fba'])
@pytest.mark.parametrize('case', ['stale', 'future', 'fresh_boundary'])
def test_b005_fix9_channel_fact_dst_and_future(channel, case):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    now = datetime(2026, 10, 25, 2, 30, tzinfo=ZoneInfo('Europe/London'))
    observed = (datetime(2026, 10, 25, 0, 30, tzinfo=now.tzinfo) if case == 'stale' else
                now + timedelta(microseconds=1) if case == 'future' else
                datetime(2026, 10, 25, 1, 30, tzinfo=now.tzinfo, fold=0))
    r = row()
    r.update(sales_channel=channel, channel_fee_inputs=facts())
    fact = next(f for f in r['channel_fee_inputs'] if f['channel'] == channel)
    fact['observed_at'] = observed.isoformat()
    cost, flag = sp.strategy_channel_fee(r, {'id':'UK', 'currency':'GBP'}, D(1000), now, 2)
    if case == 'fresh_boundary':
        assert cost is not None and flag is None
    else:
        assert cost is None and flag == 'channel_fee_unavailable'


@pytest.mark.parametrize('channel', ['tiktok', 'amazon_fba'])
@pytest.mark.parametrize('confidence', [None, 0, -0.01, 1.01, True, False, '1', {}, [],
                                      float('nan'), float('inf'), D('NaN')])
def test_b005_fix9_channel_bad_confidence_has_no_floor(channel, confidence):
    r = row()
    r.update(sales_channel=channel, channel_fee_inputs=facts())
    next(f for f in r['channel_fee_inputs'] if f['channel'] == channel)['confidence'] = confidence
    b = bands(r)[0]
    assert 'channel_fee_unavailable' in b['flags']
    assert not b['floors'] and not b['with_band']


# B005 fix10: boolean declarations never accept Python truthiness/coercion.
FIX10_BAD_FLAGS = ["false", "true", 0, 1, None, []]


@pytest.mark.parametrize("bad", FIX10_BAD_FLAGS)
@pytest.mark.parametrize("channel", ["direct", "tiktok", "amazon_fba"])
@pytest.mark.parametrize("cross", [False, True])
def test_b005_fix10_inbound_flag_type_blocks_every_channel(bad, channel, cross):
    r = fix5_probe(channel); r["quantity_proof"] = {}
    if cross:
        r.update(stock_location="NL", supplier_location="NL")
    p = profile(); p["markets"][1]["vat_regime"]["inbound_included"] = bad
    for b in bands(r, p):
        assert "profile_unavailable" in b["flags"]
        assert not b["floors"] and not b["with_band"]


@pytest.mark.parametrize("bad", FIX10_BAD_FLAGS)
@pytest.mark.parametrize("flag", ["roas_rule_enforced", "basket_below_item_floor_enabled"])
def test_b005_fix10_boolean_settings_are_strict(flag, bad):
    p = profile(); p["values"][flag] = bad
    for b in bands(p=p):
        assert "settings_unavailable" in b["flags"]
        assert not b["floors"] and not b["with_band"]


@pytest.mark.parametrize("channel", ["direct", "tiktok", "amazon_fba"])
@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("flag", [False, True])
def test_b005_fix10_real_booleans_preserve_bytes(channel, cross, flag):
    r = fix5_probe(channel); r["quantity_proof"] = {}
    if cross:
        r.update(stock_location="NL", supplier_location="NL")
    p = profile(); p["markets"][1]["vat_regime"]["inbound_included"] = flag
    legacy = bands(r, p)
    for b in legacy:
        for key in ('band_upper', 'band_lower', 'floor', 'band_quantity'):
            b.pop(key)
        for key in ('gp_flag', 'requires_manager_approval', 'gp_flag_reason', 'gp_flag_detail'):   # PR-A P08 flag fields (gp_flags.py)
            b.pop(key, None)
    got = hashlib.sha256(json.dumps(legacy, default=str, sort_keys=True).encode()).hexdigest()
    assert got == FIX10_BOOLEAN_GOLDEN[f"{channel}:{cross}:{flag}"]


FIX10_BOOLEAN_GOLDEN = {'direct:False:False': 'a1a73c3b9cf602fd60fde389310029ae466733e2c6e1af11ec116daf80d97474',
 'direct:False:True': 'a8476c364971a675859e5271fe40bae574fd6f0b36ec059f83fccf8b5c0edd37',
 'direct:True:False': '2cde9ff4e2180e826301e6daa3bf8bc906d04248a73768a8ec17cef8338cbda8',
 'direct:True:True': 'b683a2574b215b64871019fde2cdc15c63d147a88df06dcb95a6c32bdd82b8a8',
 'tiktok:False:False': '720b7d4152abf1f9e2703cae1e55bf7acd243f3bb325e24e491ce39ae3ae31bb',
 'tiktok:False:True': '7156578ff2fcf8aa10282a518eca6acfbc2b10a46d4638ac8d5ec1cc8eba6d93',
 'tiktok:True:False': '7b70f46891f0581522dd3297925255bad1bd1e6ca06ac3c586a27e9ab79ff0c9',
 'tiktok:True:True': '0c6ff4bec534f8791557d47a0317e7f434dff98a548da1d1ae8a77a6cd2ef558',
 'amazon_fba:False:False': '69a99932e578720b9fba82478e1a460fc53dadb6675a004aa07fd36319a39a3e',
 'amazon_fba:False:True': '7858193ad5ff9d3f8d23fef3eaadccc35bb031762a837f7a524bbafb79545feb',
 'amazon_fba:True:False': 'dd0933674a6f8f91539222ec90b891a4615ee4297b291546c890d11df892b6a7',
 'amazon_fba:True:True': 'c5501cd35cc774ce2d2fa8d80505d6cb0f66306a682311343978378a9dab828b'}


@pytest.mark.parametrize("bad", FIX10_BAD_FLAGS)
@pytest.mark.parametrize("flag", ["identity_verified", "fms_complete", "cohort_complete", "production_eligible"])
def test_b005_fix10_market_fact_flags_are_strict(flag, bad):
    from scripts.spine.market import checked_context, evaluate_row
    context = dict(source="FMS", price_basis="Offer Price", identity_verified=True,
        workflow="B1", workspace_id="11111111-1111-4111-8111-111111111111",
        input_version="v", run_id="r", computed_at=NOW.isoformat(),
        input_receipt_ids=["proof"], source_versions={"fms": "v"},
        fms_complete=True, cohort_complete=True)
    r = dict(tier="T3", reason="", cost_market=10, ship_per_unit=2,
             unit_gain=12, sales_rank=5, production_eligible=True)
    if flag == "identity_verified":
        context[flag] = bad
        with pytest.raises(ValueError, match="SPINE_IDENTITY_OR_WORKFLOW"):
            checked_context("UK", context)
        return
    if flag == "production_eligible":
        r[flag] = bad
    else:
        context[flag] = bad
    if flag == "fms_complete":
        r["reason"] = "no_supplier"
    got = evaluate_row(r, "UK", context, None)
    assert got["rank_status"] == "UNRANKED"
    assert ("UNKNOWN:MATCH_EVIDENCE" if flag == "fms_complete" else
            "UNKNOWN:ELIGIBILITY" if flag == "production_eligible" else "UNKNOWN:RANK_COHORT") in got["unknowns"]


@pytest.mark.parametrize("bad", FIX10_BAD_FLAGS)
@pytest.mark.parametrize("flag", ["ok", "ready"])
def test_b005_fix10_gp_provider_flags_are_strict(flag, bad, monkeypatch):
    from types import SimpleNamespace
    from test_strategy_bands import settings
    body = {"ok": True, "settings": {"ready": True, "current": settings()}}
    (body if flag == "ok" else body["settings"])[flag] = bad
    response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: body)
    provider = SimpleNamespace(post=lambda *args, **kwargs: response)
    monkeypatch.setitem(sys.modules, "requests", provider)
    monkeypatch.setenv("GP_API_URL", "https://fixture.invalid")
    monkeypatch.setenv("GP_API_TOKEN", "fixture")
    with pytest.raises(sp.StrategyGPSettingsError, match="gp_settings_api_unavailable"):
        sp.strategy_gp_settings()


@pytest.mark.parametrize("flag", [False, True])
@pytest.mark.parametrize("setting", ["roas_rule_enforced", "basket_below_item_floor_enabled"])
def test_b005_fix10_real_boolean_settings_preserve_bands(flag, setting):
    p = profile(); p["values"][setting] = flag
    assert bands(p=p) == bands(p=profile())


@pytest.mark.parametrize('identity', [18, None, True, 17.0])
def test_b005_fix11_spine_binds_receipt_identity_not_row_claim(identity):
    first = row()
    second = copy.deepcopy(first)
    second.update(ean13='second', product_key=17, channel_fee_inputs=facts())
    packet = {'channel_fee_product_id': '17', 'channel_fee_market': 'UK',
              'channel_fee_inputs': facts(), 'input_receipt_ids': ['h04'], 'settings': {'market':'UK'}}
    identities = {first['ean13']: {'upi_status':'RESOLVED', 'product_key':17},
                  'second': {'upi_status':'RESOLVED', 'product_key':identity}}
    got = sp.strategy_spine_rows([first, second], identities, packet)
    assert got[0]['channel_fee_inputs'] == facts()
    assert got[1]['channel_fee_inputs'] == []
    assert got[0]['input_receipt_ids'] == ['h04']
    assert got[1]['input_receipt_ids'] == []
    assert second['channel_fee_inputs'] == facts()


@pytest.mark.parametrize('variable', ['tiktok_commission_rate_reduced', 'tiktok_commission_rate',
    'tiktok_smart_promotions_pct', 'tiktok_returns_provision_pct'])
@pytest.mark.parametrize('bad', [-.04, float('nan'), float('inf')])
def test_b005_fix11_each_tiktok_component_invalid(variable, bad):
    r = row(); r['sales_channel'] = 'tiktok'
    original = tiktok_fees._var
    with patch.object(tiktok_fees, '_var', side_effect=lambda k: bad if k == variable else original(k)):
        b = bands(r)[0]
    assert not b['floors'] and 'channel_fee_unavailable' in b['flags']


@pytest.mark.parametrize('component', ['referral_fee', 'effective_referral_rate', 'closing_fee',
    'digital_services_fee', 'total_amazon_selling_fees', 'fba_fulfilment_cost', 'storage_cost', 'fee_discount'])
@pytest.mark.parametrize('bad', [-.01, float('nan'), float('inf')])
def test_b005_fix11_each_fba_line_invalid(component, bad):
    r = row(); r['sales_channel'] = 'amazon_fba'
    real = calculator.calculate
    def corrupt(*a, **kw):
        result = real(*a, **kw)
        result['breakdown'][component] = bad
        return result
    with patch.object(calculator, 'calculate', side_effect=corrupt):
        b = bands(r)[0]
    assert not b['floors'] and 'channel_fee_unavailable' in b['flags']


@pytest.mark.parametrize('confidence', [10**400, -(10**400), 10**5000, D('sNaN'), {}, [], None, True], ids=['huge', 'negative_huge', 'oversized', 'snan', 'mapping', 'list', 'missing', 'bool'])
def test_b005_fix13_extreme_confidence_only_blocks_affected_channel(confidence):
    r = row()
    r['channel_fee_inputs'] = facts()
    r['channel_fee_inputs'][0]['confidence'] = confidence
    got = bands(r)
    assert [b['channel'] for b in got] == ['direct', 'tiktok', 'amazon_fba']
    assert got[0]['floors'] and got[2]['floors']
    assert got[1]['flags'] == ['channel_fee_unavailable']
    assert not got[1]['floors'] and not got[1]['with_band']


@pytest.mark.parametrize('year', [1, 9999])
@pytest.mark.parametrize('offset', [-23, -1, 0, 1, 23])
def test_b005_extreme_supplier_and_channel_timestamps(year, offset):
    from datetime import datetime, timedelta, timezone
    stamp = datetime(year, 1 if year == 1 else 12, 1 if year == 1 else 31,
                     tzinfo=timezone(timedelta(hours=offset)))
    meta = dict(state='VALUE', value_type='number', expected_value_type='number',
                currency='GBP', confidence=1, observed_at=stamp.isoformat())
    assert 'input_stale_or_unknown' in sp.strategy_input_flags(meta, 'GBP', NOW, 24)
    for channel in ('tiktok', 'amazon_fba'):
        r = row(); r['sales_channel'] = channel; r['channel_fee_inputs'] = facts()
        next(f for f in r['channel_fee_inputs'] if f['channel'] == channel)['observed_at'] = stamp.isoformat()
        b = bands(r)[0]
        assert not b['floors'] and not b['with_band']
    meta['observed_at'] = NOW.isoformat()
    assert 'input_stale_or_unknown' in sp.strategy_input_flags(meta, 'GBP', stamp, 24)


def test_b005_hostile_channel_fee_fact_fields_and_now():
    from datetime import datetime, timezone
    hostile = [10**10000, float('nan'), float('inf'), [['nested']], {}, b'bytes',
               '\ud800', datetime.min.replace(tzinfo=timezone.utc),
               datetime.max.replace(tzinfo=timezone.utc)]
    for channel in ('tiktok', 'amazon_fba'):
        base = next(f for f in facts() if f['channel'] == channel)
        for field in base:
            for value in hostile:
                fact = dict(base); fact[field] = value
                cost, flag = sp.strategy_channel_fee(dict(sales_channel=channel, channel_fee_inputs=[fact]),
                    dict(id='UK', currency='GBP'), D(1000), NOW, 24)
                assert cost is None and flag, (channel, field, type(value))
        for value in [*hostile, NOW.isoformat()]:
            cost, flag = sp.strategy_channel_fee(dict(sales_channel=channel, channel_fee_inputs=[base]),
                dict(id='UK', currency='GBP'), D(1000), value, 24)
            assert cost is None and flag


@pytest.mark.parametrize('stamp', ['0001-01-01T00:00:00+01:00', '9999-12-31T23:59:59-01:00'])
def test_b005_extreme_fact_refuses_only_affected_rows_and_channels(stamp):
    bad = row(); bad['channel_fee_inputs'] = facts()
    bad['input_metadata']['supplier_price']['observed_at'] = stamp
    good = row(); good['channel_fee_inputs'] = facts()
    got = generate([bad, good], pricing_settings=profile(), profile_channels_only=True)['bands']
    assert len(got) == 6
    assert all(not b['floors'] and not b['with_band'] for b in got[:3])
    assert all(b['floors'] for b in got[3:])
    good['channel_fee_inputs'][0]['observed_at'] = stamp
    got = generate([good], pricing_settings=profile(), profile_channels_only=True)['bands']
    assert got[0]['floors'] and not got[1]['floors'] and got[2]['floors']
