"""MOQ feed and the daily cycle: what gets a row, what never does, and that every failure stops the cycle."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision"))


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / "t2x_envision" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


feed = load("moq_feed")
daily = load("moq_daily")
HEAD = ["ID", "Type", "SKU", "GTIN, UPC, EAN, or ISBN", "Name", "Regular price", feed.H_LENGTH, feed.H_WIDTH, feed.H_HEIGHT, feed.H_WEIGHT, "Size Source", "MOQ Status"]
SIZE = {"length": 36.4, "width": 11.2, "height": 9.5, "weight_g": 690.0}


def tab(*rows):
    return [HEAD, *rows]


def product(sku="ABC", price="100", gtin=""):
    return {"id": 7, "sku": sku, "name": "Widget", "regular_price": price, "global_unique_id": gtin}


def test_keepa_millimetres_become_centimetres():
    assert feed.size_from_keepa(364, 112, 95, 690) == SIZE


def test_a_missing_zero_or_implausible_size_is_refused():
    for bad in ((0, 1, 1, 1), (10, 10, 10, 0), (40000, 10, 10, 10), (10, 10, 10, 200000), ("x", 1, 1, 1)):
        try:
            assert feed.size_from_keepa(*bad) is None
        except Exception as exc:  # a non numeric figure must not raise anything but a refusal
            raise AssertionError(bad) from exc


def test_the_uk_size_wins():
    assert feed.best_size([("DE", {"length": 1}), ("UK", {"length": 2})]) == {"length": 2}


def test_the_store_price_goes_in_with_uk_vat():
    assert feed.selling_price_inc_vat(product(price="100")) == "120.00"
    assert feed.selling_price_inc_vat(product(price="")) == ""


def test_a_priced_store_product_with_a_keepa_size_gets_a_row():
    report = feed.plan(tab(), [product()], {"ABC": ["4001"]}, {"4001": SIZE})
    row = report["new_rows"][0]
    assert row["SKU"] == "ABC" and row["Regular price"] == "120.00" and row[feed.H_LENGTH] == 36.4 and row["Size Source"] == feed.SIZE_SOURCE


def test_the_products_own_ean_is_tried_first():
    other = {**SIZE, "length": 1.0}
    assert feed.plan(tab(), [product(gtin="12345678")], {"ABC": ["4001"]}, {"12345678": SIZE, "4001": other})["new_rows"][0][feed.H_LENGTH] == 36.4


def test_no_keepa_size_is_counted_and_never_estimated():
    report = feed.plan(tab(), [product()], {"ABC": ["4001"]}, {})
    assert report["new_rows"] == [] and report["counts"]["no_size"] == 1


def test_an_unpriced_product_gets_no_row():
    report = feed.plan(tab(), [product(price="0")], {"ABC": ["4001"]}, {"4001": SIZE})
    assert report["new_rows"] == [] and report["counts"]["no_price"] == 1


def test_an_existing_row_with_no_size_is_filled_case_insensitively():
    values = tab([1, "simple", "abc", "", "W", "5", "", "", "", "", "", "Needs package size and weight"])
    report = feed.plan(values, [product()], {"ABC": ["4001"]}, {"4001": SIZE})
    assert report["new_rows"] == [] and report["fills"] == [{"row": 2, "sku": "ABC", **SIZE}]


def test_an_existing_size_is_never_overwritten():
    values = tab([1, "simple", "ABC", "", "W", "5", 10, 10, 10, 100, "Icecat", "OK"])
    report = feed.plan(values, [product()], {"ABC": ["4001"]}, {"4001": SIZE})
    assert report["new_rows"] == [] and report["fills"] == []


def test_no_cost_column_is_written():
    source = (ROOT / "scripts" / "t2x_envision" / "moq_feed.py").read_text(encoding="utf-8")
    assert "supplier price" not in source.lower() and "price_gbp" not in source


def test_a_row_waiting_for_its_moq_changes_nothing_in_the_store():
    head = ["SKU", "Minimum Order Quantity", "MOQ Status"]
    report = feed.moq_sync.plan([head, ["ABC", "", ""]], [{"id": 7, "sku": "ABC", "meta_data": [{"key": "ff_moq", "value": "5"}, {"key": "_wcmmq_min_qty", "value": "5"}]}])
    assert report["updates"] == [] and report["counts"]["awaiting_moq"] == 1


class Fake:
    """Scripted steps: name + mode -> (rc, receipt)."""

    def __init__(self, **over):
        self.calls = []
        self.over = over
        self.backups = 0

    def run(self, name, *args):
        self.calls.append((name, *args))
        if name == "moq_feed.py":
            return self.over.get("feed", (0, {"counts": {}}))
        if "--execute" not in args:
            dry = self.over.get("dry", [(0, {"deltas": 50, "plan": "p1"}), (0, {"deltas": 40, "plan": "p2"})])
            count = sum(1 for c in self.calls if c[0] == "moq_sync.py" and "--execute" not in c)
            return dry[min(count, len(dry)) - 1]
        if "--limit" in args:
            return self.over.get("canary", (0, {"written": 10}))
        return self.over.get("full", (0, {"written": 40}))

    def backup(self):
        self.backups += 1
        return self.over.get("stamp", "20261106T010203Z")


def go(fake, execute=True):
    return daily.cycle(execute, fake.run, fake.backup, lambda: "receipt.json")


def test_the_whole_sequence_runs_in_order():
    fake = Fake()
    assert go(fake)["status"] == "ok"
    assert [c[0] for c in fake.calls] == ["moq_feed.py", "moq_sync.py", "moq_sync.py", "moq_sync.py", "moq_sync.py"]
    assert fake.calls[2][1:] == ("--execute", "--limit", "10", "--plan", "p1", "--stamp", "20261106T010203Z")
    assert fake.calls[4][1:] == ("--execute", "--plan", "p2", "--stamp", "20261106T010203Z", "--canary", "receipt.json")


def test_a_dry_cycle_writes_nothing():
    fake = Fake()
    assert go(fake, execute=False)["status"] == "ok"
    assert fake.backups == 0 and all("--execute" not in c for c in fake.calls)


def test_nothing_to_send_takes_no_backup():
    fake = Fake(dry=[(0, {"deltas": 0, "plan": "p"})])
    assert go(fake)["status"] == "ok" and fake.backups == 0


def test_each_failure_stops_the_cycle():
    assert go(Fake(feed=(1, {})))["reason"] == "feed failed"
    assert go(Fake(dry=[(1, {})]))["reason"] == "dry run failed"
    assert go(Fake(stamp=""))["reason"] == "backup failed"
    assert go(Fake(canary=(1, {})))["reason"] == "canary failed"
    assert go(Fake(full=(2, {"refused": ["x"]})))["reason"] == "full write failed"


def test_a_failed_canary_never_reaches_the_full_write():
    fake = Fake(canary=(1, {}))
    go(fake)
    assert not any("--canary" in c for c in fake.calls)


def test_too_many_changes_stop_before_any_write():
    fake = Fake(dry=[(0, {"deltas": daily.MAX_DELTAS + 1, "plan": "p"})])
    result = go(fake)
    assert result["status"] == "stopped" and fake.backups == 0 and not any("--execute" in c for c in fake.calls if c[0] == "moq_sync.py")


def test_a_step_that_times_out_is_a_failed_step_not_a_crash(monkeypatch):
    def slow(command, **kwargs):
        raise daily.subprocess.TimeoutExpired(command, kwargs.get("timeout"))

    monkeypatch.setattr(daily.subprocess, "run", slow)
    code, receipt = daily.run_script("set_prices.py", "check")
    assert code == daily.STEP_TIMEOUT_RC != 0
    assert receipt == {"error": f"set_prices.py timed out after {daily.STEP_TIMEOUT_S} s"}


def test_a_check_that_timed_out_is_resumed_once_from_its_quote_cache_and_a_second_timeout_still_fails():
    answers = iter([(daily.STEP_TIMEOUT_RC, {"error": "timed out"}), (0, {"actions": 0, "none": 5})])
    calls = []

    def run(name, *args):
        calls.append((name, *args))
        return next(answers)

    step = daily.set_prices_followup(True, run, lambda: "s", lambda: True, "")
    assert calls == [("set_prices.py", "check"), ("set_prices.py", "check")] and step["rc"] == 0 and step["resumed_after_timeout"] is True
    twice = iter([(daily.STEP_TIMEOUT_RC, {"error": "timed out"})] * 2)
    calls.clear()
    failed = daily.set_prices_followup(True, lambda name, *a: (calls.append((name, *a)), next(twice))[1], lambda: "s", lambda: True, "")
    assert failed["rc"] == daily.STEP_TIMEOUT_RC and failed["resumed_after_timeout"] is True   # never a pass; no execute after a failed check
    assert calls[:2] == [("set_prices.py", "check")] * 2 and ("set_prices.py", "check", "--execute", "--stamp", "s") not in calls


def test_a_failed_step_receipt_carries_the_exception_class_never_the_message(monkeypatch):
    class Done:
        returncode, stdout = 1, ""
        stderr = "Traceback (most recent call last):\n  File \"x.py\", line 1\npsycopg.OperationalError: connection to postgresql://u:pw@host failed\n"

    monkeypatch.setattr(daily.subprocess, "run", lambda *a, **k: Done())
    code, receipt = daily.run_script("moq_feed.py", "--execute")
    assert code == 1 and receipt == {"error_class": "psycopg.OperationalError"} and "pw" not in str(receipt)
    assert daily.failure_class("plain text, no traceback") == "" and daily.failure_class(None) == ""
