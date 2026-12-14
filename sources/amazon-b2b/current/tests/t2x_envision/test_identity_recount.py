"""Behaviour tests for scripts/t2x_envision/identity_stamp/recount.py: independent reconciliation of the stamp, the
lookup and the _global_unique_id meta (Codex PR 294 R1 findings 4 and 5). Pure functions and a fake SSH client only."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision" / "identity_stamp"))
import recount  # noqa: E402

GOOD = "04711174724741"        # GS1-valid GTIN-14
GOOD13 = "4711174724741"       # the same code as written by WooCommerce (13 digits)
OTHER = "05012345678900"       # another GS1-valid GTIN-14
BAD = "04711174724742"         # wrong check digit


def meta(pid, key, value):
    return {"post_id": str(pid), "meta_key": key, "meta_value": value}


def lookup(pid, value):
    return {"product_id": str(pid), "global_unique_id": value}


def test_fixtures_are_what_they_claim():
    assert recount.idstamp_gtin14(GOOD) == GOOD and recount.idstamp_gtin14(GOOD13) == GOOD
    assert recount.idstamp_gtin14(OTHER) == OTHER and recount.idstamp_gtin14(BAD) is None


def test_clean_product_has_no_problem():
    r = recount.reconcile({1}, [meta(1, "envision_gtin14", GOOD), meta(1, "_global_unique_id", GOOD13)], [lookup(1, GOOD13)])
    assert r["valid_gtin14"] == 1 and r["coverage_pct"] == 100.0
    for k in ("stamp_invalid", "lookup_invalid", "meta_invalid", "stamp_vs_lookup_divergent", "stamp_vs_meta_divergent",
              "lookup_vs_meta_divergent", "stamp_missing", "lookup_missing", "meta_missing"):
        assert r[k] == 0, k


def test_hidden_case_1_meta_diverges_while_lookup_matches():
    # Old code compared only `lookup or unique`: a populated lookup hid the divergent meta.
    r = recount.reconcile({1}, [meta(1, "envision_gtin14", GOOD), meta(1, "_global_unique_id", OTHER)], [lookup(1, GOOD)])
    assert r["stamp_vs_lookup_divergent"] == 0
    assert r["stamp_vs_meta_divergent"] == 1 and r["lookup_vs_meta_divergent"] == 1
    assert r["examples"]["stamp_vs_meta_divergent"] == [1]


def test_hidden_case_2_invalid_comparison_value_is_reported():
    # Old code treated an invalid lookup as "no comparison" and counted nothing.
    r = recount.reconcile({1}, [meta(1, "envision_gtin14", GOOD), meta(1, "_global_unique_id", "abc")], [lookup(1, BAD)])
    assert r["lookup_invalid"] == 1 and r["meta_invalid"] == 1
    assert r["stamp_vs_lookup_divergent"] == 0 and r["valid_gtin14"] == 1


def test_hidden_case_3_missing_and_invalid_stamp_are_reported_separately():
    rows = [meta(2, "envision_gtin14", BAD), meta(3, "envision_gtin14", GOOD13),
            meta(1, "_global_unique_id", OTHER)]
    r = recount.reconcile({1, 2, 3}, rows, [lookup(1, GOOD)])
    assert r["stamp_missing"] == 1 and r["examples"]["stamp_missing"] == [1]
    assert r["stamp_invalid"] == 2   # wrong check digit, and a 13-digit value is not a stamp
    assert r["lookup_vs_meta_divergent"] == 1   # caught although the stamp is missing
    assert r["unstamped_but_other_source_valid"] == 1 and r["stamped"] == 2


def test_duplicates_and_unpublished_ignored():
    rows = [meta(1, "envision_gtin14", GOOD), meta(2, "envision_gtin14", GOOD), meta(9, "envision_gtin14", BAD)]
    r = recount.reconcile({1, 2}, rows, [lookup(9, BAD)])
    assert r["duplicate_gtin14_groups"] == 1 and r["products_in_duplicate_groups"] == 2
    assert r["examples"]["duplicates"] == {GOOD: [1, 2]} and r["stamp_invalid"] == 0 and r["lookup_invalid"] == 0


@pytest.mark.parametrize("raw", ["", "no marker", "@@JSON@@{bad", '@@JSON@@{"meta": []}', '@@JSON@@{"meta": [], "lookup": []}',
                                 '@@JSON@@{"meta": [{"post_id": 1}], "lookup": null}'])
def test_unusable_readback_refused(raw):
    with pytest.raises(recount.RecountError):
        recount.parse_payload(raw)


def test_empty_published_set_refused():
    with pytest.raises(recount.RecountError):
        recount.parse_published("")
    assert recount.parse_published("ID\n11\n22\n") == {11, 22}


class _Chan:
    def __init__(self, status):
        self.status = status

    def recv_exit_status(self):
        return self.status


class _Stream:
    def __init__(self, data, status=0):
        self.data, self.channel = data, _Chan(status)

    def read(self):
        return self.data


class _Sftp:
    def put(self, *_):
        pass

    def close(self):
        pass


class FakeClient:
    """Answers each command by substring; records the commands it ran."""

    def __init__(self, answers):
        self.answers, self.ran = answers, []

    def open_sftp(self):
        return _Sftp()

    def exec_command(self, command, timeout=None):
        self.ran.append(command)
        for needle, (out, err, status) in self.answers.items():
            if needle in command:
                return None, _Stream(out.encode(), status), _Stream(err.encode())
        raise AssertionError(command)


def test_failed_eval_is_not_masked_by_cleanup():
    client = FakeClient({"eval-file": ("", "Error: database", 1), "rm -f": ("", "", 0)})
    with pytest.raises(recount.RecountError, match="exit 1"):
        recount.run_php(client, Path("readback.php"))
    assert any("rm -f" in c for c in client.ran) and not any("; rm" in c for c in client.ran)


def test_failed_cleanup_is_reported():
    client = FakeClient({"eval-file": ('@@JSON@@{"meta":[],"lookup":[]}', "", 0), "rm -f": ("", "denied", 1)})
    with pytest.raises(recount.RecountError):
        recount.run_php(client, Path("readback.php"))


def test_failed_post_list_refused():
    client = FakeClient({"post list": ("11\n22\n", "Error: x", 1)})
    with pytest.raises(recount.RecountError):
        recount.published_ids(client)
