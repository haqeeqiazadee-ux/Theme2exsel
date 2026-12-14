"""Identity-stamp match rules 4 and 5 (2026-12-02): one FMS row counts once; a GTIN is accepted only when the master rows
it resolves to agree with the listing on brand or MPN. Fixtures: the real 82843 failure (PNY RAM stamped with a Transcend
card's GTIN), a legitimate brand-alias / accessory case, and a negative control that must NOT conflict. Pure data, no network."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision" / "identity_stamp"))
import match  # noqa: E402

TRANSCEND = "00760557858133"       # the SDC300S card's GTIN (GS1-valid)
RAM = "05012345678900"             # a GS1-valid GTIN used for a clean PNY RAM listing
STARTECH = "04711174724741"


def test_fixtures_are_valid_gtins():
    assert match.idstamp_gtin14(TRANSCEND) == TRANSCEND
    assert match.idstamp_gtin14(RAM) == RAM and match.idstamp_gtin14(STARTECH) == STARTECH


@pytest.mark.parametrize("store_brands,other,expected", [
    (["PNY"], "PNY", True),
    (["StarTech.com"], "StarTech", True),                      # prefix, shorter has 8 chars
    (["Ubiquiti"], "Ubiquiti Networks", True),
    (["HP"], "Hewlett Packard", True),                         # alias table
    (["HP"], "HPE", False),                                    # the short brands never prefix-match
    (["Lenovo"], "Hewlett Packard Enterprise", False),
    (["PNY"], "Transcend", False),
    ([], "Transcend", False),
    (["PNY"], "", False),
])
def test_brand_agreement(store_brands, other, expected):
    assert match.idstamp_brand_agrees(store_brands, other) is expected


def test_master_row_agreement_uses_mpn_or_brand_and_fails_closed():
    row = {"brand": "Transcend", "mpn": "TS1TSDC300S"}
    assert match.idstamp_master_agrees(["PNY"], "MD16GSD54800-BLK", row) == (False, "master row is a different product (brand and mpn both differ)")
    assert match.idstamp_master_agrees([], "TS1-TSDC300S", row) == (True, "mpn")                 # punctuation does not matter
    assert match.idstamp_master_agrees(["Transcend"], "OTHER", row) == (True, "brand")
    # brand words, swapped columns and MPN variants (seen in the FMS master data)
    assert match.idstamp_master_agrees(["Hewlett Packard Enterprise"], "Q", {"brand": "Hewlett Packard Enterprise Company", "mpn": "Z"})[0]
    # a parent clause does not make the brand names agree on its own; with the same MPN the HP family accepts it
    assert not match.idstamp_master_agrees(["Hewlett Packard Enterprise"], "Q", {"brand": "Aruba a Hewlett Packard Enterprise company", "mpn": "Z"})[0]
    assert match.idstamp_master_agrees(["Hewlett Packard Enterprise"], "JL815A#ACC", {"brand": "Aruba a Hewlett Packard Enterprise company", "mpn": "JL815A#ACC"})[0]
    assert match.idstamp_master_agrees(["Seagate"], "ST8000VX010", {"brand": "ST8000VX010", "mpn": "SEAGATE"}) == (True, "swapped columns")
    assert match.idstamp_master_agrees(["Canon"], "3712C009AA", {"brand": "Unknown", "mpn": "3712C009"}) == (True, "mpn variant")
    assert not match.idstamp_master_agrees(["Hewlett Packard"], "Q", {"brand": "Hewlett Packard Enterprise", "mpn": "Z"})[0]
    assert not match.idstamp_master_agrees(["HP"], "Q", {"brand": "Hewlett Packard Enterprise", "mpn": "Z"})[0]
    assert match.idstamp_master_agrees(["Western Digital"], "WDS200T3G0C", {"brand": "SanDisk", "mpn": "WDS200T3G0C-00AZL0"}) == (True, "brand")   # PARENT_BRAND family
    assert match.idstamp_master_agrees(["AOC"], "AOC 25G3ZM/BK", {"brand": "Unknown", "mpn": "25G3ZMBK"})[0]
    assert match.idstamp_master_agrees(["LG"], "32MR50C-B", {"brand": "LG Electronics", "mpn": "32MR50C-B.AEKQ"})[0]
    assert not match.idstamp_master_agrees(["Canon"], "ABC1234", {"brand": "Brother", "mpn": "ABC1234X"})[0]     # 7 chars, brand differs
    assert not match.idstamp_master_agrees(["Canon"], "ABCDEFGHIJKL", {"brand": "Brother", "mpn": "ABCDEFGHIJKL-00X"})[0]  # long MPN never overrides a conflicting brand
    assert not match.idstamp_master_agrees(["Kingston"], "WDS200T3G0C", {"brand": "SanDisk", "mpn": "WDS200T3G0C-00AZL0"})[0]  # only the explicit family pair passes
    assert not match.idstamp_master_agrees(["Canon"], "ABC1234", {"brand": "Brother", "mpn": "ABC1234"})[0]   # equal MPN, conflicting brand
    assert match.idstamp_master_agrees(["Canon"], "ABC1234", {"brand": "Unknown", "mpn": "ABC1234"}) == (True, "mpn")
    assert match.idstamp_master_agrees([], "ABC1234", {"brand": "Brother", "mpn": "ABC1234"}) == (True, "mpn")      # listing has no brand
    # explicit brand families may share one MPN, but never make different MPNs agree
    assert match.idstamp_master_agrees(["HPE"], "JL681A", {"brand": "HP", "mpn": "JL681A"}) == (True, "mpn")
    assert match.idstamp_master_agrees(["Poly"], "77Z30AA", {"brand": "HP Inc.", "mpn": "77Z30AA"}) == (True, "mpn")
    assert match.idstamp_master_agrees(["APC"], "SMT1500I", {"brand": "APC by Schneider Electric", "mpn": "SMT1500I"})[0]
    assert not match.idstamp_master_agrees(["HPE"], "JL681A", {"brand": "HP", "mpn": "Q9999Z"})[0]
    assert not match.idstamp_master_agrees(["Canon"], "JL681A", {"brand": "HP", "mpn": "JL681A"})[0]      # Canon is in no family with HP
    assert not match.idstamp_master_agrees(["Poly"], "ABC1234", {"brand": "Packard Bell", "mpn": "ABC1234"})[0]            # not a family
    assert not match.idstamp_master_agrees(["SanDisk"], "ABC1234", {"brand": "Digital Equipment", "mpn": "ABC1234"})[0]
    assert not match.idstamp_master_agrees(["Enterprise"], "Q", {"brand": "Hewlett Packard Enterprise", "mpn": "Z"})[0]   # words must lead
    assert match.idstamp_master_agrees(["WD"], "ABC1234", {"brand": "WD_BLACK", "mpn": "ABC1234"}) == (True, "mpn")
    assert not match.idstamp_master_agrees(["Hewlett Packard"], "Q", {"brand": "Hewlett Packard Enterprise Company", "mpn": "Z"})[0]
    assert not match.idstamp_master_agrees(["HP Inc."], "Q", {"brand": "Hewlett Packard Enterprise Company", "mpn": "Z"})[0]
    assert not match.idstamp_master_agrees(["Hewlett Packard Enterprise Company"], "Q", {"brand": "HP Inc", "mpn": "Z"})[0]
    assert match.idstamp_master_agrees(["HP Inc."], "Q", {"brand": "Hewlett Packard", "mpn": "Z"})[0]            # same company, alias
    assert not match.idstamp_master_agrees(["HPE"], "AB123", {"brand": "HP", "mpn": "AB123"})[0]       # 5-char code: too short to override a brand
    # negative controls: a different brand with a prefix-like MPN, and a swap whose mpn is not the listing brand, still fail
    assert not match.idstamp_master_agrees(["Canon"], "3712C009AA", {"brand": "Brother", "mpn": "3712C009"})[0]
    assert not match.idstamp_master_agrees(["Seagate"], "ST8000VX010", {"brand": "ST8000VX010", "mpn": "WESTERNDIGITAL"})[0]
    assert not match.idstamp_master_agrees(["Lenovo"], "4X81H95633", {"brand": "Hewlett Packard Enterprise", "mpn": "H01GVE"})[0]
    ok, why = match.idstamp_master_agrees(["PNY"], "X", {"brand": None, "mpn": None})
    assert not ok and "no brand and no mpn" in why


def test_one_fms_row_does_not_count_twice():
    # mpn_brand backed only by FMS daily rows (no CRM/FMS master row holds the GTIN): the second basis is dropped
    assert match.idstamp_independent_basis("fms_match+mpn_brand", RAM, []) == "fms_match"
    assert match.idstamp_independent_basis("fms_match+mpn_brand", RAM, [{"barcode": RAM}]) == "fms_match+mpn_brand"
    assert match.idstamp_independent_basis("store", RAM, []) == "store"
    assert match.idstamp_independent_basis("mpn_brand", RAM, []) == "mpn_brand"


def run(tmp_path, monkeypatch, store, crm, fms_master, fms_daily, fmatch):
    for name, data in (("store.json", store), ("master.json", crm), ("fms_ids.json", {"master": fms_master, "daily": fms_daily})):
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    fm = tmp_path / "fms_matched.json"
    fm.write_text(json.dumps(fmatch), encoding="utf-8")
    monkeypatch.setattr(match, "HERE", tmp_path)
    monkeypatch.setattr(match, "FMS_MATCH", fm)
    match.main()
    return (json.loads((tmp_path / "plan.json").read_text(encoding="utf-8")),
            json.loads((tmp_path / "conflicts.json").read_text(encoding="utf-8")))


def store_row(pid, sku, brand, st="publish"):
    return {"id": pid, "st": st, "t": "t", "sku": sku, "gtin": "", "ff_ean": "", "mid": "", "br": [brand] if brand else []}


def master(mid, brand, mpn, barcode, asin=""):
    return {"id": mid, "brand": brand, "mpn": mpn, "barcode": barcode, "ean": None, "asin": asin, "alt": None}


def test_case_82843_is_a_conflict_not_a_stamp(tmp_path, monkeypatch):
    store = [store_row(82843, "MD16GSD54800-BLK", "PNY")]
    crm = [master("c5c1b775", "Transcend", "TS1TSDC300S", TRANSCEND, "B09XR6SDWK")]
    daily = [{"id": None, "product_id": 170204, "brand": "PNY", "mpn": "MD16GSD54800-BLK", "ean": "760557858133", "asin": None, "alt": None}]
    fmatch = [{"id": 82843, "sku": "MD16GSD54800-BLK", "eans": [TRANSCEND], "asins": [], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, crm, [], daily, fmatch)
    assert plan == []
    assert len(conflicts) == 1 and conflicts[0]["id"] == 82843 and conflicts[0]["gtin14"] == TRANSCEND
    assert "different product" in conflicts[0]["why"] and conflicts[0]["master"][0]["brand"] == "Transcend"
    # the evidence lists every resolved master row with its source and verdict
    assert conflicts[0]["resolved"] == [{"source": "crm", "id": "c5c1b775", "brand": "Transcend", "mpn": "TS1TSDC300S",
                                         "verdict": "disagrees", "reason": "master row is a different product (brand and mpn both differ)"}]


def test_legitimate_brand_alias_listing_is_stamped(tmp_path, monkeypatch):
    # StarTech.com listing; the CRM master row says "StarTech" and holds the same MPN: legitimate, must stamp
    store = [store_row(51409, "ICUSB232V2", "StarTech.com")]
    crm = [master("m1", "StarTech", "ICUSB232V2", STARTECH, "B000000001")]
    fmatch = [{"id": 51409, "sku": "ICUSB232V2", "eans": [STARTECH], "asins": ["B000000001"], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, crm, [], [], fmatch)
    assert conflicts == [] and plan[0]["gtin14"] == STARTECH and plan[0]["crm_master_id"] == "m1"


def test_negative_control_a_gtin_with_no_master_row_is_not_blocked(tmp_path, monkeypatch):
    # nothing to contradict the single FMS row: stamped, basis stays the single source
    store = [store_row(1, "MD16GSD54800-BLK", "PNY")]
    daily = [{"id": None, "product_id": 5, "brand": "PNY", "mpn": "MD16GSD54800-BLK", "ean": RAM, "asin": None, "alt": None}]
    fmatch = [{"id": 1, "sku": "MD16GSD54800-BLK", "eans": [RAM], "asins": [], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, [], [], daily, fmatch)
    assert conflicts == [] and plan[0]["gtin14"] == RAM and plan[0]["basis"] == "fms_match"


def test_two_independent_sources_still_count_as_two(tmp_path, monkeypatch):
    store = [store_row(2, "MD16GSD54800-BLK", "PNY")]
    crm = [master("m2", "PNY", "MD16GSD54800-BLK", RAM)]
    fmatch = [{"id": 2, "sku": "MD16GSD54800-BLK", "eans": [RAM], "asins": [], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, crm, [], [], fmatch)
    assert conflicts == [] and plan[0]["basis"] == "fms_match+mpn_brand"


def test_plan_rows_record_how_strongly_the_master_row_backs_the_listing(tmp_path, monkeypatch):
    store = [store_row(1, "ICUSB232V2", "StarTech.com"), store_row(2, "TP-A-1", "Kingston"), store_row(3, "XXXXXX", "PNY")]
    crm = [master("m1", "StarTech", "ICUSB232V2", STARTECH), master("m2", "Kingston", "KF-OTHER-9", RAM)]
    daily = [{"id": None, "product_id": 9, "brand": "PNY", "mpn": "XXXXXX", "ean": TRANSCEND[1:], "asin": None, "alt": None}]
    fmatch = [{"id": 1, "sku": "ICUSB232V2", "eans": [STARTECH], "asins": [], "fms_products": 1},
              {"id": 2, "sku": "TP-A-1", "eans": [RAM], "asins": [], "fms_products": 1},
              {"id": 3, "sku": "XXXXXX", "eans": [TRANSCEND], "asins": [], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, crm, [], daily, fmatch)
    got = {r["id"]: r["verification"] for r in plan}
    assert got == {1: "mpn", 2: "brand_only", 3: "no_master"} and conflicts == []


def test_the_weakest_master_row_decides_the_verification_and_the_receipt_reconciles(tmp_path, monkeypatch, capsys):
    # two CRM master rows hold the GTIN: one agrees on MPN, one only on brand -> brand_only
    store = [store_row(1, "ICUSB232V2", "StarTech.com")]
    crm = [master("m1", "StarTech", "ICUSB232V2", STARTECH), master("m3", "StarTech", "OTHER-7777", STARTECH)]
    fmatch = [{"id": 1, "sku": "ICUSB232V2", "eans": [STARTECH], "asins": [], "fms_products": 1}]
    plan, conflicts = run(tmp_path, monkeypatch, store, crm, [], [], fmatch)
    assert [r["verification"] for r in plan] == ["brand_only"]
    receipt = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert sum(v for k, v in receipt["master_verification"].items() if k != "no_gtin") + receipt["master_verification"].get("no_gtin", 0) == receipt["stamped"]
