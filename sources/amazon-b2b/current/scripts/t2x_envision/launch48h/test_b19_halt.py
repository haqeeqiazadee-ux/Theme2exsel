"""B19 (Codex P1): the Ads script halts the whole pilot when the engine's control_meta heartbeat is missing, stale or carries a stop,
and when Sheets itself is down; the engine publishes that heartbeat last and only after a clean full publish.

python -m pytest -q scripts/t2x_envision/launch48h/test_b19_halt.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "dynamic"))
sys.path.insert(0, str(HERE))
import ads_engine  # noqa: E402


class _Pub:
    """Sheets stand-in that records every tab write; get() answers the perf read and the tab list."""
    def __init__(self, perf: list) -> None:
        self.perf, self.writes, self.titles = perf, {}, {"google_control", "google_perf"}
        self._last = ""

    def spreadsheets(self):
        return self

    def values(self):
        return self

    def get(self, **kw: Any):
        self._last = kw.get("range", "") or ("titles" if "fields" in kw else "")
        return self

    def clear(self, **kw: Any):
        self._tab = kw["range"]
        return self

    def update(self, **kw: Any):
        self.writes[kw["range"].split("!")[0]] = kw["body"]["values"]
        return self

    def batchUpdate(self, **kw: Any):
        self.titles.add(kw["body"]["requests"][0]["addSheet"]["properties"]["title"])
        return self

    def execute(self, num_retries: int = 0):
        if self._last.startswith("google_perf"):
            return {"values": self.perf}
        if self._last == "titles":
            return {"sheets": [{"properties": {"title": t}} for t in self.titles]}
        return {}



def test_stop_text_names_every_reason_and_is_empty_when_nothing_stops() -> None:
    ok_s0, ok_t2o = {"tripped": False, "state": "ok"}, {"global_halt": [], "halted_accounts": [], "google_account": "google_envision"}
    assert ads_engine.google_stop_text(True, ok_s0, ok_t2o) == ""
    assert "could not be read" in ads_engine.google_stop_text(False, ok_s0, ok_t2o)
    assert "S0 stop (tripped)" in ads_engine.google_stop_text(True, {"tripped": True, "state": "tripped", "committed_eur": 460.0}, ok_t2o)
    for pre in ("not_armed", "not_started", "cost_unknown", "config_error", "ended"):   # Codex B19P-R2-02: not tripped is not the same as a go
        assert f"S0 stop ({pre})" in ads_engine.google_stop_text(True, {"tripped": False, "state": pre}, ok_t2o), pre
    assert "10-to-1 stop" in ads_engine.google_stop_text(True, ok_s0, {**ok_t2o, "global_halt": ["not_armed: no tranche start date"]})
    assert "10-to-1 stop" in ads_engine.google_stop_text(True, ok_s0, {**ok_t2o, "halted_accounts": ["google_envision"]})
    assert ads_engine.google_stop_text(True, ok_s0, {**ok_t2o, "halted_accounts": ["meta_envision"]}) == "", "another account's halt is not Google's"


def test_control_meta_is_written_with_a_utc_stamp_the_stop_text_and_a_generation() -> None:
    svc = _Pub([])
    ads_engine.write_control_meta(svc, "S", "S0 stop", "ok", datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc))
    meta = svc.writes["control_meta"]
    assert meta[0][:5] == ["updated_utc", "stop", "perf_read", "generation", "brand_stop"] and meta[0][5:] == ["brand_total_eur", "ceiling_eur"] and meta[1][:3] == ["2026-12-02T12:00:00Z", "S0 stop", "ok"]
    assert len(meta[1][3]) == 12, "a generation id, so two publishes in one second are still different"
    assert "control_meta" in svc.titles, "the tab is created when it is missing"


TABS4 = [("google_control", [["store_id", "include"], ["7", "TRUE"]]), ("meta_feed", [[2]]), ("chatgpt_pages", [[3]]), ("decisions", [[4]])]


def _spy_writes(monkeypatch: Any, fail_on: str = "", fail_meta_call: int = 0) -> list:
    """Every attempted write is in the returned list; `.effective` holds only the writes that took effect (a raising write changes nothing)."""
    class Calls(list):
        effective: list

    calls = Calls()
    calls.effective = []

    def fake_write(service: Any, sid: str, tab: str, vals: list) -> None:
        calls.append((tab, vals))
        if tab == fail_on:
            raise RuntimeError("boom")
        if tab == "control_meta" and fail_meta_call and sum(1 for c in calls if c[0] == "control_meta") == fail_meta_call:
            raise RuntimeError("meta boom")
        calls.effective.append((tab, vals))

    monkeypatch.setattr(ads_engine, "write_tab", fake_write)
    monkeypatch.setattr(ads_engine, "ensure_tab", lambda *a, **k: None)
    return calls


def test_a_clean_publish_invalidates_first_and_writes_the_real_heartbeat_last(monkeypatch: Any) -> None:
    calls = _spy_writes(monkeypatch)
    written, errors = ads_engine.publish_control(None, "S", TABS4, "", "ok")
    assert [c[0] for c in calls] == ["control_meta", "google_control", "meta_feed", "chatgpt_pages", "decisions", "control_meta"]
    assert calls[0][1][1][1] == ads_engine.PUBLISH_IN_PROGRESS, "the old all-clear is replaced by a stop before any control tab changes"
    assert calls[-1][1][1][1] == "" and calls[-1][1][1][3] == calls[0][1][1][3], "the final heartbeat is clear and shares the publish's generation"
    assert written == ["google_control", "meta_feed", "chatgpt_pages", "decisions", "control_meta"] and errors == []
    ctrl = [c for c in calls if c[0] == "google_control"][0][1]
    assert ctrl[0] == ["store_id", "include", "generation"] and ctrl[1][-1] == calls[-1][1][1][3] == calls[0][1][1][3], "rows carry the publish's generation"
    assert ctrl[-1] == ["#end", "", calls[0][1][1][3]], "a closing row carries it too, so even an empty snapshot is recognisable"


def test_a_failed_second_tab_leaves_the_stop_in_place_and_no_all_clear(monkeypatch: Any) -> None:
    """Codex B19P-01: google_control published, meta_feed failed: the previous fresh heartbeat must NOT stay valid."""
    calls = _spy_writes(monkeypatch, fail_on="meta_feed")
    written, errors = ads_engine.publish_control(None, "S", TABS4, "", "ok")
    assert [c[0] for c in calls] == ["control_meta", "google_control", "meta_feed"], "nothing after the failure, and no final heartbeat"
    assert [c for c in calls.effective if c[0] == "control_meta"][-1][1][1][1] == ads_engine.PUBLISH_IN_PROGRESS
    assert written == ["google_control"] and errors == ["sheet meta_feed: RuntimeError"]


def test_if_the_old_heartbeat_cannot_be_invalidated_nothing_is_published(monkeypatch: Any) -> None:
    calls = _spy_writes(monkeypatch, fail_meta_call=1)
    written, errors = ads_engine.publish_control(None, "S", TABS4, "", "ok")
    assert [c[0] for c in calls] == ["control_meta"] and written == [] and errors == ["sheet control_meta: RuntimeError"]


def test_a_failed_final_heartbeat_keeps_the_stop_text(monkeypatch: Any) -> None:
    calls = _spy_writes(monkeypatch, fail_meta_call=2)
    written, errors = ads_engine.publish_control(None, "S", TABS4, "", "ok")
    assert written == ["google_control", "meta_feed", "chatgpt_pages", "decisions"] and errors == ["sheet control_meta: RuntimeError"]
    assert [c for c in calls.effective if c[0] == "control_meta"][-1][1][1][1] == ads_engine.PUBLISH_IN_PROGRESS, "the stop is what stays"


def test_main_publishes_through_publish_control_before_the_tags() -> None:
    src = (HERE / "dynamic" / "ads_engine.py").read_text(encoding="utf-8")
    body = src[src.index("def main()"):]
    assert body.index("publish_control(") < body.index("sync_tags(decisions")
    assert "write_tab(service, sid" not in body, "main never writes a control tab outside publish_control"


NODE = shutil.which("node") or "C:/Users/PC/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe"


def _js_halt(meta_rows: list | None, now_iso: str = "2026-12-02T12:00:00Z") -> str:
    """Run the Ads script's real engineHalt() against a fake spreadsheet. A cell may be {"date": iso} to model a Sheets Date value."""
    src = (HERE / "dynamic" / "google_ads_script.js").read_text(encoding="utf-8")
    start = src.index("function engineHalt(")
    fn = src[start:src.index("function readControl(")]
    prog = ("var MAX_CONTROL_AGE_H = 3; var MAX_CLOCK_SKEW_MS = 600000; var realNow = Date.now; Date.now = function () { return new Date(" +
            json.dumps(now_iso) + ").getTime(); };\n" + fn +
            "var rows = " + json.dumps(meta_rows) + ";\n"
            "if (rows) rows = rows.map(function (r) { return r.map(function (c) { return (c && typeof c === 'object' && c.date) ? new Date(c.date) : c; }); });\n"
            "var ss = {getSheetByName: function () { return rows === null ? null : {getDataRange: function () { return {getValues: function () { return rows; }}; }}; }};\n"
            "console.log(JSON.stringify(engineHalt(ss)));")
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


H4 = [["updated_utc", "stop", "perf_read", "generation"]]


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_the_ads_script_halts_on_a_missing_stale_future_or_stopped_engine() -> None:
    assert "missing" in _js_halt(None)
    assert "empty" in _js_halt(H4)
    assert "unreadable" in _js_halt(H4 + [["garbage", "", "ok", "g"]])
    assert "stale" in _js_halt(H4 + [["2026-12-02T08:30:00Z", "", "ok", "g"]])
    assert _js_halt(H4 + [["2026-12-02T11:10:00Z", "S0 stop: committed GBP 272.00", "ok", "g"]]).startswith("engine stop")
    assert _js_halt(H4 + [["2026-12-02T11:10:00Z", "publish in progress", "ok", "g"]]).startswith("engine stop")
    assert _js_halt(H4 + [["2026-12-02T11:10:00Z", "", "ok", "g"]]) == "", "a fresh, unstopped engine lets the script run"
    assert _js_halt(H4 + [["2026-12-02T11:10:00Z", "  ", "ok", "g"]]) == ""


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_a_future_dated_heartbeat_is_a_wrong_clock_not_a_live_engine() -> None:
    """Codex B19P-02: 2099 used to pass for 3 hours after that date; a time zone-less stamp was read in the script's own zone."""
    assert "future" in _js_halt(H4 + [["2099-01-01T00:00:00Z", "", "ok", "g"]])
    assert "unreadable" in _js_halt(H4 + [["2099-01-01T00:00:00", "", "ok", "g"]]), "no Z, not the engine's stamp"
    assert "unreadable" in _js_halt(H4 + [["2026-12-02T11:10:00+01:00", "", "ok", "g"]]), "only the engine's own UTC format"
    assert "future" in _js_halt(H4 + [[{"date": "2099-01-01T00:00:00Z"}, "", "ok", "g"]]), "a Sheets Date cell is checked the same way"
    assert _js_halt(H4 + [[{"date": "2026-12-02T11:10:00Z"}, "", "ok", "g"]]) == ""
    assert _js_halt(H4 + [["2026-12-02T12:05:00Z", "", "ok", "g"]]) == "", "a few minutes of clock skew is allowed"
    assert "future" in _js_halt(H4 + [["2026-12-02T12:30:00Z", "", "ok", "g"]]), "30 minutes ahead is not"


def test_the_ads_script_checks_the_heartbeat_before_and_after_it_reads_the_control_rows() -> None:
    src = (HERE / "dynamic" / "google_ads_script.js").read_text(encoding="utf-8")
    main = src[src.index("function main()"):src.index("function engineHalt(")]
    assert main.index("engineBeat(ss)") < main.index("readControl(") < main.rindex("engineBeat(ss)") < main.index("rows.forEach(") < main.index("buildAdGroup(")
    assert "after.key !== before.key" in main, "a republish between the two reads halts"
    assert "return;" in main[main.index("if (halt) { haltAll("):main.index("rows.forEach(")], "a halt returns before any include=TRUE row is acted on"
    assert ".enable()" not in main[main.index("engineBeat(ss)"):main.index("rows.forEach(")], "a halt never enables anything"


JS_HARNESS = r"""
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const mode = process.argv[3];
const written = {};
const paused = [];
const enables = [];   // every enable attempt, including ones a try/catch swallows
function mkGroup(name, camp, cost, enabled) {
  const g = {enabled: enabled};
  g.enable = () => { enables.push(name); throw new Error('enable called on a halt path'); };
  g.getName = () => name; g.getCampaign = () => ({getName: () => camp}); g.isEnabled = () => g.enabled;
  g.pause = () => { if (((mode === 'pause_throws' || mode === 'emptyctl') && name === 'A [7]') || (mode === 'normalthrow' && name === 'A2 [7]')) throw new Error('pause failed'); g.enabled = false; paused.push(name); };
  g.getStatsFor = () => ({getClicks: () => 10, getCost: () => cost, getConversions: () => 0, getAverageCpc: () => 1, getImpressions: () => 100});
  return g;
}
const groups = [mkGroup('A [7]', 'G1 Trade IT & print', 150, true), mkGroup('A2 [7]', 'G1 Trade IT & print', 130, true), mkGroup('B [8]', 'G2 Wholesale beauty & fragrance', 5, true)];
const camps = {'G1 Trade IT & print': {enabled: true}, 'G2 Wholesale beauty & fragrance': {enabled: true}};
function it(arr) { let i = 0; return {hasNext: () => i < arr.length, next: () => arr[i++]}; }
function sheet(rows) { return {getDataRange: () => ({getValues: () => rows}), clearContents: () => {}, getRange: (r, c, n, m) => ({setValues: (v) => { written.perf = v; }})}; }
const ctx = {
  Logger: {log: () => {}}, Utilities: {formatDate: () => '20261202'},
  AdsApp: {adGroups: () => ({withCondition: () => ({get: () => it(groups)})}),
           campaigns: () => ({withCondition: (c) => { const n = c.match(/'(.*)'/)[1]; return {get: () => it(!camps[n] ? [] : [{isEnabled: () => camps[n].enabled, enable: () => { enables.push('CAMPAIGN ' + n); throw new Error('campaign enable called'); }, pause: () => { camps[n].enabled = false; paused.push('CAMPAIGN ' + n); }}])}; }})},
  SpreadsheetApp: {openById: () => {
    if (mode === 'sheets_down' || mode === 'pause_throws') throw new Error('Service unavailable');
    const nowZ = new Date().toISOString().slice(0, 19) + 'Z';
    const H = ['updated_utc', 'stop', 'perf_read', 'generation'];
    const meta = mode === 'stale' ? [H, ['2026-12-02T05:00:00Z', '', 'ok', 'g1']]
               : mode === 'future' ? [H, ['2099-01-01T00:00:00Z', '', 'ok', 'g1']]
               : ['wronggen', 'notrailer', 'emptyctl', 'wrongtrailer', 'normalthrow'].includes(mode) ? [H, [nowZ, '', 'ok', 'g1']] : null;   // clear, fresh, stable heartbeat
    let metaReads = 0;   // 'republish': the engine publishes a new generation between the script's two heartbeat reads
    const republishMeta = {getDataRange: () => ({getValues: () => [H, [nowZ, '', 'ok', ++metaReads === 1 ? 'g1' : 'g2']]})};
    const ctlHeader = ['store_id', 'campaign', 'include', 'max_cpc', 'ad_group', 'final_url', 'keywords', 'headlines', 'descriptions', 'reason', 'generation'];
    const rowG = mode === 'wronggen' ? 'g9' : 'g1';
    const productRow = ['7', 'G1', 'TRUE', 0.5, 'A [7]', 'https://x/', 'k', 'h', 'd', 'r', rowG];
    const control = mode === 'emptyctl' ? [ctlHeader]
                  : mode === 'normalthrow' ? [ctlHeader, ['#end', '', '', '', '', '', '', '', '', '', 'g1']]   // complete, matching, no product 7   // another publisher cleared the tab and has not refilled it
                  : mode === 'notrailer' ? [ctlHeader, productRow]
                  : [ctlHeader, productRow, ['#end', '', '', '', '', '', '', '', '', '', mode === 'wrongtrailer' ? 'g9' : 'g1']];
    return {getSheetByName: (n) => n === 'control_meta' ? (mode === 'republish' ? republishMeta : (meta ? sheet(meta) : null))
                          : (n === 'google_control' ? sheet(control) : sheet([['store_id']]))};
  }},
  Date: Date,
};
vm.createContext(ctx);
vm.runInContext(src + ' ;main();', ctx);
console.log(JSON.stringify({enables: enables, paused: paused, perf: written.perf || null, groups: groups.map(g => g.enabled), camps: Object.values(camps).map(c => c.enabled)}));
"""


def _run_ads_script(mode: str, tmp_path: Path) -> dict:
    """Runs the real script against fakes. Every halt scenario must leave `enables` empty (Codex B19P-R5-01)."""
    h = tmp_path / "harness.js"
    h.write_text(JS_HARNESS, encoding="utf-8")
    js = (HERE / "dynamic" / "google_ads_script.js").read_text(encoding="utf-8").replace("PASTE_CONTROL_SHEET_ID_HERE", "SHEET")
    s = tmp_path / "script.js"
    s.write_text(js, encoding="utf-8")
    out = subprocess.run([NODE, str(h), str(s), mode], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    res = json.loads(out.stdout)
    assert res["enables"] == [], "a halt path must never try to enable anything"
    return res


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_a_sheets_failure_pauses_every_group_and_campaign_instead_of_aborting(tmp_path: Path) -> None:
    r = _run_ads_script("sheets_down", tmp_path)
    assert r["groups"] == [False, False, False] and r["camps"] == [False, False], "B19-R2-01: nothing keeps running when Sheets is down"
    assert r["perf"] is None, "no spreadsheet, nothing written, and no exception"


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_the_halt_path_keeps_duplicate_group_spend_in_the_perf_tab(tmp_path: Path) -> None:
    r = _run_ads_script("stale", tmp_path)
    assert r["groups"] == [False, False, False] and r["camps"] == [False, False]
    rows = r["perf"][1:]
    seven = [x for x in rows if str(x[0]) == "7"]
    assert len(seven) == 2 and sum(x[2] for x in seven) == 280, "B19-R2-02: 150 + 130 reported, not 150"


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_one_failing_pause_never_skips_the_others(tmp_path: Path) -> None:
    """Codex B19P-03: mutant check for pauseOne's own try/catch. enable() throws if called, so this also proves a halt never enables."""
    r = _run_ads_script("pause_throws", tmp_path)
    assert r["groups"] == [True, False, False], "A [7] could not be paused; the duplicate and the other group still were"
    assert r["camps"] == [False, False] and "A2 [7]" in r["paused"] and "B [8]" in r["paused"]


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_a_future_dated_heartbeat_pauses_everything_in_the_real_script(tmp_path: Path) -> None:
    r = _run_ads_script("future", tmp_path)
    assert r["groups"] == [False, False, False] and r["camps"] == [False, False]


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_a_publish_between_the_two_heartbeat_reads_pauses_everything(tmp_path: Path) -> None:
    """The control rows were read while the engine was publishing: the heartbeat's generation changed, so nothing is acted on."""
    r = _run_ads_script("republish", tmp_path)
    assert r["groups"] == [False, False, False] and r["camps"] == [False, False], "no row from a half-published generation is used"


def test_two_overlapping_publishers_never_certify_each_others_rows(monkeypatch: Any) -> None:
    """Codex B19P-R2-01: A writes google_control; B invalidates, replaces google_control, fails meta_feed; A finishes and writes a clear heartbeat."""
    store: dict = {}
    st = {"injected": False, "fail": False}

    def fake_write(service: Any, sid: str, tab: str, vals: list) -> None:
        if tab == "meta_feed" and not st["injected"]:
            st["injected"], st["fail"] = True, True
            ads_engine.publish_control(None, "S", [("google_control", [["store_id", "include"], ["B", "FALSE"]]), ("meta_feed", [[2]])], "S0 stop", "ok")
            st["fail"] = False
        if tab == "meta_feed" and st["fail"]:
            raise RuntimeError("B failed")
        store[tab] = vals

    monkeypatch.setattr(ads_engine, "write_tab", fake_write)
    monkeypatch.setattr(ads_engine, "ensure_tab", lambda *a, **k: None)
    written, errors = ads_engine.publish_control(None, "S", TABS4, "", "ok")
    assert errors == [] and store["control_meta"][1][1] == "", "A finished and wrote its clear heartbeat"
    assert store["google_control"][1][0] == "B" and store["google_control"][1][-1] != store["control_meta"][1][3],         "the rows left on the sheet are B's, stamped with B's generation, which is not the heartbeat's: a reader must reject them"


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_rows_from_another_publish_are_never_acted_on_even_with_a_clear_heartbeat(tmp_path: Path) -> None:
    r = _run_ads_script("wronggen", tmp_path)
    assert r["groups"] == [False, False, False] and r["camps"] == [False, False]


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
@pytest.mark.parametrize("mode", ["notrailer", "wrongtrailer", "emptyctl"])
def test_an_incomplete_or_foreign_control_snapshot_halts_even_with_a_clear_heartbeat(mode: str, tmp_path: Path) -> None:
    """Codex B19P-R3-01: no '#end' closing row (or one from another publish, or an emptied tab) is never a go, and one failing pause
    (emptyctl makes A [7].pause throw) does not stop the rest being paused."""
    r = _run_ads_script(mode, tmp_path)
    if mode == "emptyctl":
        assert r["groups"] == [True, False, False] and r["camps"] == [False, False]
    else:
        assert r["groups"] == [False, False, False] and r["camps"] == [False, False]


@pytest.mark.skipif(not Path(NODE).exists() and not shutil.which("node"), reason="node not available")
def test_a_failure_on_the_normal_path_pauses_everything_it_can_instead_of_aborting(tmp_path: Path) -> None:
    """Codex B19P-R4-01: fresh, matching, complete control rows, but pausing the duplicate A2 [7] throws on the normal path."""
    r = _run_ads_script("normalthrow", tmp_path)
    assert r["groups"] == [False, True, False], "A2 [7] could not be paused; everything else was"
    assert r["camps"] == [False, False] and r["perf"] is not None, "the campaigns are paused and the spend is still reported"


# ---- 2 Dec 2026: an unarmed engine still publishes a halting heartbeat that says why ----
_UNARMED_T2O = {"armed": False, "seed_total_eur": 500.0, "ceiling_eur": 75.0, "reservations": {"own_name": 15.0, "returning": 15.0, "shopping": 36.07},
                "daily_cap_eur": 5.0, "entity_pause_eur": 15.0, "committed_pre_seed_eur": 8.75, "seed_left_eur": 491.25,
                "global_halt": ["not_armed: no start date"]}


def test_unarmed_stop_text_names_not_armed_with_the_eur_limits_and_the_committed_spend() -> None:
    text = ads_engine.google_stop_text(True, {"state": "not_armed", "committed_eur": None}, _UNARMED_T2O)
    assert text.startswith("not armed") and "ceiling" in text and "daily cap 5.0" in text and "billed before the pilot EUR 8.75" in text
    assert "None" not in text and "10-to-1 stop: not_armed" not in text


def test_an_armed_clean_engine_has_no_stop_text() -> None:
    assert ads_engine.google_stop_text(True, {"state": "ok"}, {"armed": True, "global_halt": [], "halted_accounts": []}) == ""


def test_heartbeat_only_writes_just_control_meta_and_never_a_go() -> None:
    pub = _Pub([])
    written, errors = ads_engine.publish_heartbeat_only(pub, "sid", True, {"state": "not_armed"}, _UNARMED_T2O)
    assert written == ["control_meta"] and errors == [] and list(pub.writes) == ["control_meta"]
    assert pub.writes["control_meta"][1][1].startswith("not armed") and pub.writes["control_meta"][1][3] == "heartbeat-only"
    clean = _Pub([])
    written, errors = ads_engine.publish_heartbeat_only(clean, "sid", True, {"state": "ok"}, {"armed": True, "global_halt": [], "halted_accounts": []})
    assert written == [] and clean.writes == {} and errors and "refused" in errors[0], "a heartbeat-only run can never publish a clear heartbeat"


def test_an_s0_trip_reports_the_s0_committed_total_not_just_the_pre_seed_spend() -> None:
    t2o = {"armed": True, "committed_pre_seed_eur": 8.75, "global_halt": [], "halted_accounts": []}
    assert "committed EUR 110.0" in ads_engine.google_stop_text(True, {"state": "tripped", "committed_eur": 110.0}, t2o)
