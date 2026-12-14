"""UPI migration step M10c: page-gate brand checks use the UPI's own upi.canonical_brand answers (fake cursors, no DB)."""
from __future__ import annotations

import copy
import gzip
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_identity as bi  # noqa: E402
import page_gate  # noqa: E402
import gate_upi_identity as upi_identity  # noqa: E402
from test_brand_identity import FIXTURE, _UpiCur  # noqa: E402


def _ident(brand="crucial", key=10, canonical=None, self_code="micron", canon=None):
    out = {"brand": brand, "mpns": [], "source": "UPI", "product_key": key,
           "canonical": canonical or {}, "canonical_self": self_code}
    if canon is not None:
        out["canon"] = canon
    return out


# ---------- upi_identity: one set query on the same cursor -----------------------------------------------------------

def test_identities_ask_canonical_brand_for_given_brands_and_own_code():
    cur = _UpiCur()
    out = upi_identity.identities(cur, ["333", "0000030121102", "111"],
                                  {"0333": ["Crucial", "Kingston", "  ", "Crucial"], "30121102": ["Mystery"],
                                   "111": ["Ignored"], "999": ["Nobody"]})
    assert out["333"]["canonical_self"] == "micron"                    # canonical_brand('crucial', 10)
    assert out["333"]["canonical"] == {"Crucial": "micron", "Kingston": "kingston"}   # zeros stripped, blanks skipped
    assert out["30121102"]["canonical"] == {"Mystery": None}           # NULL = unknown or ambiguous
    assert out["30121102"]["canonical_self"] == "rimmellondon"
    assert "111" not in out and "999" not in out                       # no identity: nothing asked for it
    sent = [s for s in cur.sql if "upi.canonical_brand(" in s]
    assert len(sent) == 1 and "unnest" in sent[0]                       # one set query, not one per brand
    assert out["333"]["canon"]["product"] == ["micron"]                # the offline rows are still carried


def test_identities_with_empty_brand_map_still_carry_the_own_canonical():
    out = upi_identity.identities(_UpiCur(), ["333"], {})
    assert out["333"]["canonical"] == {} and out["333"]["canonical_self"] == "micron"


def test_fetch_passes_brands_through_in_one_read_only_transaction(monkeypatch):
    cur = _UpiCur()

    class Conn:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return self

        def rollback(self):
            cur.sql.append("ROLLBACK")

        def execute(self, sql, params=None):
            cur.execute(sql, params)

        def fetchall(self):
            return cur.fetchall()

    monkeypatch.setattr(upi_identity, "_upi_scripts", lambda: None)
    monkeypatch.setitem(sys.modules, "resolve_keepa_identity",
                        types.SimpleNamespace(ENV="M10C_TEST_DSN", _env=lambda: None))
    monkeypatch.setitem(sys.modules, "psycopg", types.SimpleNamespace(connect=lambda dsn, connect_timeout: Conn()))
    monkeypatch.setenv("M10C_TEST_DSN", "unused")
    out = upi_identity.fetch(["333"], {"333": ["Kingston"]})
    assert out["333"]["canonical"] == {"Kingston": "kingston"}
    assert cur.sql[0] == "set transaction read only" and cur.sql[-1] == "ROLLBACK"
    assert not any(s.lstrip().lower().startswith(("insert", "update", "delete")) for s in cur.sql)
    assert "canonical" not in upi_identity.fetch(["333"])["333"]     # today's caller: unchanged


# ---------- brand_identity: the database's answers decide first --------------------------------------------------------

def test_verdict_from_database_answers():
    ident = _ident(canonical={"Micron": "micron", "Kingston": "kingston", "Mystery": None})
    assert bi.upi_brand_verdict("Micron", ident) == "agree"
    assert bi.upi_brand_verdict("Kingston", ident) == "disagree"
    assert bi.upi_brand_verdict("Mystery", ident) == "unknown"           # brand's canonical NULL
    assert bi.upi_brand_verdict("Micron", _ident(canonical={"Micron": "micron"}, self_code=None)) == "unknown"


def test_database_answers_override_the_offline_rebuild():
    canon = {"product": ["micron"], "product_aliases": {"crucial": "micron"}, "global_aliases": {}}
    # offline says agree (scoped alias), the database says otherwise: the database wins
    assert bi.upi_brand_verdict("Crucial", _ident(canon=canon)) == "agree"
    assert bi.upi_brand_verdict("Crucial", _ident(canonical={"Crucial": "crucial"}, canon=canon)) == "disagree"
    # no v_product_brand row offline (verdict None), but the database answers: they decide
    assert bi.upi_brand_verdict("Micron", {"brand": "crucial", "mpns": [], "source": "UPI"}) is None
    assert bi.upi_brand_verdict("Micron", _ident(canonical={"Micron": "micron"})) == "agree"


def test_brand_not_asked_falls_back_to_offline_exactly():
    canon = {"product": ["micron"], "product_aliases": {"crucial": "micron"}, "global_aliases": {"boss": "hugoboss"}}
    with_db = _ident(canonical={"Other": "other"}, canon=canon)
    without = {k: v for k, v in with_db.items() if k not in ("canonical", "canonical_self")}
    for b in ["Crucial", "Micron", "Kingston", "", "Boss", None]:
        assert bi.upi_brand_verdict(b, with_db) == bi.upi_brand_verdict(b, without)
        assert bi.brand_agrees(b or "", with_db) == bi.brand_agrees(b or "", without)


def test_database_answers_apply_to_upi_identities_only():
    icecat = {"brand": "Kingston", "mpns": [], "source": "Icecat", "canonical": {"Crucial": "micron"},
              "canonical_self": "micron"}
    assert bi.upi_brand_verdict("Crucial", icecat) is None


def test_brand_agrees_with_database_answers():
    ident = _ident(brand="rimmellondon", key=7, self_code="rimmellondon",
                   canonical={"Rimmel": "rimmel", "Goldwell": "goldwell", "Mystery": None})
    assert not bi.brand_agrees("Rimmel", ident)           # database 'disagree' is final: no prefix rule overrides it
    assert not bi.brand_agrees("Rimmel", ident, {"rimmel": "rimmellondon"})   # nor a local alias list
    assert not bi.brand_agrees("Goldwell", ident)
    offline = {k: v for k, v in ident.items() if k not in ("canonical", "canonical_self")}
    assert bi.brand_agrees("Rimmel", offline)             # not asked: the offline name rules, as before
    assert bi.brand_agrees("Mystery", ident)              # unknown is no evidence ...
    assert not bi.brand_agrees("Mystery", ident, None, False)    # ... and settles nothing where a match is needed


def test_research_conflict_uses_database_answers():
    ident = _ident(canonical={"Micron": "micron", "Kingston": "kingston"})
    assert bi.research_conflict({"brand": "Micron", "title": "", "model": ""}, ident) is None
    assert "disagrees" in bi.research_conflict({"brand": "Kingston", "title": "", "model": ""}, ident)


# ---------- pick_identity (M10a kept): UPI wins; only the UPI's own answers settle a dispute ---------------------------

def test_upi_canonical_answer_settles_an_icecat_brand_dispute():
    icecat = {"brand": "Micron", "mpns": [], "source": "Icecat", "names": ["CT16G"]}
    bare = {"brand": "crucial", "mpns": [], "source": "UPI", "product_key": 10}
    chosen, fields = bi.pick_identity(bare, icecat)
    assert fields == ["brand"] and chosen is bare                    # no local alias settles it
    with_db = _ident(canonical={"Micron": "micron"})
    chosen, fields = bi.pick_identity(with_db, icecat)
    assert fields == [] and chosen["brand"] == "crucial" and chosen["names"] == ["CT16G"]
    assert chosen["canonical_self"] == "micron"                      # answers stay on the chosen identity


def test_upi_canonical_disagreement_is_still_a_dispute():
    icecat = {"brand": "Kingston", "mpns": [], "source": "Icecat"}
    chosen, fields = bi.pick_identity(_ident(canonical={"Kingston": "kingston"}), icecat)
    assert fields == ["brand"] and chosen["source"] == "UPI"
    unknown = _ident(canonical={"Kingston": None})                   # unknown is no dispute
    assert bi.pick_identity(unknown, icecat)[1] == []
    # a local prefix rule would call 'Crucial Technology' the same brand as 'crucial'; two different canonical codes
    # from the database keep it a dispute
    prefix = {"brand": "Crucial Technology", "mpns": [], "source": "Icecat"}
    assert bi.pick_identity({"brand": "crucial", "mpns": [], "source": "UPI"}, prefix)[1] == []
    assert bi.pick_identity(_ident(canonical={"Crucial Technology": "crucialtechnology"}), prefix)[1] == ["brand"]
    src = {"brand": "Crucial Technology", "title": "", "model": ""}
    assert "disagrees" in bi.research_conflict(src, _ident(canonical={"Crucial Technology": "crucialtechnology"}))


# ---------- through the gate: D18 severity unchanged ------------------------------------------------------------------

@pytest.fixture(scope="module")
def base() -> dict:
    return json.loads(gzip.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def _d18(base, identity):
    g = base["products"][0]["gtin"].lstrip("0")                     # page brand 'Crucial'
    b = copy.deepcopy(base)
    b["brand_terms"] = ["Crucial", "Kingston"]
    b["identity"] = {g: identity}
    row = page_gate.judge(b)[0]
    return ({f["check"] for f in row["fails"]} & {"D18"}, {w["check"] for w in row["warns"]} & {"D18"})


def test_gate_d18_with_database_answers(base):
    assert _d18(base, _ident(brand="kingston", self_code="kingston", canonical={"Crucial": "micron"})) == (set(), {"D18"})
    assert _d18(base, _ident(brand="micron", canonical={"Crucial": "micron"})) == (set(), set())
    assert _d18(base, _ident(brand="micron", canonical={"Crucial": None})) == (set(), {"D18"})   # unknown: WARN
    # the name rules would accept 'Crucial' for 'crucial'; a database disagreement stays a WARN, never a FAIL
    assert _d18(base, _ident(brand="crucial", self_code="crucial", canonical={"Crucial": "micron"})) == (set(), {"D18"})
