"""B17: the S0 operating stop and the execute gate of the hourly ads engine."""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

DYN = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "launch48h" / "dynamic"
sys.path.insert(0, str(DYN))

import launch_engine  # noqa: E402
import s0_stop  # noqa: E402

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
START = (NOW - timedelta(days=3)).isoformat()


def pilot(**kw):
    return {"cap_eur": 500, "s0_divisor": 1.1, "duration_days": 28, "start_utc": START, "other_committed_eur": 0, **kw}


def test_threshold_is_cap_over_1_1_rounded_down():
    assert s0_stop.s0_check(pilot(), 0, NOW)["threshold_eur"] == 454


def test_no_start_date_means_not_armed_and_never_trips():
    r = s0_stop.s0_check(pilot(start_utc=None), 10000, NOW)
    assert (r["state"], r["tripped"]) == ("not_armed", False)


def test_missing_pilot_block_is_not_armed():
    assert s0_stop.s0_check(None, None, NOW)["state"] == "not_armed"


def test_future_start_is_not_started():
    r = s0_stop.s0_check(pilot(start_utc=(NOW + timedelta(days=1)).isoformat()), 999, NOW)
    assert (r["state"], r["tripped"]) == ("not_started", False)


def test_below_threshold_is_ok():
    r = s0_stop.s0_check(pilot(), 453.99, NOW)
    assert (r["state"], r["tripped"], r["committed_eur"]) == ("ok", False, 453.99)


def test_trips_exactly_at_the_threshold_and_above():
    assert s0_stop.s0_check(pilot(), 454, NOW)["tripped"] is True
    assert s0_stop.s0_check(pilot(), 600, NOW)["state"] == "tripped"


def test_other_committed_cost_counts_towards_the_stop():
    assert s0_stop.s0_check(pilot(other_committed_eur=50), 405, NOW)["tripped"] is True
    assert s0_stop.s0_check(pilot(other_committed_eur=50), 400, NOW)["tripped"] is False


def test_armed_with_unreadable_cost_fails_closed():
    r = s0_stop.s0_check(pilot(), None, NOW)
    assert (r["state"], r["tripped"]) == ("cost_unknown", True)


def test_window_over_trips_even_when_cost_is_low():
    r = s0_stop.s0_check(pilot(start_utc=(NOW - timedelta(days=29)).isoformat()), 5, NOW)
    assert (r["state"], r["tripped"]) == ("ended", True)


def test_window_over_trips_even_when_cost_is_unknown():
    r = s0_stop.s0_check(pilot(start_utc=(NOW - timedelta(days=40)).isoformat()), None, NOW)
    assert (r["state"], r["tripped"]) == ("ended", True)


@pytest.mark.parametrize("bad", [{"start_utc": "not a date"}, {"cap_eur": "abc"}, {"cap_eur": 0}, {"duration_days": -1}])
def test_unreadable_pilot_block_fails_closed(bad):
    r = s0_stop.s0_check(pilot(**bad), 0, NOW)
    assert (r["state"], r["tripped"]) == ("config_error", True)


def test_naive_start_date_is_read_as_utc():
    r = s0_stop.s0_check(pilot(start_utc="2026-12-17T12:00:00"), 10, NOW)
    assert r["state"] == "ok"


def test_apply_s0_forces_every_product_out_when_tripped():
    ds = [{"include": True, "reasons": []}, {"include": False, "reasons": ["x"]}]
    assert s0_stop.apply_s0(ds, {"tripped": True, "state": "tripped"}) == 1
    assert [d["include"] for d in ds] == [False, False]
    assert ds[0]["reasons"] == ["S0 stop: tripped"]


def test_apply_s0_leaves_decisions_alone_when_not_tripped():
    ds = [{"include": True, "reasons": []}]
    assert s0_stop.apply_s0(ds, {"tripped": False, "state": "ok"}) == 0
    assert ds[0]["include"] is True


ENV = {"LAUNCH48H_PYTHON": "py", "LAUNCH48H_PYTHONW": "pyw", "LAUNCH48H_HIDDEN_RUNNER": "run", "LAUNCH48H_VIA_UK": "uk"}


def test_engine_command_is_read_only_without_the_execute_marker():
    assert "--execute" not in launch_engine.build_cmd(ENV, execute=False)


def test_engine_command_executes_only_with_the_marker():
    assert launch_engine.build_cmd(ENV, execute=True)[-1] == "--execute"


def test_marker_file_decides_execute(tmp_path):
    assert launch_engine.execute_enabled(tmp_path) is False
    (tmp_path / "EXECUTE_OK").write_text("", encoding="utf-8")
    assert launch_engine.execute_enabled(tmp_path) is True


def test_a_nan_or_infinite_cost_fails_closed():
    for bad in (float("nan"), float("inf")):
        v = s0_stop.s0_check(pilot(), bad, NOW)
        assert v["state"] == "cost_unknown" and v["tripped"] is True
    assert s0_stop.s0_check(pilot(cap_eur=float("nan")), 10, NOW)["state"] == "config_error"


def _perf_service(rows):
    class _Exec:
        def __init__(self, v): self.v = v
        def execute(self): return {"values": self.v}
    class _Values:
        def get(self, **kw): return _Exec(rows)
    class _Sheets:
        def values(self): return _Values()
    class _Svc:
        def spreadsheets(self): return _Sheets()
    return _Svc()


def test_google_perf_stale_empty_or_malformed_is_not_zero_spend():
    import ads_engine
    head = ["store_id", "clicks", "cost", "conversions", "avg_cpc", "impressions", "status", "updated", "campaign"]
    stamp = NOW.strftime("%Y-%m-%d %H:%M")
    good = [head, ["1", "5", "2.5", "0", "0.5", "50", "ENABLED", stamp, "G1"]]
    perf, problem = ads_engine.read_perf_checked(_perf_service(good), "sid", NOW)
    assert problem is None and perf[1]["cost"] == 2.5
    old = (NOW - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M")
    assert ads_engine.read_perf_checked(_perf_service([head, ["1", "5", "2.5", "0", "0.5", "50", "E", old, "G1"]]), "s", NOW)[1]
    assert ads_engine.read_perf_checked(_perf_service([head]), "s", NOW)[1]
    assert ads_engine.read_perf_checked(_perf_service([head, ["1", "5", "x", "0", "0.5", "50", "E", stamp, "G1"]]), "s", NOW)[1]
    assert ads_engine.read_perf_checked(_perf_service([head, ["1", "5", "2", "0", "0.5", "50", "E", "garbage", "G1"]]), "s", NOW)[1]


def test_s0_is_in_eur_and_has_no_gbp_numbers_left():
    r = s0_stop.s0_check(pilot(other_committed_eur=8.75), 100, NOW)
    assert r["currency"] == "EUR" and (r["cap_eur"], r["threshold_eur"], r["committed_eur"]) == (500.0, 454, 108.75)
    assert not any(k.endswith("_gbp") for k in r) and not hasattr(s0_stop, "DEFAULT_CAP_GBP")
    assert s0_stop.s0_check(pilot(other_committed_eur=8.75), 445.25, NOW)["tripped"] is True      # 445.25 + 8.75 = 454
