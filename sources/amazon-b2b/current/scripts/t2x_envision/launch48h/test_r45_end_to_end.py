"""R45 end to end: the REAL Ads script (node, fakes) with old price-bearing RSAs already sitting in managed groups.

Invariant under test: after ONE normal run no ad that states a price is SERVING (ad ENABLED, not removed, in a group that is ENABLED),
whatever the group's row says (included, excluded, no longer listed) and even when the new static ad cannot be built.
Negative control: a clean ad keeps serving. Mirrors the 110 pre-R45 ads in paused G1 (headline "Prices Shown On Every Page").
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
DYN = HERE / "dynamic"
sys.path.insert(0, str(DYN))
import ad_copy as ac  # noqa: E402
import ads_engine as ae  # noqa: E402
import live_price  # noqa: E402

NODE = shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
SRC = (DYN / "google_ads_script.js").read_text(encoding="utf-8").replace("PASTE_CONTROL_SHEET_ID_HERE", "SHEET")
pytestmark = pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")

HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const sc = JSON.parse(process.argv[3]);
const out = {logs: [], groups: {}};
function it(arr) { let i = 0; return {hasNext: () => i < arr.length, next: () => arr[i++]}; }
function mkAd(a) {
  a.status = a.status || 'ENABLED'; a.removed = false;
  a.obj = {asType: () => ({responsiveSearchAd: () => ({getHeadlines: () => a.heads.map((t, i) => ({text: t, pinning: a.pins ? a.pins[i] : (a.unpinned || t !== 'Bulk Lots Only, Not Singles' ? null : 'HEADLINE_2')})), getDescriptions: () => a.descs.map((t) => ({text: t})),
      getPath1: () => (a.paths || ['trade', ''])[0], getPath2: () => (a.paths || ['trade', ''])[1]})}),
    remove: () => { a.removed = true; }, pause: () => { a.status = 'PAUSED'; }, enable: () => { a.status = 'ENABLED'; }, getType: () => a.type || 'RESPONSIVE_SEARCH_AD'};
  return a;
}
function filt(list, conds) {
  return list.filter((a) => !a.removed && conds.every((c) => c.indexOf('Status = PAUSED') >= 0 ? a.status === 'PAUSED'
    : c.indexOf('Status = ENABLED') >= 0 ? a.status === 'ENABLED' : true));
}
const groups = sc.groups.map((g) => {
  const ads = g.ads.map(mkAd);
  const G = {name: g.name, campaign: g.campaign, status: g.status, ads: ads};
  G.obj = {
    getName: () => G.name, getCampaign: () => ({getName: () => G.campaign}), isEnabled: () => G.status === 'ENABLED', isPaused: () => G.status === 'PAUSED',
    pause: () => { G.status = 'PAUSED'; }, enable: () => { G.status = 'ENABLED'; }, bidding: () => ({setCpc: () => {}}),
    getStatsFor: () => ({getClicks: () => 0, getCost: () => 0, getConversions: () => 0, getAverageCpc: () => 0, getImpressions: () => 0}),
    keywords: () => ({withCondition() { return this; }, get: () => it([])}),
    ads: () => { const c = {conds: [], withCondition(x) { this.conds.push(x); return this; }, get() { return it(filt(ads, this.conds).map((a) => a.obj)); }}; return c; },
    newAd: () => ({responsiveSearchAdBuilder: () => { const nb = {heads: [], descs: []}; const b = new Proxy({}, {get: (t, k) => {
      if (k === 'withHeadlines') return (h) => { nb.heads = h; return b; };
      if (k === 'withDescriptions') return (d) => { nb.descs = d; return b; };
      if (k === 'build') return () => ({isSuccessful: () => { if (sc.buildFails) return false; ads.push(mkAd({id: 'new', heads: nb.heads, descs: nb.descs, paths: ['trade', '']})); return true; }});
      return () => b; }}); return b; }}),
  };
  return G;
});
function managedAds(conds) {
  const all = []; groups.forEach((g) => g.ads.forEach((a) => all.push(a)));
  return filt(all, conds).map((a) => a.obj);
}
const adChain = {conds: [], withCondition(x) { this.conds.push(x); return this; }, get() { return it(managedAds(this.conds)); }};
const nowZ = new Date().toISOString().slice(0, 19) + 'Z';
function sheet(rows, name) { return {getDataRange: () => ({getValues: () => rows}), clearContents: () => {}, getRange: () => ({setValues: () => {}})}; }
const meta = [['updated_utc', 'stop', 'perf_read', 'generation', 'brand_stop'], [nowZ, '', 'ok', 'g1', '']];
const hdr = ['store_id', 'campaign', 'include', 'max_cpc', 'ad_group', 'final_url', 'keywords', 'headlines', 'descriptions', 'reason', 'generation'];
const control = [hdr].concat(sc.rows.map((r) => [r.store_id, r.campaign, r.include, 0.2, r.ad_group, 'https://x/' + r.store_id, '[kw]', r.headlines.join('|'), r.descriptions.join('|'), r.reason || '', 'g1']))
  .concat([['#end', '', '', '', '', '', '', '', '', '', 'g1']]);
const ctx = {
  Logger: {log: (m) => out.logs.push(String(m))}, Utilities: {formatDate: () => '20261202'},
  AdsApp: {
    adGroups: () => ({withCondition: () => ({get: () => it(groups.map((g) => g.obj))})}),
    campaigns: () => ({withCondition: () => ({get: () => it([])})}),
    ads: () => adChain, mutate: () => ({isSuccessful: () => true}), search: () => it([]),
    currentAccount: () => ({getCurrencyCode: () => 'EUR', getStatsFor: () => ({getCost: () => 0})}),
  },
  SpreadsheetApp: {openById: () => ({getSheetByName: (n) => n === 'control_meta' ? sheet(meta, n) : n === 'google_control' ? sheet(control, n) : sheet([['x']], n)})},
  Date: Date,
};
vm.createContext(ctx);
vm.runInContext(src + ' ;main();', ctx);
groups.forEach((g) => { out.groups[g.name] = {status: g.status, ads: g.ads.map((a) => ({id: a.id, status: a.status, removed: a.removed, text: a.heads.concat(a.descs, a.paths || []).join(' | ')}))}; });
console.log(JSON.stringify(out));
"""

OLD_PRICED = {"id": "old", "status": "ENABLED", "heads": ["Toner 057H", "Prices Shown On Every Page", "Trade IT Hardware UK"],
              "descs": ["\u00a3218.51 ex VAT each, minimum 8 units (\u00a31,748.08 order). UK delivery included.", "d2"], "paths": ["trade", ""]}
CLEAN_NOW = {"id": "ok", "status": "ENABLED", "heads": ["Toner 057H", ac.LINE2, "Live Stock On The Page"], "descs": [ae.DESC1_STATIC, ae.DESC_SHARED[0]], "paths": ["trade", ""]}
CAMP = "G1 Trade IT & print"


def row(sid, include, **kw):
    return {"store_id": sid, "campaign": "G1", "include": "TRUE" if include else "FALSE", "ad_group": f"Toner [{sid}]",
            "headlines": ["Toner 057H", ac.LINE2, "Live Stock On The Page"], "descriptions": [ae.DESC1_STATIC] + ae.DESC_SHARED, **kw}


def group(sid, ads, status="PAUSED"):
    return {"name": f"Toner [{sid}]", "campaign": CAMP, "status": status, "ads": ads}


def run(tmp_path: Path, **sc) -> dict:
    (tmp_path / "h.js").write_text(HARNESS, encoding="utf-8")
    (tmp_path / "s.js").write_text(SRC, encoding="utf-8")
    r = subprocess.run([NODE, str(tmp_path / "h.js"), str(tmp_path / "s.js"), json.dumps(sc)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def serving_priced(res: dict) -> list[str]:
    """ads that would serve (ad ENABLED, not removed, group ENABLED) while their text states a price"""
    return [f"{n}/{a['id']}" for n, g in res["groups"].items() if g["status"] == "ENABLED" for a in g["ads"]
            if a["status"] == "ENABLED" and not a["removed"] and live_price.carries_price(a["text"])]


def test_engine_copy_is_price_free_and_fits_google_limits_for_every_group() -> None:
    for h in ae.SHARED_IT + ae.SHARED_BEAUTY:
        assert len(h) <= 30 and not live_price.carries_price(h), h
    for d in [ae.DESC1_STATIC] + ae.DESC_SHARED:
        assert len(d) <= 90 and not live_price.carries_price(d), d
    assert "Prices Shown On Every Page" not in " ".join(ae.SHARED_IT + ae.SHARED_BEAUTY)


def test_included_group_with_an_old_priced_ad_gets_the_static_ad_and_the_priced_one_is_removed_before_it_serves(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("1", [OLD_PRICED])], rows=[row("1", True)])
    g = res["groups"]["Toner [1]"]
    assert g["status"] == "ENABLED"
    old = next(a for a in g["ads"] if a["id"] == "old")
    new = [a for a in g["ads"] if a["id"] == "new"]
    assert old["removed"] is True and len(new) == 1 and not live_price.carries_price(new[0]["text"])
    assert serving_priced(res) == []


def test_excluded_group_with_an_enabled_priced_ad_ends_not_serving(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("2", [OLD_PRICED], "ENABLED")], rows=[row("2", False, reason="R22 brand-only")])
    assert res["groups"]["Toner [2]"]["status"] == "PAUSED" and serving_priced(res) == []
    assert next(a for a in res["groups"]["Toner [2]"]["ads"])["status"] == "PAUSED", "the audit pauses the priced ad itself, not only its group"


def test_unlisted_group_with_a_priced_ad_ends_not_serving(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("3", [OLD_PRICED], "ENABLED")], rows=[])
    assert res["groups"]["Toner [3]"]["status"] == "PAUSED" and serving_priced(res) == []


def test_when_the_static_ad_cannot_be_built_the_group_stays_paused_and_the_priced_ad_is_paused_not_serving(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("4", [OLD_PRICED])], rows=[row("4", True)], buildFails=True)
    g = res["groups"]["Toner [4]"]
    assert g["status"] == "PAUSED" and serving_priced(res) == []
    assert next(a for a in g["ads"] if a["id"] == "old")["removed"] is False, "never remove the old ad before a new one exists"


def test_a_priced_ad_in_a_group_the_engine_wants_enabled_is_not_the_only_thing_checked_group_enabled_inside_a_paused_state(tmp_path: Path) -> None:
    # an ENABLED ad inside a PAUSED group with price text: the group is paused so it is not serving, and (included) it is replaced
    res = run(tmp_path, groups=[group("5", [OLD_PRICED], "PAUSED")], rows=[row("5", True)])
    assert serving_priced(res) == []


def test_negative_control_a_clean_current_ad_keeps_serving_and_nothing_is_built_or_removed(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("6", [CLEAN_NOW])], rows=[row("6", True)])
    g = res["groups"]["Toner [6]"]
    assert g["status"] == "ENABLED" and [a["id"] for a in g["ads"]] == ["ok"] and g["ads"][0]["status"] == "ENABLED" and not g["ads"][0]["removed"]
    assert any("paused 0" in x for x in res["logs"][-1].split("\n"))


def test_a_legacy_non_rsa_ad_in_the_brand_campaign_or_a_product_group_is_paused_fail_closed_a_priced_one_never_serves(tmp_path: Path) -> None:
    eta = {"id": "eta", "type": "EXPANDED_TEXT_AD", "status": "ENABLED", "heads": ["Toner Only £9"], "descs": ["From 5 units"], "paths": ["trade", ""]}
    brand = {"name": "Envision Connect", "campaign": "G3 Brand exact", "status": "ENABLED", "ads": [{**eta, "id": "eta-brand"}]}
    res = run(tmp_path, groups=[brand, group("8", [{**eta, "id": "eta-g1"}], "ENABLED")], rows=[row("8", False, reason="x")])
    assert all(a["status"] == "PAUSED" for g in res["groups"].values() for a in g["ads"])
    assert any("EXPANDED_TEXT_AD text cannot be checked" in x for x in res["logs"][-1].split(chr(10)))


def test_negative_control_the_harness_would_catch_a_serving_priced_ad() -> None:
    fake = {"groups": {"g": {"status": "ENABLED", "ads": [{"id": "x", "status": "ENABLED", "removed": False, "text": "Only \u00a39 each"}]}}}
    assert serving_priced(fake) == ["g/x"]


def test_every_normal_run_logs_the_price_inventory_line(tmp_path: Path) -> None:
    res = run(tmp_path, groups=[group("7", [CLEAN_NOW])], rows=[row("7", True)])
    assert any(x.startswith("price inventory (R45): ads checked") for x in "\n".join(res["logs"]).split("\n"))
