"""Offline regression tests for capped EUR Keepa refresh fairness."""
import json
import os
import sys
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/t2x_envision"))
import set_prices_keepa as sk

NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)

class Client:
    unit = 5

    def __init__(self, directory, fail=None):
        self.directory, self.fail, self.calls = directory, fail, []

    def token_status(self):
        return 1000

    def fetch(self, asin, domain):
        self.calls.append(asin)
        if self.fail == "raise":
            raise RuntimeError("fake")
        if self.fail != "empty":
            save(self.directory, asin, NOW)
        return {"status": "NO_ROW" if self.fail else "OK"}, 5


def save(directory, asin, when):
    path = directory / f"{asin}_3.json"
    path.write_text(json.dumps({"asin": asin}))
    os.utime(path, (when.timestamp(), when.timestamp()))


def run(directory, asins, client, cap=5, now=NOW):
    return sk.attach_amazon_de([{"asin": a} for a in asins], directory,
        refresh=True, client=client, lease=nullcontext, cap=cap, now=lambda: now)


def test_missing_then_oldest_stable_ties(tmp_path):
    save(tmp_path, "newer", NOW - timedelta(days=1))
    save(tmp_path, "old1", NOW - timedelta(days=3))
    save(tmp_path, "old2", NOW - timedelta(days=3))
    client = Client(tmp_path)
    run(tmp_path, ["newer", "old1", "missing1", "old2", "missing2"], client, cap=25)
    assert client.calls == ["missing1", "missing2", "old1", "old2", "newer"]


def test_two_capped_runs_rotate_even_when_saved_records_are_stale_again(tmp_path):
    client = Client(tmp_path)
    run(tmp_path, ["a", "b", "c"], client, cap=10)
    run(tmp_path, ["a", "b", "c"], client, cap=10, now=NOW + timedelta(days=1))
    assert client.calls == ["a", "b", "c", "a"]


@pytest.mark.parametrize("failure", ["raise", "empty"])
def test_failed_missing_fetch_rotates_past_untouched_and_saved(tmp_path, failure):
    save(tmp_path, "saved", NOW - timedelta(days=2))
    client = Client(tmp_path, failure)
    run(tmp_path, ["bad"], client)
    assert client.calls[0] == "bad"
    assert not (tmp_path / "bad_3.json").exists()
    client = Client(tmp_path)
    run(tmp_path, ["bad", "untouched", "saved"], client, now=NOW + timedelta(days=1))
    run(tmp_path, ["bad", "untouched", "saved"], client, now=NOW + timedelta(days=2))
    assert client.calls == ["untouched", "saved"]


def test_default_caps(tmp_path):
    assert sk.attach_amazon_de([], tmp_path, refresh=False)["cap"] == 200.0
    assert sk.DE_TOKEN_CAP == 40.0
    assert sk.attach_amazon_domain([], tmp_path, 4, "amazon_fr", "signals_fr", refresh=False)["cap"] == 40.0


def test_failed_marker_write_still_fetches(tmp_path, monkeypatch):
    original_touch = Path.touch

    def touch(path, *args, **kwargs):
        if path.suffix == ".attempt":
            raise OSError("fake marker failure")
        return original_touch(path, *args, **kwargs)

    monkeypatch.setattr(Path, "touch", touch)
    client = Client(tmp_path)
    receipt = run(tmp_path, ["a"], client)
    assert client.calls == ["a"]
    assert receipt["refreshed"] == 1
    assert receipt["tokens_spent"] == 5
    assert receipt["attempt_write_failures"] == 1


@pytest.mark.parametrize("failure", ["raise", "empty"])
def test_failed_saved_fetch_rotates_behind_older_records(tmp_path, failure):
    save(tmp_path, "bad", NOW - timedelta(days=3))
    save(tmp_path, "older", NOW - timedelta(days=2))
    failed_client = Client(tmp_path, failure)
    run(tmp_path, ["bad"], failed_client)
    assert failed_client.calls == ["bad"]
    client = Client(tmp_path)
    receipt = run(tmp_path, ["bad", "older"], client, now=NOW + timedelta(days=1))
    assert client.calls == ["older"]
    assert receipt["attempt_write_failures"] == 0
