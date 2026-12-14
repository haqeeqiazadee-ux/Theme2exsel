"""Brand / identity cross-checks (2026-11-30): the "Canon CAMBRIONIX ..." page that every older gate check passed."""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
import brand_identity as bi  # noqa: E402
import catrules  # noqa: E402
import page_gate  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "t2x_envision" / "page_gate_79676.json.gz"
TERMS = bi.BrandTerms(["Canon", "Cambrionix", "Seagate", "LaCie", "Dell", "Qlogic", "Wella Professionals", "Eimi", "ASUS",
                       "AMD", "SanDisk", "Nintendo", "Crucial", "Kingston", "BOSS", "Kanebo", "Sensai", "SAS", "Fujifilm",
                       "INSTAX"])
JUNK = "Canon CAMBRIONIX CBRX1098S POWERPAD15S 15 Port UNIV USB Charge & SYNC (5227B004)"


def conflict(title, brand):
    return bi.title_conflict(title, brand, TERMS, catrules.BRAND_ALIASES)


def test_leading_run_names_every_brand_at_the_start():
    assert TERMS.leading(JUNK) == ["Canon", "Cambrionix"]
    assert TERMS.leading("Crucial 32 GB DDR5 for Dell") == ["Crucial"]


def test_another_brand_leading_the_title_conflicts():
    assert conflict(JUNK, "Canon") == ["Cambrionix"]
    assert conflict("Kingston Fury 16GB", "Crucial") == ["Kingston"]


@pytest.mark.parametrize("title,brand", [
    ("Seagate LaCie 8TB d2 Professional (STHA8000800)", "LaCie"),      # parent / sub-brand
    ("DELL HBA QLOGIC 2690 SINGLE PORT 16GB FC", "Dell"),             # OEM naming the component maker
    ("Wella Professionals EIMI Natural Volume Mousse, 300 ml", "Wella Professionals"),
    ("Kanebo Sensai Silky Bronze Cellular Protective Cream", "Kanebo"),
    ("ASUS ROG Strix B850-E Gaming WiFi AMD ATX motherboard", "ASUS"),  # a later brand is never judged
    ("SanDisk 256GB microSDXC for Nintendo Switch", "SanDisk"),
    ("Dell BOSS-S1 M2 controller", "Dell"),                          # ordinary word that is also a brand term
    ("INSTAX mini 12 camera", "Fujifilm"),                           # alias of the product brand
])
def test_related_or_later_brands_do_not_conflict(title, brand):
    assert conflict(title, brand) == []


def test_part_numbers_agree_by_containment_or_title():
    assert bi.part_agrees("3YM62AE#BGX", ["3YM62AE"])
    assert bi.part_agrees("C13T29814012", ["C13T29814012"])
    assert bi.part_agrees("XYZ", ["5227B004"], "Canon 5227B004 CL-541")   # part named in the title
    assert bi.part_agrees("", ["5227B004"])                              # nothing to compare
    assert bi.part_agrees("8714574572574", ["5227B004"])                 # a barcode in the model field is ignored
    assert not bi.part_agrees("242V138", ["5227B004"], "CAMBRIONIX CBRX1098S CL-541 Standard Cartridge")
    # a listing id in the model field is not a model; the part's region suffix is not part of the model (back-test LG)
    assert bi.part_agrees("a7bb9057-1827-4b2b-b647-b99e52b34808", ["34BA75QE-B.AEU"], "LG 34BA75QE-B 34' UltraWide")
    assert bi.part_agrees("34BA75QE-B", ["34BA75QE-B.AEU"])
    assert not bi.part_agrees("USBDUP15", ["MUFMRCA"], "StarTech 1:5 Standalone USB Flash Drive Duplicator")


def test_maker_and_product_brand_are_one_family():
    assert bi.related("AVM", "FRITZ!")
    assert not bi.related("Xerox", "HP") and not bi.related("APC", "Epson")


def test_research_conflict_holds_the_cambrionix_record():
    ident = {"brand": "Canon", "mpns": ["5227B004"], "source": "Icecat"}
    rf = {"brand": "Canon", "model": "242V138", "title": "CAMBRIONIX CBRX1098S POWERPAD15S CL-541 Standard Cartridge"}
    assert "242V138" in bi.research_conflict(rf, ident, TERMS, catrules.BRAND_ALIASES)
    # even with an agreeing model, a title led by another brand is held
    rf_ok_model = dict(rf, model="5227B004")
    assert "Cambrionix" in bi.research_conflict(rf_ok_model, ident, TERMS, catrules.BRAND_ALIASES)
    assert "brand" in bi.research_conflict(dict(rf, brand="Cambrionix"), ident, TERMS, catrules.BRAND_ALIASES)


def test_upi_lossy_brand_keys_still_match():
    # the UPI drops accented letters: L'Oréal -> 'loral'; a source without the accent is the same brand
    ident = {"brand": "loral", "mpns": ["0000030153196"], "source": "UPI"}
    terms = bi.BrandTerms(["L'Oreal Paris", "Garnier"])
    rf = {"brand": "L'Oreal Paris", "model": "", "title": "L'Oreal Paris True Match Foundation"}
    assert bi.research_conflict(rf, ident, terms) is None
    # only for UPI identities, and never for a key of fewer than 4 letters
    assert bi.research_conflict(rf, dict(ident, source="Icecat"), terms) is not None
    assert bi.research_conflict({"brand": "Knect", "model": "", "title": "Knect gel"}, {"brand": "ky", "mpns": [], "source": "UPI"}) is None
    # a barcode stored as a UPI part number is not a part number
    assert bi.part_agrees("RIM123", ["0000030121102"])


def test_research_agreeing_or_unknown_identity_passes():
    ident = {"brand": "Seagate", "mpns": ["STHA8000800"], "source": "UPI"}
    assert bi.research_conflict({"brand": "LaCie", "model": "STHA8000800", "title": "LaCie d2 Professional 8TB"}, ident,
                                TERMS, catrules.BRAND_ALIASES) is None
    assert bi.research_conflict({"brand": "Anything", "model": "X1", "title": "Whatever"}, None, TERMS) is None


def test_icecat_identity_reads_only_hits(tmp_path):
    hit = {"hit": True, "payload": {"data": {"GeneralInfo": {"Brand": "Canon", "BrandPartCode": "5227B004",
                                                                "GTINs": [{"GTIN": "8714574572574"}]}}}}
    (tmp_path / "8714574572574.json").write_text(json.dumps(hit), encoding="utf-8")
    (tmp_path / "0000000000000.json").write_text(json.dumps({"hit": False}), encoding="utf-8")
    assert bi.icecat_identity(tmp_path / "8714574572574.json") == {"brand": "Canon", "mpns": ["5227B004"], "source": "Icecat",
                                                                     "names": [], "gtins": ["8714574572574"]}
    assert bi.icecat_identity(tmp_path / "0000000000000.json") is None
    assert bi.icecat_identity(tmp_path / "missing.json") is None
    ids = page_gate.icecat_identities(tmp_path, ["08714574572574", "", "0000"])
    assert list(ids) == ["8714574572574"]


# ---------- through the gate -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def base() -> dict:
    return json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def checks(bundle: dict) -> tuple[set, set]:
    row = page_gate.judge(bundle)[0]
    return {f["check"] for f in row["fails"]}, {w["check"] for w in row["warns"]}


def test_gate_fails_a_title_led_by_another_brand(base):
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial", "Cambrionix"]
    b["products"][0]["title"] = "Cambrionix Crucial 32 GB DDR5-4800 UDIMM (CT32G48C40U5)"
    fails, _ = checks(b)
    assert "D17" in fails


def test_gate_passes_the_real_title_with_the_brand_list(base):
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial", "Cambrionix", "Dell"]
    fails, warns = checks(b)
    assert "D17" not in fails and "D18" not in fails and "D17" not in warns


def test_gate_without_a_brand_list_only_warns(base):
    fails, warns = checks(base)
    assert "D17" not in fails and "D17" in warns


def test_gate_fails_when_identity_brand_disagrees(base):
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial", "Kingston"]
    b["identity"] = {base["products"][0]["gtin"].lstrip("0"): {"brand": "Kingston", "mpns": [], "source": "Icecat"}}
    fails, _ = checks(b)
    assert "D18" in fails and "D17" not in fails   # D17 judges the title against the page brand (Crucial leads: fine)


def test_gate_identity_agreeing_passes(base):
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial"]
    b["identity"] = {base["products"][0]["gtin"].lstrip("0"): {"brand": "Crucial", "mpns": ["CT32G48C40U5"], "source": "Icecat"}}
    fails, _ = checks(b)
    assert not {"D17", "D18"} & fails


# ---------- Codex r1 ---------------------------------------------------------------------------------------------------

def test_no_blanket_oem_relation():
    assert not bi.related("Dell", "HP") and not bi.related("ASUS", "MSI") and not bi.related("Dell", "Intel")
    assert bi.cobranded("Dell", "QLogic") and not bi.cobranded("Dell", "HP")
    ident = {"brand": "Dell", "mpns": [], "source": "Icecat"}
    assert "brand" in bi.research_conflict({"brand": "Intel", "model": "", "title": "Intel NIC"}, ident)
    assert not bi.brand_agrees("HP", ident)


def test_lossy_match_rebuilds_dropped_accents_only():
    assert bi.lossy_match("loral", "L'Oreal Paris") and bi.lossy_match("loral", "L'Oréal Paris")
    assert not bi.lossy_match("dior", "Director") and not bi.lossy_match("dior", "Diorama Studio")
    assert bi.lossy_match("dior", "Dior Homme")    # the leading whole word is the brand
    assert not bi.lossy_match("ky", "Knect")
    assert bi.brand_agrees("L'Oreal Paris", {"brand": "loral", "source": "UPI"})
    assert not bi.brand_agrees("L'Oreal Paris", {"brand": "loral", "source": "Icecat"})


def test_gate_takes_upi_identity_with_lossy_keys(base):
    g = base["products"][0]["gtin"].lstrip("0")
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial"]
    b["products"][0]["brands"] = ["L'Oreal Paris"]
    b["products"][0]["title"] = "L'Oreal Paris True Match Foundation"
    b["identity"] = {g: {"brand": "loral", "mpns": [], "source": "UPI"}}
    fails, _ = checks(b)
    assert "D18" not in fails
    b["identity"] = {g: {"brand": "kingston", "mpns": [], "source": "UPI"}}
    fails, warns = checks(b)
    assert "D18" not in fails and "D18" in warns   # UPI-only disagreement: listed for review, not failed


def test_icecat_d18_fails_upi_d18_only_warns(base):
    g = base["products"][0]["gtin"].lstrip("0")
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial", "Kingston"]
    b["identity"] = {g: {"brand": "Kingston", "mpns": [], "source": "Icecat"}}
    fails, _ = checks(b)
    assert "D18" in fails
    b["identity"] = {g: {"brand": "Kingston", "mpns": [], "source": "UPI"}}
    fails, warns = checks(b)
    assert "D18" not in fails and "D18" in warns
    assert page_gate.judge(b)[0]["verdict"] == "PASS"


def test_gate_upi_fails_closed(base, tmp_path, monkeypatch, capsys):
    import gate_upi_identity as upi_identity  # noqa: PLC0415

    def boom(gtins, brands_by_gtin=None):
        raise ConnectionError("no database")

    monkeypatch.setattr(upi_identity, "fetch", boom)
    dump = tmp_path / "bundle.json"
    dump.write_text(json.dumps(base), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["page_gate.py", "--from-dump", str(dump), "--upi", "--out", str(tmp_path / "r.json")])
    assert page_gate.main() == 2
    assert '"ERROR"' in capsys.readouterr().out


class _UpiCur:
    """Fake cursor for upi_identity.identities(): answers its five set queries by the SQL they send."""

    RESOLVE = {"30121102": (7, "RESOLVED"), "111": (8, "AMBIGUOUS"), "222": (9, "RESOLVED"), "333": (10, "RESOLVED")}
    MPN = {7: ["rimmellondon-0000030121102", "rimmellondon-rim123"], 9: ["a-1", "b-2"], 10: ["crucial-ct16g"]}
    BRAND = [(7, "rimmellondon"), (10, "micron")]                           # product 7: known brand; 10: aliased to micron
    SCOPED = [(10, "crucial", "micron")]
    GLOBAL = [("boss", "hugoboss")]
    # upi.canonical_brand(brand, product_key) answers (M10c); a pair not listed is the brand key itself, like the database
    CANONICAL = {("Crucial", 10): "micron", ("crucial", 10): "micron", ("Kingston", 10): "kingston",
                 ("Mystery", 7): None}

    def __init__(self):
        self.rows = []
        self.sql = []

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if "upi.canonical_brand(" in sql:
            self.rows = [(b, k, self.CANONICAL.get((b, k), bi.upi_brand_key(b) or None)) for b, k in zip(*params)]
        elif "resolve_product" in sql:
            # the codes arrive as stored (the resolver pads them itself); the fake keys them without leading zeros
            self.rows = [(g, *self.RESOLVE[g.lstrip("0")]) for g in params[0] if g.lstrip("0") in self.RESOLVE]
        elif "v_product_identifier" in sql:
            self.rows = [(k, v) for k in params[0] for v in self.MPN.get(k, [])]
        elif "v_product_brand" in sql:
            self.rows = [r for r in self.BRAND if r[0] in params[0]]
        elif "product_key is not null" in sql:
            self.rows = [r for r in self.SCOPED if r[0] in params[0]]
        else:
            self.rows = list(self.GLOBAL)

    def fetchall(self):
        return self.rows


def test_upi_identities_parse_brand_and_parts():
    import gate_upi_identity as upi_identity  # noqa: PLC0415

    out = upi_identity.identities(_UpiCur(), ["0000030121102", "111", "222", "333", "", "000"])
    assert sorted(out) == ["30121102", "333"]                 # ambiguous and two-brand products give no identity
    assert out["30121102"]["brand"] == "rimmellondon" and out["30121102"]["mpns"] == ["0000030121102", "rim123"]
    assert out["30121102"]["canon"] == {"product": ["rimmellondon"], "product_aliases": {}, "global_aliases": {"boss": "hugoboss"}}
    assert out["333"]["canon"]["product"] == ["micron"] and out["333"]["canon"]["product_aliases"] == {"crucial": "micron"}
    assert upi_identity.identities(_UpiCur(), ["", "000"]) == {}
    cur = _UpiCur()                                           # without brands_by_gtin: no canonical query, no new fields
    assert "canonical" not in upi_identity.identities(cur, ["333"])["333"]
    assert not any("upi.canonical_brand(" in s for s in cur.sql)


# ---------- UPI canonical brand (PR 513 contract: upi.canonical_brand / upi.v_product_brand) ----------------------------

def _canon(product, scoped=None, glob=None, brand="x"):
    return {"brand": brand, "mpns": [], "source": "UPI",
            "canon": {"product": product, "product_aliases": scoped or {}, "global_aliases": glob or {}}}


def test_upi_brand_key_mirrors_the_database():
    assert bi.upi_brand_key("L'Oréal Paris") == "loralparis"                # accented letters dropped, like upi.alnum
    assert bi.upi_brand_key("Hewlett-Packard") == "hp" and bi.upi_brand_key("Western Digital") == "wd"
    assert bi.upi_brand_key("  ") == ""


def test_canonical_alias_makes_a_product_line_agree():
    ident = _canon(["micron"], {"crucial": "micron"}, brand="crucial")
    assert bi.upi_brand_verdict("Crucial", ident) == "agree" and bi.upi_brand_verdict("Micron", ident) == "agree"
    assert bi.upi_brand_verdict("Kingston", ident) == "disagree"
    assert bi.brand_agrees("Crucial", ident) and not bi.brand_agrees("Kingston", ident)
    # a global alias applies when the product has no scoped one
    assert bi.upi_brand_verdict("Boss", _canon(["hugoboss"], glob={"boss": "hugoboss"})) == "agree"


def test_unknown_is_no_evidence_never_a_disagreement():
    unknown_product = _canon([""], brand="salvelox")
    assert bi.upi_brand_verdict("Anything", unknown_product) == "unknown"
    assert bi.brand_agrees("Anything", unknown_product)                       # never a fail or a hold
    scoped_unknown = _canon(["hp"], {"unknown": ""})
    assert bi.upi_brand_verdict("Unknown", scoped_unknown) == "unknown"
    assert bi.upi_brand_verdict("HP", scoped_unknown) == "agree"
    # where a positive match is needed (D17 exception, leading title brands) unknown falls back to the local lists
    assert not bi.brand_agrees("Anything", unknown_product, None, False)
    assert bi.brand_agrees("Salvelox", unknown_product, None, False)


def test_no_upi_brand_row_falls_back_to_local_lists():
    ident = {"brand": "loral", "mpns": [], "source": "UPI"}                  # no canon: v_product_brand has no row
    assert bi.upi_brand_verdict("L'Oreal Paris", ident) is None
    assert bi.brand_agrees("L'Oreal Paris", ident)                            # lossy_match, as before
    assert bi.upi_brand_verdict("Canon", {"brand": "Canon", "source": "Icecat", "canon": {"product": ["x"]}}) is None


def test_upi_disagreement_still_answers_to_the_local_name_rules():
    ident = _canon(["rimmellondon"], brand="rimmellondon")
    assert bi.upi_brand_verdict("Rimmel", ident) == "disagree"               # no alias row for 'rimmel' ...
    assert bi.brand_agrees("Rimmel", ident)                                   # ... but the prefix rule still holds
    assert not bi.brand_agrees("Goldwell", ident)
    src = {"brand": "Rimmel", "title": "Rimmel Super Gel Nail Polish", "model": ""}
    assert bi.research_conflict(src, ident) is None
    assert "disagrees" in bi.research_conflict(dict(src, brand="Goldwell"), ident)


def test_lossy_spelling_of_a_canonical_still_agrees():
    assert bi.upi_brand_verdict("L'Oreal Paris", _canon(["loral"])) == "agree"


def test_gate_d18_unknown_is_a_warning_and_canonical_agreement_passes():
    fixture = json.loads(gzip.decompress(FIXTURE.read_bytes()))
    gtin = fixture["products"][0]["gtin"].lstrip("0")

    def d18(identity):
        b = dict(fixture, brand_terms=["Crucial", "Cambrionix"], identity={gtin: identity})
        r = page_gate.judge(b)[0]
        return [f["check"] for f in r["fails"] if f["check"] == "D18"], [x for x in r["warns"] if "D18" in str(x)]

    fails, warns = d18(_canon([""], brand="unknown"))
    assert not fails and warns
    fails, warns = d18(_canon(["micron"], {"crucial": "micron"}, brand="crucial"))
    assert not fails and not warns


# ---------- D17 product-name exception (controller 2026-11-30, page 126217) --------------------------------------------

LF_TERMS = bi.BrandTerms(["Le Falcone", "Risala", "Vianek", "Anwen", "Canon", "Cambrionix"])


def test_product_name_after_the_identity_brand_passes():
    ident = {"brand": "falcone", "mpns": ["6294019026876"], "source": "UPI"}      # the UPI keys the house without its article
    assert bi.related("Le Falcone", "falcone")
    assert bi.title_conflict("Le Falcone Risala For You Eau de Parfum", "Le Falcone", LF_TERMS, None, ident) == []
    # without an identity the strict rule stands
    assert bi.title_conflict("Le Falcone Risala For You Eau de Parfum", "Le Falcone", LF_TERMS) == ["Risala"]


def test_leading_brand_that_is_not_the_identity_still_fails():
    ident = {"brand": "anwen", "mpns": ["5907222404225"], "source": "UPI"}
    assert bi.title_conflict("Vianek Anwen Szampon do Suchej", "Vianek", LF_TERMS, None, ident) == ["Anwen"]


def test_identity_product_name_must_contain_the_later_brand():
    ident = {"brand": "Canon", "mpns": ["5227B004"], "source": "Icecat", "names": ["CL-541", "Canon CL-541 ink cartridge"]}
    junk = "Canon CAMBRIONIX CBRX1098S POWERPAD15S 15 Port UNIV USB Charge & SYNC (5227B004)"
    assert bi.title_conflict(junk, "Canon", LF_TERMS, None, ident) == ["Cambrionix"]
    named = dict(ident, names=["Canon Cambrionix bundle"])
    assert bi.title_conflict(junk, "Canon", LF_TERMS, None, named) == []


def test_gate_d17_uses_the_identity(base):
    g = base["products"][0]["gtin"].lstrip("0")
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Le Falcone", "Risala"]
    b["products"][0]["brands"] = ["Le Falcone"]
    b["products"][0]["title"] = "Le Falcone Risala For You Eau de Parfum"
    fails, _ = checks(b)
    assert "D17" in fails
    b["identity"] = {g: {"brand": "falcone", "mpns": [], "source": "UPI"}}
    fails, _ = checks(b)
    assert "D17" not in fails and "D18" not in fails


def test_article_stripping_is_exact_only():   # Codex r1
    assert bi.related("Le Falcone", "falcone") and bi.related("Al Haramain", "Haramain")
    assert not bi.related("Le Falcone", "Falcon") and not bi.related("Le Falcone", "Falconer")


def test_later_brand_must_be_a_whole_phrase_of_the_product_name():   # Codex r1
    terms = bi.BrandTerms(["Canon", "Rion"])
    ident = {"brand": "Canon", "mpns": [], "source": "Icecat", "names": ["Canon Clarion cartridge"]}
    assert bi.title_conflict("Canon Rion cartridge", "Canon", terms, None, ident) == ["Rion"]   # 'rion' only inside 'clarion'
    ident2 = dict(ident, names=["Canon Rion cartridge"])
    assert bi.title_conflict("Canon Rion cartridge", "Canon", terms, None, ident2) == []
