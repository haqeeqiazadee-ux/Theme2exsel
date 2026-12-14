"""Offline tests for the 48-hour launch copy (no network, no sheets, no store).

python -m pytest -q scripts/t2x_envision/launch48h
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "dynamic"))
sys.path.insert(0, str(HERE))
import ads_engine  # noqa: E402
import hourly_freeze  # noqa: E402
import launch_engine  # noqa: E402

SOURCES = [HERE / "hourly_freeze.py", HERE / "build_editor_from_control.py", HERE / "dynamic" / "ads_engine.py",
           HERE / "dynamic" / "launch_engine.py", HERE / "dynamic" / "google_ads_script.js",
           HERE / "dynamic" / "dyn_config.json", HERE / "freeze.json"]


def test_no_sheet_id_or_fixed_local_path_in_any_source() -> None:
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"['\"]1[A-Za-z0-9_-]{30,}['\"]", text), f"spreadsheet ID literal in {path.name}"
        for bad in ("C:/q/", "C:\\q\\", "E:/t2x-env", "E:\\t2x-env", "C:/Users/PC", "C:\\Users\\PC"):
            assert bad not in text, f"{bad} in {path.name}"


def test_local_config_is_laid_over_the_tracked_rules(monkeypatch: Any, tmp_path: Path) -> None:
    base = json.loads((HERE / "dynamic" / "dyn_config.json").read_text(encoding="utf-8"))
    assert "spreadsheet_id" not in base and "dir" not in base["ad_list"] and "path" not in base["certified"]
    local = tmp_path / "dyn_config.local.json"
    monkeypatch.setattr(ads_engine, "LOCAL_CFG_PATH", local)
    with pytest.raises(SystemExit, match="ad_list.dir missing"):
        ads_engine.load_cfg()
    local.write_text(json.dumps({"spreadsheet_id": "TEST-SHEET", "ad_list": {"dir": str(tmp_path)}}), encoding="utf-8")
    cfg = ads_engine.load_cfg()
    assert cfg["spreadsheet_id"] == "TEST-SHEET"
    assert cfg["ad_list"]["dir"] == str(tmp_path) and cfg["ad_list"]["sheet"] == base["ad_list"]["sheet"], "merged, not replaced"
    assert cfg["segments"] == base["segments"]


def test_a_new_control_sheet_id_is_written_to_the_local_file_only(monkeypatch: Any, tmp_path: Path) -> None:
    local = tmp_path / "dyn_config.local.json"
    local.write_text(json.dumps({"ad_list": {"dir": "x"}}), encoding="utf-8")
    monkeypatch.setattr(ads_engine, "LOCAL_CFG_PATH", local)
    before = (HERE / "dynamic" / "dyn_config.json").read_bytes()
    ads_engine.save_local_cfg({"spreadsheet_id": "NEW-SHEET"})
    assert json.loads(local.read_text(encoding="utf-8")) == {"ad_list": {"dir": "x"}, "spreadsheet_id": "NEW-SHEET"}
    assert (HERE / "dynamic" / "dyn_config.json").read_bytes() == before


def test_scope_files_need_the_tier_folder_and_keep_the_hourly_scope_first(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.delenv("LAUNCH48H_TIER_DIR", raising=False)
    with pytest.raises(SystemExit, match="LAUNCH48H_TIER_DIR"):
        ads_engine.scope_files()
    for name in ("b_scope.json", "a_scope.json", "notes.json"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    monkeypatch.setenv("LAUNCH48H_TIER_DIR", str(tmp_path))
    files = ads_engine.scope_files()
    assert files[0] == ads_engine.HOURLY_SCOPE and [f.name for f in files[1:]] == ["a_scope.json", "b_scope.json"]
    assert ads_engine.HOURLY_SCOPE.is_file(), "the repo's hourly scope beside moq_sync"


def test_certified_ids_fail_closed(tmp_path: Path) -> None:
    path = tmp_path / "certified.json"
    path.write_text(json.dumps({"products": [{"store_id": 5, "certified": True}, {"store_id": 6, "certified": "yes"},
                                             {"store_id": True, "certified": True}, 7, {"store_id": "8", "certified": True}]}),
                    encoding="utf-8")
    assert ads_engine.certified_ids({"certified": {"path": str(path)}}) == {5, 8}
    assert ads_engine.certified_ids({"certified": {}}) == set(), "no path configured -> nothing certified"


def test_freeze_window_holds_outside_the_reprice_hours() -> None:
    cfg = {"start": "2026-11-26T00:00:00+00:00", "end": "2026-11-28T00:00:00+00:00", "reprice_hours_london": [6, 7],
           "store_ids": [11, "12"]}
    assert hourly_freeze.frozen_ids(cfg, datetime(2026, 11, 26, 12, tzinfo=timezone.utc)) == {11, 12}
    assert hourly_freeze.frozen_ids(cfg, datetime(2026, 11, 26, 6, 30, tzinfo=timezone.utc)) == set(), "reprice hour"
    assert hourly_freeze.frozen_ids(cfg, datetime(2026, 11, 28, 1, tzinfo=timezone.utc)) == set(), "after the window"


def test_launcher_needs_its_machine_paths_and_runs_this_checkouts_engine() -> None:
    with pytest.raises(SystemExit, match="LAUNCH48H_PYTHON, LAUNCH48H_PYTHONW"):
        launch_engine.build_cmd({"LAUNCH48H_VIA_UK": "via", "LAUNCH48H_HIDDEN_RUNNER": "hide"})
    env = {"LAUNCH48H_PYTHON": "py", "LAUNCH48H_PYTHONW": "pyw", "LAUNCH48H_HIDDEN_RUNNER": "hide", "LAUNCH48H_VIA_UK": "via"}
    cmd = launch_engine.build_cmd(env)
    assert cmd[0] == "pyw" and cmd[3] == "hide" and cmd[-3:] == ["via", str(HERE / "dynamic" / "ads_engine.py"), "--heartbeat-only"]
    assert launch_engine.build_cmd(env, True)[-1] == "--execute" and "--heartbeat-only" not in launch_engine.build_cmd(env, True)
    assert cmd[cmd.index("--cwd") + 1] == str(HERE.parent)


def test_google_ads_script_refuses_the_placeholder() -> None:
    src = (HERE / "dynamic" / "google_ads_script.js").read_text(encoding="utf-8")
    assert "var SHEET_ID = 'PASTE_CONTROL_SHEET_ID_HERE';" in src
    assert "SHEET_ID.indexOf('PASTE_') === 0" in src.split("function main() {", 1)[1].split("openById", 1)[0]


# ---------- M13b: the Meta feed id is the live Woo SKU verbatim, else the Woo product id (UPI contract section 6) ----------
@pytest.mark.parametrize(("sid", "sku", "want"), [
    (52675, "Archer T3U Plus", "Archer T3U Plus"),   # case kept: the 4 stale Meta ids were case-only
    (52910, "U7-PRO", "U7-PRO"),
    (67224, "", "67224"),
])
def test_item_id_is_live_sku_else_store_id(sid: int, sku: str, want: str) -> None:
    assert ads_engine.item_id(sid, sku) == want
    assert not ads_engine.item_id(sid, sku).startswith("wc-")


def test_meta_row_id_comes_from_the_live_store_read_not_the_scope_sku() -> None:
    d = {"store_id": 52910, "item_id": "U7-PRO", "sku": "U7-PRO", "include": True, "name": "Ubiquiti U7 Pro", "price_ex": 10.0,
         "moq": 2, "order_ex": 20.0, "url": "https://envision-connect.com/p/", "meta": "M3", "stock": 5, "image": "i.jpg",
         "segment": "it"}
    assert ads_engine.meta_row(d)[0] == "U7-PRO"
    assert ads_engine.meta_row(d, "U7-Pro")[0] == "U7-PRO", "a stale scope-file SKU never overrides the live id"


class _Resp:
    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows

    def raise_for_status(self) -> None:
        return None

    def json(self) -> list[dict]:
        return self.rows


class _Woo:
    def __init__(self, rows: list[dict]) -> None:
        self.rows, self.fields = rows, []

    def get(self, _url: str, params: dict, timeout: int) -> _Resp:
        self.fields.append(params["_fields"])
        return _Resp(self.rows)


def test_store_read_to_feeds_for_absent_none_empty_and_real_sku(monkeypatch: Any, tmp_path: Path) -> None:
    """Codex PR604-R1-01: the whole path store_read -> decide -> meta_row/google_row, not item_id alone."""
    rows = [{"id": 1}, {"id": 2, "sku": None}, {"id": 3, "sku": ""}, {"id": 4, "sku": "U7-PRO"}]
    woo = _Woo([r | {"name": "Ubiquiti U7 Pro", "status": "publish", "regular_price": "10", "images": [{"src": "i.jpg"}]}
                for r in rows])
    monkeypatch.setattr(ads_engine.moq_sync, "woo", lambda: (woo, "https://store/api"))
    local = tmp_path / "dyn_config.local.json"
    local.write_text(json.dumps({"ad_list": {"dir": str(tmp_path)}}), encoding="utf-8")
    monkeypatch.setattr(ads_engine, "LOCAL_CFG_PATH", local)
    cfg = ads_engine.load_cfg()
    pages = ads_engine.store_read([1, 2, 3, 4])
    assert "sku" in woo.fields[0].split(",")
    decisions = [ads_engine.decide(i, pages[i], {}, {}, cfg) for i in (1, 2, 3, 4)]
    assert [ads_engine.meta_row(d)[0] for d in decisions] == ["1", "2", "3", "U7-PRO"]
    assert [ads_engine.google_row(d, d["sku"])[0] for d in decisions] == [1, 2, 3, 4], "Google rows stay keyed on store_id"
    raw = ads_engine.decide(9, {"name": "x"}, {}, {}, cfg)   # a page dict without any sku key
    assert (raw["item_id"], raw["sku"]) == ("9", "")
    assert ads_engine.item_id(5, None) == "5"


def test_google_eur_cost_is_compared_with_gbp_margin_only_through_a_dated_rate(monkeypatch: Any, tmp_path: Path) -> None:
    """2 Dec 2026 currency fix: the Ads account bills in EUR, the margin limits are GBP. Never compare the raw numbers."""
    local = tmp_path / "dyn_config.local.json"
    local.write_text(json.dumps({"ad_list": {"dir": str(tmp_path)}}), encoding="utf-8")
    monkeypatch.setattr(ads_engine, "LOCAL_CFG_PATH", local)
    cfg = ads_engine.load_cfg()
    page = {"name": "x", "sku": "S", "url": "u", "image": "i", "price": 10}
    perf = {7: {"clicks": 50, "cost": 20.0, "conversions": 0, "avg_cpc": 0.4}}
    no_rate = ads_engine.decide(7, page, {}, perf, cfg)
    assert any("exchange rate or its date is not set" in r for r in no_rate["reasons"]) and no_rate["include"] is False
    dated = {**cfg, "ten_to_one": {**cfg["ten_to_one"], "gbp_per_eur": 0.85, "gbp_per_eur_date": "2026-12-01"}}
    with_rate = ads_engine.decide(7, page, {}, perf, dated)
    assert not any("exchange rate" in r for r in with_rate["reasons"])
    assert not any("its margin allows" in r for r in with_rate["reasons"]), "no paid bid (lot not eligible): no CPC comparison"
    elig = {**dated, "_paid_eligible": {"7": {"margin_gbp": 140, "lot_total_gbp": 1500, "supplier_stock": 200, "moq": 80}}}
    bid = ads_engine.decide(7, page, {}, perf, elig)
    assert any("EUR 0.40, above the EUR 0.08 its margin allows" in r for r in bid["reasons"]), "R47: both sides of the CPC check are EUR"
    no_cost = ads_engine.decide(7, page, {}, {}, cfg)
    assert not any("exchange rate" in r for r in no_cost["reasons"])          # nothing spent, nothing to convert
