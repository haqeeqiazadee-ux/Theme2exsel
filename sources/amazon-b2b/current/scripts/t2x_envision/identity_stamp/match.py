"""Resolve one identity per envision-connect.com product: GTIN-14, CRM master id, FMS master id, ASIN.

GTIN-14 is the join key (see memory gtin14-is-the-identity-key). Only GS1-valid GTIN-8/12/13/14 values count.
GTIN precedence:
  1. the product's own _global_unique_id / ff_ean (exactly one valid value);
  2. else this product's own brand-checked 2026-11-10 FMS match, when it names exactly one GTIN;
  3. else every source (FMS match + mpn/brand rows) must agree on exactly one GTIN.
Anything else is a conflict and the product is not stamped.
Two more rules (2026-12-02, listing 82843: a PNY RAM module was stamped with a Transcend memory card's GTIN because one
bad FMS row, brand PNY + mpn of the RAM but the card's EAN, was read as two agreeing sources):
  4. evidence from ONE FMS product row counts once, however many bases it feeds: ``fms_match`` and ``mpn_brand`` rows that
     come from the FMS daily products are the same row, so ``mpn_brand`` only counts as a second basis when a CRM or FMS
     master row supports the GTIN (idstamp_independent_basis);
  5. the chosen GTIN is accepted only when every master row it resolves to (CRM master by barcode, FMS master by barcode)
     agrees with the listing on brand OR on MPN (idstamp_master_agrees, normalisation below). A master row that disagrees,
     or that carries neither a brand nor an MPN to compare, is a CONFLICT and the product is not stamped.
  Normalisation: ``alnum`` = lower-case letters and digits only. MPN agrees when alnum(master mpn) == alnum(listing sku)
  and the master brand does not conflict (a known master brand that disagrees with a known listing brand vetoes an equal MPN).
  Brand agrees when the canonical brand (alnum, BRAND_ALIAS applied) of the master row equals one of the listing's
  canonical brands, or one is a prefix of the other and the shorter has >= 6 characters ("startech" / "startechcom",
  "ubiquiti" / "ubiquitinetworks"), or every word of one brand (stop words such as "company", "inc", "ltd" removed) is a
  word of the other ("Aruba a Hewlett Packard Enterprise company" ~ "Hewlett Packard Enterprise"); "hp" never matches "hpe".
  Two more agreements, both seen in the FMS master data: SWAPPED COLUMNS (master brand == listing sku and master mpn
  agrees with the listing brand: ``brand="ST8000VX010", mpn="SEAGATE"``) and an MPN VARIANT (one alnum MPN is a prefix of the
  other (also after dropping the listing brand from the front of the sku), the shorter has >= 6 characters and the master brand
  is absent/"unknown" or agrees: ``3712C009`` ~ ``3712C009AA``. A conflicting brand is never overridden by a long MPN;
  the only cross-brand pairs are the explicit PARENT_BRAND entry (``sandisk`` is a Western Digital brand) and, for an equal or
  variant MPN only, the explicit BRAND_FAMILIES (HP/HPE/Poly/HyperX, WD/SanDisk, Seagate/LaCie, ASUS/ASUSTeK, AVM/FRITZ!,
  Intel/MiTAC, APC/Schneider, Cisco, Contour): a family never makes two different MPNs agree.
Master ids come from the GTIN (barcode lookup); a lookup that finds several rows gives no id. Only when there is no
GTIN at all may a unique mpn/brand row with no barcode supply an id. The ASIN is taken only from rows verified to
describe the chosen identity (the resolved master rows, and the historical FMS match only when it names exactly the
chosen GTIN), and every ASIN source must agree.
Writes plan.json and conflicts.json to $IDSTAMP_DIR; prints one receipt line.
"""
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(os.environ.get("IDSTAMP_DIR", "C:/q/icqa/identity_stamp_20261112"))  # data stays out of the repo
FMS_MATCH = Path("C:/q/icqa/fms_sync/fms_matched.json")
ASIN_RE = re.compile(r"^[A-Z0-9]{10}$")
BRAND_ALIAS = {
    "hewlettpackard": "hp", "hpinc": "hp", "hewlettpackardinc": "hp",
    "hewlettpackardenterprise": "hpe", "hpenterprise": "hpe",
    "advancedmicrodevices": "amd", "westerndigital": "wd", "lenovogroup": "lenovo",
    "samsungelectronics": "samsung", "logitechinternational": "logitech",
}


def idstamp_gtin14(token):
    """A complete token -> GTIN-14 if it is a GS1-valid GTIN-8/12/13/14, else None."""
    d = re.sub(r"[\s-]", "", str(token or ""))
    if not d.isdigit() or len(d) not in (8, 12, 13, 14) or not d.strip("0"):
        return None
    g = d.zfill(14)
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(g[:13]))
    return g if (10 - total % 10) % 10 == int(g[13]) else None


def gtins(value):
    """Split on list separators only (, ; |); spaces inside one barcode stay part of it."""
    return {g for g in (idstamp_gtin14(x) for x in re.split(r"[,;|]+", str(value or ""))) if g}


def alnum(v):
    return re.sub(r"[^a-z0-9]", "", str(v or "").lower())


def idstamp_canon_brand(v):
    a = alnum(v)
    return BRAND_ALIAS.get(a, a)


def idstamp_brand_ok(store_brands, other):
    o = idstamp_canon_brand(other)
    return bool(o) and any(o == idstamp_canon_brand(b) for b in store_brands)


def one(values):
    """(value, n_distinct): the single value, or None with the count so callers can tell absent from ambiguous."""
    vals = {v for v in values if v}
    return (next(iter(vals)) if len(vals) == 1 else None), len(vals)


def index(rows, idkey):
    by_bar, by_mpn = defaultdict(set), defaultdict(list)
    for r in rows:
        for g in gtins(r.get("barcode")) | gtins(r.get("ean")) | {g for a in (r.get("alt") or []) for g in gtins(a)}:
            by_bar[g].add(r[idkey])
        k = alnum(r.get("mpn"))
        if len(k) >= 4:
            by_mpn[k].append(r)
    return by_bar, by_mpn


def idstamp_row_gtins(r):
    return gtins(r.get("barcode")) | gtins(r.get("ean")) | {g for a in (r.get("alt") or []) for g in gtins(a)}


BRAND_PREFIX_MIN = 6
FAMILY_MPN_MIN = 6     # an equal MPN overrides a brand difference inside a family only from this length (short codes collide)
PARENT_BRAND = {"sandisk": "wd"}      # explicit corporate-family pairs only (canonical brand -> canonical parent)
#: Brand families that may share ONE exact MPN (used only to stop a conflicting-brand veto on an equal / variant MPN; a family
#: never makes two different MPNs agree). A brand belongs to a family when its FIRST word is one of the family's keys
#: ("WD_BLACK" -> wd, "Western Digital" -> western, "HP Inc. Warranty" -> hp; "Packard Bell" and "Digital Equipment" belong to
#: none). Seen in the 12 Nov data: HP / HPE / Poly (Plantronics) / HyperX / Aruba, WD / SanDisk, Seagate / LaCie, ASUS /
#: ASUSTeK, AVM / FRITZ!, Intel / MiTAC, APC / Schneider, Cisco, Contour.
BRAND_FAMILIES = [
    {"hp", "hpe", "hewlett", "poly", "plantronics", "plt", "hyperx", "aruba"},
    {"wd", "western", "sandisk"},
    {"seagate", "lacie"},
    {"asus", "asustek"},
    {"avm", "fritz"},
    {"intel", "mitac"},
    {"apc", "schneider"},
    {"cisco"},
    {"contour"},
]


_CORPORATE_WORDS = {"company", "inc", "ltd", "limited", "gmbh", "the", "a", "an", "of", "and", "group", "corp", "co", "llc",
                    "technology", "technologies", "international", "electronics"}


def _clean_canon(value):
    """Canonical brand after dropping corporate-suffix words, then the alias table (so "Hewlett Packard Enterprise Company" -> hpe)."""
    words = [w for w in re.split(r"[^a-z0-9]+", str(value or "").lower()) if w and w not in _CORPORATE_WORDS]
    a = "".join(words)
    return BRAND_ALIAS.get(a, a)


def _different_aliased_companies(a, b):
    ca, cb = _clean_canon(a), _clean_canon(b)
    targets = set(BRAND_ALIAS.values())
    return ca in targets and cb in targets and ca != cb


def idstamp_brand_agrees(store_brands, other):
    """Master-row brand vs the listing's brands: canonical equality (after PARENT_BRAND), or a prefix of >= BRAND_PREFIX_MIN."""
    o = _clean_canon(other)
    o = PARENT_BRAND.get(o, o)
    if not o:
        return False
    for b in store_brands:
        if _different_aliased_companies(other, b):
            continue                      # HP vs HPE, whatever corporate suffix either carries
        c = _clean_canon(b)
        c = PARENT_BRAND.get(c, c)
        if not c:
            continue
        if o == c:
            return True
        short, long_ = sorted((o, c), key=len)
        if len(short) >= BRAND_PREFIX_MIN and long_.startswith(short):
            return True
    return False


BRAND_STOP_WORDS = _CORPORATE_WORDS
MPN_VARIANT_MIN = 6            # shorter MPN of a variant pair; brand must then be absent/unknown/agreeing


def _brand_word_list(value):
    return [w for w in re.split(r"[^a-z0-9]+", str(value or "").lower()) if w and w not in BRAND_STOP_WORDS]


def _brand_words(value):
    return set(_brand_word_list(value))


_ALIAS_TARGETS = set(BRAND_ALIAS.values())


def _words_agree(a, b):
    """Every word of the shorter brand is a word of the longer one, unless the two canonical brands are different aliased
    companies (hp vs hpe: "Hewlett Packard" must never match "Hewlett Packard Enterprise")."""
    if _different_aliased_companies(a, b):
        return False
    wa, wb = _brand_words(a), _brand_words(b)
    if not wa or not wb:
        return False
    if wa == wb:
        return True
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    # the brand NAME leads: "Enterprise" never matches "Hewlett Packard Enterprise"; "APC" matches "APC by Schneider Electric"
    return short <= long_ and _brand_word_list(a)[0] == _brand_word_list(b)[0]


def _brand_family_related(store_brands, brand):
    """Both brands lead with a word of the same BRAND_FAMILIES entry."""
    lead = lambda v: (_brand_word_list(v) or [""])[0]  # noqa: E731
    first = lead(brand)
    return any(first in fam and any(lead(b) in fam for b in store_brands) for fam in BRAND_FAMILIES)


def idstamp_master_agrees(store_brands, sku, row):
    """(agrees, reason) for one master row the GTIN resolved to. Fails closed when nothing can be compared."""
    mpn, brand = alnum(row.get("mpn")), row.get("brand")
    sku_n = alnum(sku)
    known_brand = bool(brand) and alnum(brand) not in ("", "unknown")
    listing_brands = [b for b in store_brands if idstamp_canon_brand(b)]
    if mpn and mpn == sku_n:
        # the same MPN under a different, known brand is a different product (generic codes repeat across makers)
        if not (known_brand and listing_brands and not idstamp_brand_agrees(store_brands, brand)
                and not any(_words_agree(brand, b) for b in store_brands)
                and not (len(mpn) >= FAMILY_MPN_MIN and _brand_family_related(store_brands, brand))):
            return True, "mpn"
    if brand and idstamp_brand_agrees(store_brands, brand):
        return True, "brand"
    if brand and any(_words_agree(brand, b) for b in store_brands):
        return True, "brand words"
    if brand and alnum(brand) == sku_n and row.get("mpn") and idstamp_brand_agrees(store_brands, row.get("mpn")):
        return True, "swapped columns"
    sku_forms = {sku_n}
    for b in store_brands:                                   # "AOC 25G3ZM/BK": the listing sku may lead with its brand
        cb = alnum(b)
        if cb and sku_n.startswith(cb) and len(sku_n) > len(cb):
            sku_forms.add(sku_n[len(cb):])
    for form in sku_forms:
        if mpn and form and min(len(mpn), len(form)) >= MPN_VARIANT_MIN and (mpn.startswith(form) or form.startswith(mpn)):
            if (not brand or alnum(brand) in ("", "unknown") or idstamp_brand_agrees(store_brands, brand)
                    or _brand_family_related(store_brands, brand)):
                return True, "mpn variant"
    if not mpn and not brand:
        return False, "master row has no brand and no mpn to compare"
    return False, "master row is a different product (brand and mpn both differ)"


def idstamp_independent_basis(how, g, master_rows):
    """One FMS daily row feeds both ``fms_match`` and ``mpn_brand``: keep ``+mpn_brand`` only when a master row backs g."""
    if how and "+mpn_brand" in how and not any(g in idstamp_row_gtins(r) for r in master_rows):
        return how.replace("+mpn_brand", "")
    return how


def idstamp_pick_gtin(own, fm_, mb_):
    if len(own) == 1:
        return next(iter(own)), "store", None
    if len(own) > 1:
        return None, None, "store carries two GTINs"
    if len(fm_) == 1:
        g = next(iter(fm_))
        return g, "fms_match" + ("+mpn_brand" if g in mb_ else ""), None
    allc = fm_ | mb_
    if len(allc) > 1:
        return None, None, "evidence disagrees"
    if len(allc) == 1:
        g = next(iter(allc))
        return g, "+".join(k for k, s in (("fms_match", fm_), ("mpn_brand", mb_)) if g in s), None
    return None, "", None


def idstamp_master_id(g, by_bar, mpn_rows):
    """Id for GTIN g. Ambiguous barcode -> None. No GTIN -> unique barcode-less mpn/brand row only."""
    if g:
        mid, n = one(by_bar.get(g, set()))
        return mid if n == 1 else None
    mid, n = one(r["_id"] for r in mpn_rows if not idstamp_row_gtins(r))
    return mid if n == 1 else None


def main():
    store = json.loads((HERE / "store.json").read_text(encoding="utf-8"))
    crm = json.loads((HERE / "master.json").read_text(encoding="utf-8"))
    fms = json.loads((HERE / "fms_ids.json").read_text(encoding="utf-8"))
    fmatch = {p["id"]: p for p in json.loads(FMS_MATCH.read_text(encoding="utf-8"))}
    for r in crm:
        r["_id"] = r["id"]
    for r in fms["master"]:
        r["_id"] = r["id"]
    crm_bar, crm_mpn = index(crm, "id")
    fmm_bar, fmm_mpn = index(fms["master"], "id")
    _, fmd_mpn = index(fms["daily"], "product_id")
    crm_by_id = {r["id"]: r for r in crm}
    fmm_by_id = {r["id"]: r for r in fms["master"]}
    # canonical GTIN-14 already held by any store product (all of them, stamped or not)
    held = defaultdict(set)
    for p in store:
        for g in gtins(p["gtin"]):
            held[g].add(p["id"])
    plan, conflicts, basis = [], [], Counter()
    checks = Counter()
    for p in store:
        sku = alnum(p["sku"])
        own = gtins(p["gtin"]) | gtins(p["ff_ean"])
        f = fmatch.get(p["id"], {})
        fm_ = {g for e in f.get("eans", []) for g in gtins(e)}
        ok = lambda r: idstamp_brand_ok(p["br"], r.get("brand"))  # noqa: E731
        crm_rows = [r for r in crm_mpn.get(sku, []) if ok(r)]
        fmm_rows = [r for r in fmm_mpn.get(sku, []) if ok(r)]
        fmd_rows = [r for r in fmd_mpn.get(sku, []) if ok(r)]
        mb_ = {g for r in crm_rows + fmm_rows + fmd_rows for g in idstamp_row_gtins(r)}
        g, how, why = idstamp_pick_gtin(own, fm_, mb_)
        if why:
            conflicts.append({"id": p["id"], "why": why, "own": sorted(own), "fms_match": sorted(fm_), "mpn_brand": sorted(mb_)})
            basis["conflict"] += 1
            continue
        how = idstamp_independent_basis(how, g, crm_rows + fmm_rows)
        crm_id = idstamp_master_id(g, crm_bar, crm_rows)
        fmm_id = idstamp_master_id(g, fmm_bar, fmm_rows)
        verification = "no_gtin"
        if g:
            # every master row the GTIN resolves to must describe the same product as the listing (rule 5)
            resolved = [("crm", crm_by_id[i]) for i in crm_bar.get(g, ()) if i in crm_by_id] +                        [("fms_master", fmm_by_id[i]) for i in fmm_bar.get(g, ()) if i in fmm_by_id]
            verdicts = [(src, r, *idstamp_master_agrees(p["br"], p["sku"], r)) for src, r in resolved]
            wrong = [(r, why_) for _, r, ok_, why_ in verdicts if not ok_]
            if wrong:
                conflicts.append({"id": p["id"], "why": "gtin resolves to a different product: " + wrong[0][1], "own": sorted(own),
                                  "fms_match": sorted(fm_), "mpn_brand": sorted(mb_), "gtin14": g, "basis": how,
                                  "master": [{"brand": r.get("brand"), "mpn": r.get("mpn"), "id": r.get("_id")} for r, _ in wrong],
                                  "resolved": [{"source": src, "id": r.get("_id"), "brand": r.get("brand"), "mpn": r.get("mpn"),
                                                "verdict": "agrees" if ok_ else "disagrees", "reason": why_} for src, r, ok_, why_ in verdicts]})
                basis["conflict_master_mismatch"] += 1
                continue
            # how strongly the master rows back the listing: an MPN-level agreement, a brand-only agreement (the GTIN may
            # name another product of the same brand: audit these), or no master row at all (nothing to contradict)
            # the WEAKEST resolved master decides: one brand-only master makes the whole row brand_only
            strong = {"mpn", "swapped columns", "mpn variant"}
            verification = ("no_master" if not verdicts else
                            "mpn" if all(why_ in strong for _, _, _, why_ in verdicts) else "brand_only")
        asins = set()
        if g is not None and fm_ == {g}:  # the historical FMS match names exactly this GTIN and nothing else
            asins |= {str(a).strip().upper() for a in f.get("asins", [])}
        for mid, rows in ((crm_id, crm_by_id), (fmm_id, fmm_by_id)):
            if mid and rows[mid]["asin"]:
                asins.add(str(rows[mid]["asin"]).strip().upper())
        asin, n_asin = one(asins)
        if asin and not ASIN_RE.match(asin):
            asin = None
        if n_asin > 1:
            basis["asin_conflict_dropped"] += 1
        if not (g or crm_id or fmm_id or asin):
            basis["no_identity"] += 1
            continue
        basis[how or "ids_only"] += 1
        checks[verification] += 1          # counted only for rows that enter the plan, so the receipt reconciles to `stamped`
        plan.append({"id": p["id"], "st": p["st"], "gtin14": g, "crm_master_id": crm_id, "fms_master_id": fmm_id,
                     "asin": asin, "basis": how or "ids_only", "verification": verification, "has_store_gtin": bool(p["gtin"]),
                     "alt_gtins": sorted((fm_ | mb_) - {g}) if g else []})
    owners = Counter(r["gtin14"] for r in plan if r["gtin14"])
    for r in plan:
        g = r["gtin14"]
        others = (held.get(g, set()) - {r["id"]}) if g else set()
        r["gtin_shared"] = bool(g and (owners[g] > 1 or others))
        r["set_global_unique_id"] = bool(g and not r["has_store_gtin"] and not r["gtin_shared"])
    (HERE / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    (HERE / "conflicts.json").write_text(json.dumps(conflicts), encoding="utf-8")
    print(json.dumps({"store": len(store), "stamped": len(plan), "by_status": Counter(r["st"] for r in plan),
                      "basis": basis, "master_verification": checks, "gtin14": sum(1 for r in plan if r["gtin14"]),
                      "crm_master": sum(1 for r in plan if r["crm_master_id"]),
                      "fms_master": sum(1 for r in plan if r["fms_master_id"]),
                      "asin": sum(1 for r in plan if r["asin"]),
                      "new_global_unique_id": sum(r["set_global_unique_id"] for r in plan),
                      "shared_gtin_products": sum(r["gtin_shared"] for r in plan), "conflicts": len(conflicts)}))


if __name__ == "__main__":
    main()
