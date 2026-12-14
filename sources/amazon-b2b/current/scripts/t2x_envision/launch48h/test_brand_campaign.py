"""The Ads script controls the one brand campaign (R22): EUR limits against EUR cost, never enables, halts with the engine.

Runs the REAL script in node against fakes, with negative controls (over a limit -> pause; missing/stale heartbeat -> halt;
not armed -> halt; a wrong currency -> pause; an unreadable figure -> pause). The campaign must never be enabled by the script.

python -m pytest -q scripts/t2x_envision/launch48h/test_brand_campaign.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
NODE = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
SRC = (HERE / "dynamic" / "google_ads_script.js").read_text(encoding="utf-8")

HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const sc = JSON.parse(process.argv[3]);
const out = {enables: [], paused: [], logs: [], perf: null, budget: null, kwPaused: [], adsPaused: [], mutations: [], queries: []};
const num = (v) => (v === 'x' ? NaN : v === 'null' ? null : v === 'empty' ? '' : v);
function it(arr) { let i = 0; return {hasNext: () => i < arr.length, next: () => arr[i++]}; }
const kws = (sc.keywords || []).map((k) => ({getText: () => k.text, getMatchType: () => k.match, pause: () => { out.kwPaused.push(k.text); }}));
const brand = sc.noCampaign ? null : {
  getId() { return sc.campaignId === undefined ? 24601366510 : sc.campaignId; },
  enabled: sc.enabled !== false, budget: sc.budget === undefined ? 5 : sc.budget,
  isEnabled() { return this.enabled; },
  enable() { out.enables.push('brand'); throw new Error('enable called'); },
  pause() { this.enabled = false; out.paused.push('brand'); },
  getBudget() { const s = this; return {getAmount: () => s.budget, setAmount: (v) => { s.budget = v; out.budget = v; }}; },
  keywords: () => ({withCondition: () => ({get: () => it(kws)})}),
  getStatsFor(a) {
    const o = a === 'TODAY' ? (sc.day === undefined ? 0 : sc.day) : (sc.cost === undefined ? 0 : sc.cost);
    return {getCost: () => num(o), getClicks: () => 10, getConversions: () => num(sc.conv === undefined ? 1 : sc.conv), getAverageCpc: () => 1, getImpressions: () => 100};
  },
};
const brand2 = (sc.dupes && brand) ? Object.assign(Object.create(brand), {getId() { return 777; }, enabled: sc.dupe2Enabled !== false, pause() { this.enabled = false; out.paused.push('brand2'); }}) : null;
const NAME = 'G3 Brand exact';
// R45 inventory fakes: enabled RSAs (sc.ads: {id, heads, descs, paths}) and assets per level (sc.campaignAssets / adGroupAssets / customerAssets)
const rsa = (a) => ({asType: () => ({responsiveSearchAd: () => ({getHeadlines: () => a.heads.map((t, i) => ({text: t, pinning: a.pins ? a.pins[i] : (a.unpinned || t !== 'Bulk Lots Only, Not Singles' ? null : 'HEADLINE_2')})), getDescriptions: () => a.descs.map((t) => ({text: t})),
  getPath1: () => (a.paths || ['trade', ''])[0], getPath2: () => (a.paths || ['trade', ''])[1]})}), getType: () => a.type || 'RESPONSIVE_SEARCH_AD', pause: () => { out.adsPaused.push(a.id); }});
const adChain = {conds: [], withCondition(x) { this.conds.push(x); return this; },
  get() { const brandQ = this.conds.some((x) => x.indexOf(NAME) >= 0); this.conds = []; return it(((brandQ ? sc.ads : sc.productAds) || []).map(rsa)); }};
const nowZ = new Date().toISOString().slice(0, 19) + 'Z';
// R47: brand_total_eur is the engine's ledger reservation for the own-name campaign; the default (1000) keeps the older scenarios clear of it, the R47 tests set 15
const H = sc.noBrandCol ? ['updated_utc', 'stop', 'perf_read', 'generation'] : sc.noTotalCol ? ['updated_utc', 'stop', 'perf_read', 'generation', 'brand_stop'] : ['updated_utc', 'stop', 'perf_read', 'generation', 'brand_stop', 'brand_total_eur'];
const bs = sc.brandStop || '';
const resv = sc.reservation === undefined ? 1000 : sc.reservation;
const row = (t, stop) => (sc.noBrandCol ? [t, stop, 'ok', 'g1'] : sc.noTotalCol ? [t, stop, 'ok', 'g1', bs] : [t, stop, 'ok', 'g1', bs, resv]);
const metaRows = sc.heartbeat === 'missing' ? null
  : sc.heartbeat === 'stale' ? [H, row('2026-12-02T05:00:00Z', '')]
  : sc.heartbeat === 'notarmed' ? [H, row(nowZ, 'not armed (no tranche start date). EUR limits: seed 500.0')]
  : [H, row(nowZ, '')];
const ctlHeader = ['store_id', 'campaign', 'include', 'max_cpc', 'ad_group', 'final_url', 'keywords', 'headlines', 'descriptions', 'reason', 'generation'];
const control = [ctlHeader, ['#end', '', '', '', '', '', '', '', '', '', 'g1']];
function sheet(rows, name) { return {getDataRange: () => ({getValues: () => rows}), clearContents: () => {}, getRange: () => ({setValues: (v) => { if (name === 'google_perf') out.perf = v; }})}; }
const ctx = {
  Logger: {log: (m) => out.logs.push(String(m))}, Utilities: {formatDate: () => '20261202'},
  AdsApp: {
    adGroups: () => ({withCondition: () => ({get: () => it([])})}),
    campaigns: () => ({withCondition: (c) => ({get: () => it(c.indexOf(NAME) >= 0 && brand ? (sc.dupes ? [brand, brand2] : [brand]) : [])})}),
    ads: () => adChain,
    mutate: (op) => { out.mutations.push(op); return {isSuccessful: () => !sc.mutateFails, getErrorMessages: () => 'denied'}; },
    search: (q) => {
      out.queries.push(q);
      if (q.indexOf('campaign_budget.period') >= 0) {
        if (sc.noBudgetRow) return it([]);
        return it([{campaignBudget: {period: sc.period || 'CUSTOM_PERIOD', totalAmountMicros: sc.totalMicros === undefined ? String(Math.round((sc.total === undefined ? 1000 : sc.total) * 1e6)) : sc.totalMicros}}]);
      }
      // PP-6 invariant queries (defaults satisfy every invariant)
      if (sc.invariantsThrow && q.indexOf('campaign_shared_set') >= 0) throw new Error('GAQL failed');
      if (q.indexOf('bidding_strategy_type') >= 0) return it([{campaign: {biddingStrategyType: sc.bidding || 'MANUAL_CPC'}}]);
      if (q.indexOf('geo_target_type_setting') >= 0) return it([{campaign: {geoTargetTypeSetting: {positiveGeoTargetType: sc.geoType || 'PRESENCE'}}}]);
      if (q.indexOf('campaign_criterion.location') >= 0) {
        const locs = (sc.locations || ['geoTargetConstants/2826']).concat(q.indexOf("campaign_criterion.status != 'REMOVED'") < 0 ? (sc.removedLocations || []) : []);   // GAQL returns REMOVED rows unless filtered
        return it(locs.map((g) => ({campaignCriterion: {location: {geoTargetConstant: g}}})));
      }
      if (q.indexOf('FROM ad_group WHERE') >= 0) return it([{adGroup: {id: 11, cpcBidMicros: sc.agBid === undefined ? '200000' : sc.agBid, finalUrlSuffix: sc.agSuffix || ''}}]);
      if (q.indexOf('FROM ad_group_criterion') >= 0) return it((sc.gaqlKeywords || [['envision connect', 'EXACT'], ['envisionconnect', 'EXACT'], ['envision-connect', 'EXACT']]).map((kw) => ({adGroupCriterion: Object.assign({keyword: {text: kw[0], matchType: kw[1]}}, sc.kwBid === undefined ? {} : {cpcBidMicros: sc.kwBid}, sc.kwSuffix ? {finalUrlSuffix: sc.kwSuffix} : {})})));
      if (q.indexOf('asset.final_urls') >= 0) return it(sc.brandAssets || []);
      if (q.indexOf('campaign.final_url_suffix, campaign.name') >= 0) return it([{campaign: {finalUrlSuffix: sc.campSuffix || ''}}]);
      if (q.indexOf('FROM ad_group_ad') >= 0) {
        if (sc.noEnabledAd) return it([]);
        const GOOD_H = ['Envision Connect', 'Bulk Lots Only, Not Singles', 'Minimum Order Applies', 'Live Stock On The Page', 'IT Hardware & Print Supplies', 'UK VAT Invoice On Every Order', 'Buy Online, No Account Needed', 'Ask For One Written Quote'];
        const GOOD_D = ['Sold in trade lots with a minimum order. Stock, order details and delivery are on the page', 'Check out online, or ask our trade desk for one written quote.'];
        const heads = (sc.heads || GOOD_H).map((t) => ({text: t, pinnedField: t === 'Bulk Lots Only, Not Singles' ? (sc.pin === undefined ? 'HEADLINE_2' : sc.pin) : (sc.otherPin && t === 'Envision Connect' ? sc.otherPin : 'UNSPECIFIED')}));
        const mk = (extra) => Object.assign({adGroup: {id: 11}, adGroupAd: {ad: {type: sc.adType || 'RESPONSIVE_SEARCH_AD', finalUrls: sc.adUrls || ['https://envision-connect.com/'], finalUrlSuffix: sc.adSuffix === undefined ? 'utm_source=google&utm_medium=cpc&utm_campaign=g3-brand-exact' : sc.adSuffix, responsiveSearchAd: {headlines: heads, descriptions: (sc.descs || GOOD_D).map((t) => ({text: t}))}}}}, extra);
        return it(sc.twoAds ? [mk(), mk()] : [mk()]);
      }
      if (q.indexOf('campaign_shared_set') >= 0) return it(sc.noNegList ? [] : [{campaignSharedSet: {sharedSet: 'customers/1/sharedSets/9'}}]);
      if (q.indexOf('FROM campaign_asset') >= 0) { if (sc.assetQueryThrows) throw new Error('GAQL failed'); return it(sc.campaignAssets || []); }
      if (q.indexOf('FROM ad_group_asset') >= 0) return it(sc.adGroupAssets || []);
      if (q.indexOf('FROM customer_asset') >= 0) return it(sc.customerAssets || []);
      const ns = {targetGoogleSearch: sc.search !== false, targetSearchNetwork: !!sc.partners, targetPartnerSearchNetwork: !!sc.partnerNet, targetContentNetwork: !!sc.display};
      const row = {campaign: {advertisingChannelType: sc.channel || 'SEARCH', networkSettings: ns}}; return it(sc.noSettings ? [] : [row]); },
    currentAccount: () => ({getCurrencyCode: () => sc.currency || 'EUR', getStatsFor: () => ({getCost: () => num(sc.acct === undefined ? 0 : sc.acct)})}),
  },
  SpreadsheetApp: {openById: () => ({getSheetByName: (n) => n === 'control_meta' ? (metaRows ? sheet(metaRows, n) : null)
                    : n === 'google_control' ? sheet(control, n) : sheet([['store_id']], n)})},
  Date: Date,
};
vm.createContext(ctx);
vm.runInContext(src + ' ;main();', ctx);
out.brandEnabled = brand ? brand.enabled : null;
console.log(JSON.stringify(out));
"""


def run(tmp_path: Path, brand_id: str | None = None, **sc) -> dict:   # None = the id the script ships with; "" = no id configured
    h = tmp_path / "harness.js"
    h.write_text(HARNESS, encoding="utf-8")
    s = tmp_path / "script.js"
    src = SRC.replace("PASTE_CONTROL_SHEET_ID_HERE", "SHEET")
    if brand_id is not None:
        src, n = re.subn(r"(var BRAND = \{name: 'G3 Brand exact', id: )'[0-9]*',", lambda m: f"{m.group(1)}'{brand_id}',", src, count=1)
        assert n == 1
    s.write_text(src, encoding="utf-8")
    sc.setdefault("keywords", [{"text": "[envision connect]", "match": "EXACT"}])
    r = subprocess.run([NODE, str(h), str(s), json.dumps(sc)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    res = json.loads(r.stdout)
    assert res["enables"] == [], "the script must never enable the brand campaign"
    return res


pytestmark = pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")


def test_a_healthy_brand_campaign_is_left_running_and_its_spend_is_reported_as_store_zero(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1)
    assert r["brandEnabled"] is True and r["paused"] == [] and r["budget"] is None
    brand_rows = [x for x in r["perf"] if x[8] == "BRAND"]
    assert brand_rows and brand_rows[0][0] == "0" and brand_rows[0][2] == 20 and brand_rows[0][9] == "20261202"


def test_r47_the_campaign_needs_a_total_budget_not_above_its_ledger_reservation(tmp_path: Path) -> None:
    ok = run(tmp_path, cost=3, acct=3, reservation=15, total=15)
    assert ok["brandEnabled"] is True and ok["paused"] == [], "negative control: total == reservation runs"
    assert run(tmp_path, cost=3, acct=3, reservation=15, total=14.5)["brandEnabled"] is True, "a smaller total is allowed"
    for label, sc in (("total above the reservation", dict(total=15.01)), ("daily budget only", dict(period="DAILY")), ("no total amount", dict(totalMicros="0")),
                      ("unreadable total", dict(totalMicros="x")), ("budget row unreadable", dict(noBudgetRow=True)),
                      ("no reservation column", dict(noTotalCol=True)), ("blank reservation", dict(reservation="")), ("zero reservation", dict(reservation=0))):
        r = run(tmp_path, cost=3, acct=3, **{"reservation": 15, "total": 15, **sc})
        assert r["brandEnabled"] is False, label
    assert any("above its ledger reservation" in x for x in run(tmp_path, cost=3, acct=3, reservation=15, total=15.01)["logs"])


def test_r47_the_campaign_never_has_its_daily_budget_touched_any_more(tmp_path: Path) -> None:
    r = run(tmp_path, budget=20, cost=3, acct=3, reservation=15, total=15)
    assert r["budget"] is None and r["brandEnabled"] is True


def test_only_brand_exact_keywords_survive(tmp_path: Path) -> None:
    kw = [{"text": "[envision connect]", "match": "EXACT"}, {"text": "envision connect", "match": "BROAD"},
          {"text": "[unifi switch]", "match": "EXACT"}, {"text": "\"envision-connect\"", "match": "PHRASE"}]
    r = run(tmp_path, keywords=kw)
    assert sorted(r["kwPaused"]) == sorted(["envision connect", "[unifi switch]", "\"envision-connect\""])


@pytest.mark.parametrize("cost,pauses", [(0, False), (14.99, False), (15.0, True), (16, True)])
def test_r47_the_campaign_pauses_when_its_spend_reaches_its_ledger_reservation(tmp_path: Path, cost: float, pauses: bool) -> None:
    r = run(tmp_path, cost=cost, acct=cost, conv=1, reservation=15, total=15)
    assert (r["brandEnabled"] is False) is pauses, cost


@pytest.mark.parametrize("acct,pauses", [(440, False), (445.06, False), (445.07, True), (460, True)])
def test_the_seed_stop_is_account_wide_and_counts_the_committed_spend(tmp_path: Path, acct: float, pauses: bool) -> None:
    r = run(tmp_path, cost=10, acct=acct, conv=1)            # 445.07 + 8.93 = 454 = floor(500 / 1.1)
    assert (r["brandEnabled"] is False) is pauses, acct


def test_google_conversions_never_pause_or_keep_the_brand_campaign_running(tmp_path: Path) -> None:
    """The EUR 15 no-qualified-enquiry pause is the engine's (CRM count). Google's conversions are reporting only."""
    assert run(tmp_path, cost=13.5, acct=13.5, conv=0)["brandEnabled"] is True, "no Ads conversion alone does not pause: the CRM decides"
    assert run(tmp_path, cost=13.5, acct=13.5, conv=5)["brandEnabled"] is True
    stop = "brand campaign: EUR 13.50 spent with no qualified enquiry"
    assert run(tmp_path, cost=13.5, acct=13.5, conv=5, brandStop=stop)["brandEnabled"] is False, "spam Ads conversions do not stop the engine's pause"
    r = run(tmp_path, cost=13.5, acct=13.5, conv=0, brandStop=stop)
    assert r["brandEnabled"] is False and any("engine brand stop" in m for m in r["logs"])


def test_a_missing_brand_stop_column_is_unknown_and_pauses_the_brand_campaign(tmp_path: Path) -> None:
    r = run(tmp_path, noBrandCol=True, cost=1, acct=1)
    assert r["brandEnabled"] is False and any("no brand_stop column" in m for m in r["logs"])


def test_twice_the_daily_cap_pauses_it(tmp_path: Path) -> None:
    assert run(tmp_path, day=9.99)["brandEnabled"] is True
    assert run(tmp_path, day=10)["brandEnabled"] is False


def test_a_gbp_account_is_never_compared_with_eur_limits(tmp_path: Path) -> None:
    r = run(tmp_path, currency="GBP", cost=1, acct=1)
    assert r["brandEnabled"] is False and any("not EUR" in m for m in r["logs"])


@pytest.mark.parametrize("bad", ["x", "null", "empty"])
@pytest.mark.parametrize("field", ["cost", "acct", "day"])
def test_a_null_or_empty_figure_is_unreadable_not_zero(tmp_path: Path, field: str, bad: str) -> None:
    r = run(tmp_path, conv=1, **{field: bad})
    assert r["brandEnabled"] is False, (field, bad)


def test_an_unreadable_figure_pauses_it_and_is_reported_as_unknown_spend(tmp_path: Path) -> None:
    r = run(tmp_path, cost="x")
    assert r["brandEnabled"] is False
    brand_row = [x for x in r["perf"] if x[8] == "BRAND"][0]
    assert not isinstance(brand_row[2], (int, float)), "NaN serialises to null: the engine reads a non-number as unknown spend and fails closed"


@pytest.mark.parametrize("heartbeat", ["missing", "stale", "notarmed"])
def test_an_engine_halt_pauses_the_brand_campaign(tmp_path: Path, heartbeat: str) -> None:
    r = run(tmp_path, heartbeat=heartbeat, cost=1, acct=1)
    assert r["brandEnabled"] is False and r["paused"] == ["brand"]
    assert any(m.startswith("HALT: ") for m in r["logs"])


def test_not_armed_halt_names_the_reason(tmp_path: Path) -> None:
    r = run(tmp_path, heartbeat="notarmed")
    assert any("HALT: engine stop: not armed" in m for m in r["logs"])


def test_a_missing_brand_campaign_changes_nothing_and_is_not_an_error(tmp_path: Path) -> None:
    r = run(tmp_path, noCampaign=True)
    assert r["paused"] == [] and any("not found" in m for m in r["logs"])


def test_the_brand_code_has_no_enable_call_and_uses_one_currency() -> None:
    body = SRC[SRC.index("function brandRun("):]
    assert ".enable()" not in body and ".enable(" not in body
    assert "getCurrencyCode()" in body and "BRAND.currency" in body
    assert "_GBP" not in SRC and "gbp" not in body.lower()


def test_the_campaign_is_keyed_on_the_exact_g3_name() -> None:
    assert "name: 'G3 Brand exact'" in SRC and "Envision Brand Exact" not in SRC


@pytest.mark.parametrize("sc", [{"partners": True}, {"partnerNet": True}, {"display": True}, {"search": False}, {"channel": "PERFORMANCE_MAX"}, {"noSettings": True}])
def test_a_campaign_that_is_not_search_only_is_paused_and_reported(tmp_path: Path, sc: dict) -> None:
    r = run(tmp_path, **sc)
    assert r["brandEnabled"] is False and any("not Search-only" in m or "settings could not be read" in m for m in r["logs"]), sc


def test_pp2_two_campaigns_with_the_name_are_BOTH_paused_and_nothing_else_changes(tmp_path: Path) -> None:
    r = run(tmp_path, dupes=True, cost=500, acct=500, conv=0, day=99)   # figures that would otherwise pause it
    assert sorted(r["paused"]) == ["brand", "brand2"] and r["brandEnabled"] is False and r["budget"] is None and r["kwPaused"] == [] and r["adsPaused"] == []
    assert any("HALT brand control, every campaign named" in m and "ids 24601366510, 777" in m for m in r["logs"])
    one = run(tmp_path, dupes=True, dupe2Enabled=False)
    assert one["paused"] == ["brand"], "an already-paused duplicate is left alone"
    solo = run(tmp_path, cost=3, acct=3, reservation=15, total=15)
    assert solo["paused"] == [] and solo["brandEnabled"] is True, "negative control: one campaign runs"
    row = [x for x in r["perf"] if x[8] == "BRAND"][0]
    assert not isinstance(row[2], (int, float)), "ambiguous campaign = unknown spend for the engine"


def test_the_script_ships_the_published_campaign_id(tmp_path: Path) -> None:
    assert "var BRAND = {name: 'G3 Brand exact', id: '24601366510'," in SRC
    ok = run(tmp_path, cost=20, acct=20)                                        # the campaign Google published: runs
    assert ok["brandEnabled"] is True and ok["paused"] == []
    other = run(tmp_path, campaignId=5, cost=500, acct=500, conv=0)             # same name, another id: identity unknown, paused, nothing else touched
    assert other["paused"] == ["brand"] and any("expected 24601366510" in m for m in other["logs"])


def test_the_id_is_asserted_only_when_set(tmp_path: Path) -> None:
    ok = run(tmp_path, brand_id="24601366510", cost=20, acct=20)
    assert ok["brandEnabled"] is True and ok["paused"] == []
    bad = run(tmp_path, brand_id="999", cost=500, acct=500, conv=0)           # PP-2: id and name disagree = ambiguous identity = fail closed (pause the match, change nothing else)
    assert bad["paused"] == ["brand"] and bad["kwPaused"] == [] and any("expected 999" in m for m in bad["logs"])
    unset = run(tmp_path, brand_id="", campaignId=5, cost=20, acct=20)                      # no id configured: any id is fine
    assert unset["brandEnabled"] is True


def test_a_google_search_only_campaign_is_left_running(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20)      # target_google_search on, Search Partners off, Display off
    assert r["brandEnabled"] is True and not any("Search-only" in m for m in r["logs"])


# ---------- R45: the audit of what is actually in the account (brand campaign, G1/G2, assets) ----------
PRICED_RSA = {"id": "priced", "heads": ["Toner Only \u00a39", "b", "c"], "descs": ["d1", "d2"], "paths": ["trade", ""]}
CLEAN_RSA = {"id": "clean", "heads": ["Toner", "b", "c"], "descs": ["Trade supply for UK businesses.", "d2"], "paths": ["trade", ""]}


def asset(link_key, field, **fields):
    node = {"sitelink": "sitelinkAsset", "callout": "calloutAsset", "snippet": "structuredSnippetAsset", "price": "priceAsset", "promo": "promotionAsset"}
    return {link_key: {"resourceName": f"customers/1/{link_key}s/{field}~{len(fields)}", "fieldType": field}, "asset": {node["sitelink" if field == "SITELINK" else "callout" if field == "CALLOUT" else "snippet" if field == "STRUCTURED_SNIPPET" else "price" if field == "PRICE" else "promo"]: fields}}


def test_r45_a_price_bearing_ad_in_any_managed_campaign_including_brand_is_paused_a_clean_one_is_left(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, ads=[PRICED_RSA, CLEAN_RSA])
    assert r["adsPaused"] == ["priced"] and r["brandEnabled"] is True
    assert any("price inventory (R45): ads checked 2" in x and "paused 1" in x for x in r["logs"])


def test_r45_negative_control_with_only_clean_ads_the_audit_pauses_nothing(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, ads=[CLEAN_RSA])
    assert r["adsPaused"] == [] and r["mutations"] == [] and any("paused 0" in x for x in r["logs"])


@pytest.mark.parametrize("level,key,op", [("campaignAssets", "campaignAsset", "campaignAssetOperation"), ("adGroupAssets", "adGroupAsset", "adGroupAssetOperation"),
                                            ("customerAssets", "customerAsset", "customerAssetOperation")])
def test_r45_price_promotion_and_priced_text_assets_are_paused_at_every_level_clean_ones_stay(tmp_path: Path, level: str, key: str, op: str) -> None:
    assets = [asset(key, "PRICE", type="PRODUCT_TIERS"), asset(key, "PROMOTION", promotionTarget="Sale"),
              asset(key, "SITELINK", linkText="Toner from 5 units"), asset(key, "CALLOUT", calloutText="Only \u00a39"),
              asset(key, "STRUCTURED_SNIPPET", header="Types", values=["10% off"]),
              asset(key, "SITELINK", linkText="Contact the trade desk", description1="UK VAT invoice"), asset(key, "CALLOUT", calloutText="UK delivery included")]
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, **{level: assets})
    assert len(r["mutations"]) == 5 and all(list(m)[0] == op and m[op]["update"]["status"] == "PAUSED" and m[op]["updateMask"] == "status" for m in r["mutations"])
    assert any("assets checked 7" in x and "paused 5" in x for x in r["logs"])


def test_r45_if_the_inventory_cannot_be_read_or_a_pause_fails_everything_halts_fail_closed(tmp_path: Path) -> None:
    broken = run(tmp_path, cost=20, acct=20, day=3, conv=1, assetQueryThrows=True)
    assert broken["brandEnabled"] is False and any("processing failed" in x for x in broken["logs"])
    sub = tmp_path / "b"
    sub.mkdir()
    denied = run(sub, cost=20, acct=20, day=3, conv=1, mutateFails=True, campaignAssets=[asset("campaignAsset", "PRICE", type="X")])
    assert denied["brandEnabled"] is False and any("could not pause a price-bearing" in x for x in denied["logs"])


# ---------- R47: forbidden claims everywhere, approved list on the product ads ----------
BRAND_OFFICIAL = {"id": "official", "heads": ["Envision Connect", "Official Site", "Trade Enquiries Welcome"], "descs": ["Ask for a trade quote.", "Business buyers welcome."], "paths": ["trade", ""]}
BRAND_OK = {"id": "brand-ok", "heads": ["Envision Connect", "Trade Enquiries Welcome", "Ask For A Trade Quote"], "descs": ["Ask for a trade quote.", "Business buyers welcome."], "paths": ["trade", ""]}
PRODUCT_OK = {"id": "p-ok", "heads": ["Toner 057H", "Bulk Lots Only, Not Singles", "Live Stock On The Page"],
              "descs": ["Sold in trade lots with a minimum order. Stock, order details and delivery are on the page", "Check out online, or ask our trade desk for one written quote."], "paths": ["trade", ""]}
PRODUCT_OFF_LIST = {**PRODUCT_OK, "id": "p-off", "heads": ["Toner 057H", "Bulk Lots Only, Not Singles", "Fast Friendly Trade Service"]}
PRODUCT_OLD_COPY = {**PRODUCT_OK, "id": "p-old", "heads": ["Toner 057H", "Sign In With Google To Buy", "Live Stock On The Page"]}
PRODUCT_OFF_DESC = {**PRODUCT_OK, "id": "p-desc", "descs": [PRODUCT_OK["descs"][0], "Great stock for every business buyer."]}


def test_r47_a_brand_ad_that_says_official_is_paused_a_clean_brand_ad_is_left(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, ads=[BRAND_OFFICIAL, BRAND_OK])
    assert r["adsPaused"] == ["official"]
    assert any("forbidden claim" in x for x in r["logs"][-1].split(chr(10)))


PRODUCT_NO_LINE2 = {**PRODUCT_OK, "id": "p-no2", "heads": ["Toner 057H", "Live Stock On The Page", "Minimum Order Applies"]}
PRODUCT_UNPINNED = {**PRODUCT_OK, "id": "p-unpinned", "unpinned": True}
PRODUCT_WRONG_PIN = {**PRODUCT_OK, "id": "p-pin", "pins": [None, "HEADLINE_1", None]}
PRODUCT_RIGHT_PIN = {**PRODUCT_OK, "id": "p-pin-ok", "pins": [None, "HEADLINE_2", None]}
PRODUCT_FROM = {**PRODUCT_OK, "id": "p-from", "heads": ["Toner 057H", "Bulk Lots Only, Not Singles", "Available From Our Warehouse"]}


def test_r47_a_product_ad_without_the_fixed_line_2_in_position_2_or_with_from_or_below_wording_is_paused_a_good_one_stays(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, ads=[BRAND_OK], productAds=[PRODUCT_OK, PRODUCT_RIGHT_PIN, PRODUCT_NO_LINE2, PRODUCT_WRONG_PIN, PRODUCT_UNPINNED, PRODUCT_FROM])
    assert sorted(r["adsPaused"]) == ["p-from", "p-no2", "p-pin", "p-unpinned"], r["adsPaused"]


def test_r47_product_ads_off_the_approved_list_are_paused_on_list_ones_stay_and_the_brand_ad_is_not_held_to_the_list(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=3, conv=1, ads=[BRAND_OK], productAds=[PRODUCT_OK, PRODUCT_OFF_LIST, PRODUCT_OLD_COPY, PRODUCT_OFF_DESC])
    assert sorted(r["adsPaused"]) == ["p-desc", "p-off", "p-old"], r["adsPaused"]
    assert any("ads checked 5" in x and "paused 3" in x for x in r["logs"][-1].split(chr(10)))


def test_pp6_the_invariants_pass_by_default_and_each_drift_pauses_the_brand_campaign(tmp_path: Path) -> None:
    ok = run(tmp_path, cost=3, acct=3, reservation=15, total=15)
    assert ok["brandEnabled"] is True and ok["paused"] == [], "negative control: every invariant holds"
    drifts = {"geo": dict(geoType="PRESENCE_OR_INTEREST"), "two locations": dict(locations=["geoTargetConstants/2826", "geoTargetConstants/2840"]),
              "wrong location": dict(locations=["geoTargetConstants/2840"]), "ad group cpc": dict(agBid="200001"), "keyword cpc": dict(kwBid="500000"),
              "wrong url": dict(adUrls=["https://example.com/"]), "wrong suffix": dict(adSuffix="utm_source=x"), "no negative list": dict(noNegList=True),
              "query fails": dict(invariantsThrow=True)}
    for label, sc in drifts.items():
        r = run(tmp_path, cost=3, acct=3, reservation=15, total=15, **sc)
        assert r["brandEnabled"] is False and any("invariant drift" in m for m in r["logs"]), label
    edge = run(tmp_path, cost=3, acct=3, reservation=15, total=15, agBid="200000", kwBid="200000", adSuffix="", campSuffix="?utm_source=google&utm_medium=cpc&utm_campaign=g3-brand-exact")
    assert edge["brandEnabled"] is True, "exactly EUR 0.20 and a campaign-level suffix are accepted"


def test_pp8_each_drift_from_the_approved_campaign_definition_pauses_and_halts(tmp_path: Path) -> None:
    base = dict(cost=3, acct=3, reservation=15, total=15)
    ok = run(tmp_path, **base)
    assert ok["brandEnabled"] is True and ok["paused"] == [], "negative control: the approved definition passes"
    good_h = ["Envision Connect", "Bulk Lots Only, Not Singles", "Minimum Order Applies", "Live Stock On The Page", "IT Hardware & Print Supplies",
              "UK VAT Invoice On Every Order", "Buy Online, No Account Needed", "Ask For One Written Quote"]
    drifts = {
        "maximize clicks": dict(bidding="MAXIMIZE_CLICKS"), "target spend": dict(bidding="TARGET_SPEND"),
        "keyword missing": dict(gaqlKeywords=[["envision connect", "EXACT"], ["envisionconnect", "EXACT"]]),
        "keyword extra": dict(gaqlKeywords=[["envision connect", "EXACT"], ["envisionconnect", "EXACT"], ["envision-connect", "EXACT"], ["envision", "EXACT"]]),
        "keyword phrase match": dict(gaqlKeywords=[["envision connect", "PHRASE"], ["envisionconnect", "EXACT"], ["envision-connect", "EXACT"]]),
        "keyword duplicated": dict(gaqlKeywords=[["envision connect", "EXACT"], ["envision connect", "EXACT"], ["envision-connect", "EXACT"]]),
        "second enabled ad": dict(twoAds=True), "ad is not an RSA": dict(adType="EXPANDED_TEXT_AD"),
        "headline changed": dict(heads=good_h[:4] + ["Official Site"] + good_h[5:]),
        "headline missing": dict(heads=good_h[:-1]), "headline added": dict(heads=good_h + ["Free Delivery"]),
        "old delivery headline": dict(heads=good_h[:4] + ["UK Mainland Delivery Included"] + good_h[5:]),
        "description changed": dict(descs=["Sold in trade lots with a minimum order. Stock, order details and delivery are on the page", "Best prices, free delivery"]),
        "description missing": dict(descs=["Check out online, or ask our trade desk for one written quote."]),
        "line 2 unpinned": dict(pin="UNSPECIFIED"), "line 2 pin UNKNOWN": dict(pin="UNKNOWN"), "line 2 pinned to 1": dict(pin="HEADLINE_1"), "another line pinned": dict(otherPin="HEADLINE_1"), "another line pin UNKNOWN": dict(otherPin="UNKNOWN"),
    }
    for label, sc in drifts.items():
        r = run(tmp_path, **base, **sc)
        assert r["brandEnabled"] is False and any("invariant drift" in m for m in r["logs"]), label


def test_pp6_round2_removed_locations_hierarchy_suffixes_empty_ads_and_assets(tmp_path: Path) -> None:
    base = dict(cost=3, acct=3, reservation=15, total=15)
    assert run(tmp_path, **base, removedLocations=["geoTargetConstants/2840"])["brandEnabled"] is True, "a REMOVED location row must not false-HALT (status filter)"
    ok_ag = run(tmp_path, **base, adSuffix="", agSuffix="utm_source=google&utm_medium=cpc&utm_campaign=g3-brand-exact")
    assert ok_ag["brandEnabled"] is True, "a valid ad-group suffix is an effective suffix"
    for label, sc in {"ad group overrides": dict(agSuffix="utm_source=x"), "keyword overrides": dict(kwSuffix="utm_source=x"), "no effective suffix": dict(adSuffix=""),
                      "no enabled ad": dict(noEnabledAd=True),
                      "auto-created asset": dict(brandAssets=[{"asset": {"source": "AUTOMATICALLY_CREATED"}}]),
                      "asset to another site": dict(brandAssets=[{"asset": {"source": "ADVERTISER", "finalUrls": ["https://other.example/"]}}]),
                      "asset without suffix": dict(brandAssets=[{"asset": {"source": "ADVERTISER", "finalUrls": ["https://envision-connect.com/contact/"]}}])}.items():
        r = run(tmp_path, **base, **sc)
        assert r["brandEnabled"] is False and any("invariant drift" in m for m in r["logs"]), label
    good = run(tmp_path, **base, brandAssets=[{"asset": {"source": "ADVERTISER", "finalUrls": ["https://envision-connect.com/contact/"], "finalUrlSuffix": "utm_source=google&utm_medium=cpc&utm_campaign=g3-brand-exact"}}])
    assert good["brandEnabled"] is True, "negative control: an advertiser asset on our site with the suffix is fine"


def test_the_perf_tab_carries_googles_cost_today_and_an_unreadable_one_is_text(tmp_path: Path) -> None:
    r = run(tmp_path, cost=20, acct=20, day=1.25)
    head_ok = [x for x in r["perf"] if x[8] == "BRAND"][0]
    assert len(head_ok) == 11 and head_ok[10] == 1.25 and r["perf"][0][10] == "cost_today"       # the column the engine's ledger producer reads
    bad = run(tmp_path, cost=20, acct=20, day="")        # a null/empty today figure: unreadable, never zero
    row = [x for x in bad["perf"] if x[8] == "BRAND"][0]
    assert row[10] == "unreadable" and row[6] == "UNKNOWN"


# Live defect 4 Dec 2026 16:05Z: "QueryError.EXPECTED_REFERENCED_FIELD_IN_SELECT_CLAUSE ... 'campaign.name'". Google Ads scripts reject a GAQL query whose WHERE / ORDER BY
# names a field that is not also in SELECT. Every query the real script issues (captured by the harness) is checked here.
def _gaql_missing(q: str) -> list[str]:
    m = re.match(r"\s*SELECT\s+(.*?)\s+FROM\s+\w+(?:\s+WHERE\s+(.*?))?(?:\s+ORDER BY\s+(.*?))?(?:\s+LIMIT\s+\d+)?\s*$", q, re.S | re.I)
    assert m, q
    selected = {f.strip() for f in m.group(1).split(",")}
    where = re.sub(r"'[^']*'", "''", m.group(2) or "")
    used = set(re.findall(r"[a-z_]+(?:\.[a-z_0-9]+)+", where)) | set(re.findall(r"[a-z_]+(?:\.[a-z_0-9]+)+", m.group(3) or ""))
    return sorted(used - selected)


def test_every_gaql_where_field_is_also_selected(tmp_path: Path) -> None:
    r = run(tmp_path)
    queries = r["queries"]
    assert len(queries) >= 12, queries   # budget, settings, geo, bidding, locations, ad groups, keywords, campaign suffix, ads, assets x2, negatives, asset audit x3
    assert any("FROM customer_asset" in q for q in queries) and any("FROM campaign_shared_set" in q for q in queries)
    bad = {q: _gaql_missing(q) for q in queries if _gaql_missing(q)}
    assert not bad, bad


def test_negative_control_the_validator_rejects_the_shipped_defect() -> None:
    old = "SELECT campaign_shared_set.shared_set FROM campaign_shared_set WHERE campaign.name = 'G3 Brand exact' AND campaign.status != 'REMOVED' AND shared_set.type = 'NEGATIVE_KEYWORDS' AND campaign_shared_set.status = 'ENABLED'"
    assert _gaql_missing(old) == ["campaign.name", "campaign.status", "campaign_shared_set.status", "shared_set.type"]
    assert _gaql_missing("SELECT campaign.name, campaign.status FROM campaign WHERE campaign.name = 'x' AND campaign.status != 'REMOVED'") == []

