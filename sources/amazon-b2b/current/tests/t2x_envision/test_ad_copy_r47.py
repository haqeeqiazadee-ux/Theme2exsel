"""R47 approved ad copy (ADS-STRATEGY-NO-PRICE section 5): the audit, the mirror in the Ads script, the pinned line 2, the paused/brand audit.

python -m pytest -q tests/t2x_envision/test_ad_copy_r47.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))
import ad_copy as ac  # noqa: E402

NODE = shutil.which("node")
node_only = pytest.mark.skipif(NODE is None, reason="node not installed")
JS = (DYN / "google_ads_script.js").read_text(encoding="utf-8")


def good(name="Xerox Toner 006R04377 Black", moq=4):
    return ac.build(name, moq)


def test_a_normal_lot_gets_line1_the_fixed_line2_and_only_approved_lines_all_within_google_limits():
    heads, descs, why = good()
    assert why == "" and heads[0] == "Xerox Toner 006R04377 Black" and heads[1] == ac.LINE2
    assert set(heads[1:]) <= set(ac.headline_texts()) and set(descs) <= set(ac.description_texts())
    assert all(len(h) <= 30 for h in heads) and all(len(d) <= 90 for d in descs) and len(heads) >= 3 and len(descs) >= 2


@pytest.mark.parametrize("bad", [
    "£178.24", "$5", "€9", "12.99", "1,299.00", "20%", "from 5 units", "from £5", "5 below Amazon", "lot total", "Lot Total shown", "Trade Prices",
    "trade price", "Official Site", "Authorised dealer", "authorized", "Partner", "Best price", "cheapest", "Sign In With Google To Buy",
    "WhatsApp our trade desk", "Prices Shown On Every Page",
    "Available From Our Warehouse", "Priced Below Market", "Ships from stock", "See below",
])
def test_the_audit_rejects_money_percent_from_below_lot_total_trade_prices_and_forbidden_claims_in_any_headline_or_description(bad):
    heads, descs, _ = good()
    assert ac.audit(heads[:3] + [bad], descs) != "", "headline"
    assert ac.audit(heads, [descs[0], bad]) != "", "description"
    assert ac.build(bad, 4)[2] != "", "line 1 (the product name) is checked too"


def test_the_audit_rejects_anything_not_on_the_list_even_when_it_is_harmless_and_negative_control_the_real_copy_passes():
    heads, descs, _ = good()
    assert ac.audit(heads[:3] + ["Fast Friendly Service"], descs) == "R47: headline not on the approved list"
    assert ac.audit(heads, [descs[0], "Great stock for every business buyer."]) == "R47: description not on the approved list"
    assert ac.audit(heads, descs) == ""


def test_line2_must_be_the_fixed_line_and_headlines_and_descriptions_must_fit_google_limits():
    heads, descs, _ = good()
    assert ac.audit([heads[0], heads[2], heads[1]] + heads[3:], descs) != ""
    assert ac.audit(heads[:1] + [ac.LINE2] + ["x" * 31, "Live Stock On The Page"], descs) != ""
    assert all(len(t) <= 30 for t in ac.headline_texts()) and all(len(t) <= 90 for t in ac.description_texts())


def test_a_lot_with_a_minimum_order_of_one_gets_no_ad_because_the_pinned_line_would_be_untrue():
    for moq in (1, 0, None, "x"):
        assert ac.build("Xerox Toner", moq)[2] != "", moq
    assert ac.build("Xerox Toner", 2)[2] == ""


def test_the_buy_online_no_account_line_follows_the_guest_checkout_flag(monkeypatch):
    assert "Buy Online, No Account Needed" in good()[0]
    monkeypatch.setattr(ac, "GUEST_CHECKOUT_PUBLIC", False)
    heads, _, why = good()
    assert why == "" and "Buy Online, No Account Needed" not in heads


def test_stale_lines_are_gone_from_every_list():
    allt = " ".join(ac.headline_texts() + ac.description_texts())
    for stale in ("Sign In With Google", "WhatsApp", "Official", "Talk To Our Trade Desk", "Trade Prices"):
        assert stale.lower() not in allt.lower(), stale


@node_only
def test_the_ads_script_mirrors_the_lists_and_the_forbidden_pattern(tmp_path):
    for name, val in (("LINE2", ac.LINE2), ("APPROVED_HEADLINES", ac.headline_texts()), ("APPROVED_DESCRIPTIONS", ac.description_texts())):
        assert f"var {name} = {json.dumps(val)};" in JS, name
    assert "/" + ac.FORBIDDEN_CLAIMS.pattern + "/i" in JS
    line = next(x for x in JS.splitlines() if x.startswith("var FORBIDDEN_RE"))
    samples = ["Official Site", "Authorised", "Partner", "Best Toner", "cheapest", "Trade Prices", "lot total", "WhatsApp us", "Sign in with Google", "Live Stock On The Page",
               "Xerox Toner 006R04377 Black", "Estimated delivery", "Bulk Lots Only, Not Singles", "UK Mainland Delivery Included", "Delivery Included", "Delivery is included", "Free UK Delivery",
               "Free Shipping", "Shipping included", "Including UK delivery", "Delivery costs included", "UK delivery charges are included", "Shipping fees included", "Includes UK mainland delivery", "Postage and packing included", "Stock, order details and delivery are on the page"] + ac.headline_texts() + ac.description_texts()
    probe = tmp_path / "p.js"
    probe.write_text(line + "\nvar t = " + json.dumps(samples) + ";\nconsole.log(JSON.stringify(t.map(function (x) { return FORBIDDEN_RE.test(x); })));", encoding="utf-8")
    out = json.loads(subprocess.run([NODE, str(probe)], capture_output=True, text=True, timeout=30).stdout)
    assert out == [bool(ac.FORBIDDEN_CLAIMS.search(x)) for x in samples]


DELIVERY_CLAIMS = ["UK Mainland Delivery Included", "Delivery Included", "Delivery is included", "Free UK Delivery", "Free Shipping", "Shipping included", "Including UK delivery", "Free Postage", "Delivery costs included", "UK delivery charges are included", "Shipping fees included", "Includes UK mainland delivery", "Postage and packing included", "Carriage included"]


def test_pp9_no_ad_text_may_claim_delivery_is_included():
    """R54: remote-mainland supplements exist, so the superseded headline is gone from the pool and every delivery-included claim is rejected."""
    assert "UK Mainland Delivery Included" not in ac.headline_texts()
    assert not any(re.search("deliver.*includ|includ.*deliver", t, re.I) for t in ac.headline_texts() + ac.description_texts())
    for claim in DELIVERY_CLAIMS:
        assert ac.claim_problem(claim) != "", claim   # rejected as a forbidden claim or (costs, charges, fees) already as a price word
        assert ac.audit(["Toner 006R04377", ac.LINE2, claim], ac.description_texts()) != "", claim
    # negative control: the true description line (delivery is shown on the page, not claimed as included) stays allowed
    assert ac.claim_problem("Sold in trade lots with a minimum order. Stock, order details and delivery are on the page") == ""
    assert "Mainland Delivery" not in JS


HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const sc = JSON.parse(process.argv[3]);
const out = {heads: null, descs: null};
const ag = {newAd: () => ({responsiveSearchAdBuilder: () => { const b = {withHeadlines: (h) => { out.heads = h; return b; }, withDescriptions: (d) => { out.descs = d; return b; },
  withFinalUrl: () => b, withPath1: () => b, build: () => ({isSuccessful: () => true})}; return b; }})};
const ctx = {Logger: {log() {}}, Utilities: {}, AdsApp: {}, SpreadsheetApp: {}, Date: Date};
vm.createContext(ctx); vm.runInContext(src, ctx);
vm.runInContext('buildAd', ctx)(ag, sc.r);
console.log(JSON.stringify(out));
"""


@node_only
def test_the_script_pins_the_fixed_line_to_headline_position_2_and_nothing_else(tmp_path):
    heads, descs, _ = good()
    (tmp_path / "h.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "s.js").write_text(JS.replace("PASTE_CONTROL_SHEET_ID_HERE", "SHEET"), encoding="utf-8")
    r = {"headlines": heads, "descriptions": descs, "url": "https://x/"}
    out = json.loads(subprocess.run([NODE, str(tmp_path / "h.js"), str(tmp_path / "s.js"), json.dumps({"r": r})], capture_output=True, text=True, timeout=30).stdout)
    pinned = [h for h in out["heads"] if isinstance(h, dict)]
    assert pinned == [{"text": ac.LINE2, "pinning": "HEADLINE_2"}] and out["heads"][1] == pinned[0]
    assert [h for h in out["heads"] if isinstance(h, str)] == [heads[0]] + heads[2:]


def test_the_editor_csv_builder_has_no_brand_campaign_and_no_hardcoded_ad_text():
    src = (DYN.parent / "build_editor_from_control.py").read_text(encoding="utf-8")
    assert "g3, home" not in src   # the published brand campaign is managed by the Ads script, never by an Editor import
    texts = re.findall(r'(?:Headline|Description)_\d="([^"]+)"', src)
    assert texts == [], texts   # ad text comes from the control sheet, never a literal in the builder


@node_only
@pytest.mark.parametrize("bid", [0, -1, "", "  ", "bad", "Infinity", None, True, False, {}, [], {"valueOf": 1}, "date", 0.35, "0.35"])
@pytest.mark.parametrize("mode", ["normal", "preview", "halt", "build"])
def test_max_cpc_never_defaults_or_bids_when_invalid(tmp_path, bid, mode):
    harness = r"""
const fs = require('fs'), vm = require('vm');
const out = {bids: [], built: 0, paused: [], logs: [], include: null};
const rawBid = JSON.parse(process.argv[3]), mode = process.argv[4];
const bid = rawBid === 'date' ? new Date('2026-01-01T00:00:00Z') : rawBid;
const it = a => { let i=0; return {hasNext:()=>i<a.length, next:()=>a[i++]}; };
const group = name => ({getName:()=>name, getCampaign:()=>({getName:()=> 'G1 Trade IT & print'}), isEnabled:()=>true,
 pause:()=>out.paused.push(name), isPaused:()=>false, bidding:()=>({setCpc:x=>out.bids.push(x)})});
const groups = [group('existing [1]'), group('duplicate [1]'), group('unmanaged')];
const builder = {withName:()=>builder, withCpc:x=>{out.bids.push(x);return builder;}, withStatus:()=>builder,
 build:()=>{out.built++;return {isSuccessful:()=>false};}};
const ctx = {Logger:{log:x=>out.logs.push(x)}, AdsApp:{adGroups:()=>({withCondition:()=>({get:()=>it(groups)})}),
 campaigns:()=>({withCondition:()=>({get:()=>it([{newAdGroupBuilder:()=>builder,isEnabled:()=>false}])})}),
 getExecutionInfo:()=>({isPreview:()=>mode==='preview'})}};
vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[2],'utf8'),ctx);
const headers=['store_id','campaign','include','max_cpc','headlines','descriptions'];
const rows=ctx.readControl({getDataRange:()=>({getValues:()=>[headers,['1','G1','TRUE',bid,'Toner','Clean'],['2','G1','TRUE',bid,'Toner','Clean']]})});
out.include=rows.map(r=>r.include); out.nan=rows.map(r=>Number.isNaN(r.max_cpc));
ctx.writePerf=()=>{};ctx.backstop=()=>{};ctx.auditPriceInventory=()=>{};ctx.brandRun=()=>{};ctx.syncAd=()=>true;ctx.enableParts=()=>{};
if(mode==='halt')ctx.haltAll(null,'test halt','today');
else if(mode==='build')ctx.buildAdGroup(rows[1],[]);
else ctx.normalRun({},rows,'today','',0);
console.log(JSON.stringify(out));
"""
    probe = tmp_path / "bid.js"
    probe.write_text(harness, encoding="utf-8")
    run = subprocess.run([NODE, str(probe), str(DYN / "google_ads_script.js"), json.dumps(bid), mode], capture_output=True, text=True, timeout=30, check=True)
    out = json.loads(run.stdout)
    valid = bid in (0.35, "0.35")
    assert out["include"] == [True, True]
    if bid is None or isinstance(bid, (bool, dict, list)) or bid == "date":
        assert out["nan"] == [True, True]
    assert out["bids"] == ([0.35, 0.35] if valid and mode in ("normal", "preview") else [0.35] if valid and mode == "build" else [])
    assert out["built"] == int(valid and mode != "halt")
    if mode in ("normal", "preview", "halt"):
        assert "duplicate [1]" in out["paused"] and "unmanaged" not in out["paused"]
        assert ("existing [1]" in out["paused"]) == (not valid or mode == "halt")
    if not valid and mode in ("normal", "preview"):
        assert "max_cpc" in " ".join(out["logs"]) and "no bid" in " ".join(out["logs"])
