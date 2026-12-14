"""Duplicate-listing criterion for the Envision store census (controller, 2 Dec 2026). Pure functions, no store access.

Two listings sharing a GTIN / SKU / master id are a TRUE DUPLICATE only when ALL hold:
  1. they are not linked Polylang translations of each other (a linked translation is ONE product in two languages and is
     never retired, whatever its title language);
  2. brand AND MPN agree (MPN keeps a model-suffix '+': DS423+ is not DS423);
  3. variant / pack size / capacity agree (2TB is not 600GB, a twin pack is not a single cartridge, XL is not standard);
  4. the titles share at least one non-brand token (a RAM module and a cable that carry one SKU are not the same product).
Anything else that shares an identifier is IDENTITY-CONFLICT and goes to the wrong-identity work list.
Survivor order: advertised > priced > certified v2 > has orders > lower id.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

DUPLICATE, CONFLICT, TRANSLATION = "DUPLICATE", "IDENTITY-CONFLICT", "TRANSLATION"
_ALNUM = re.compile(r"[^a-z0-9]")
_CAP = re.compile(r"(\d+(?:[.,]\d+)?)\s?(tb|gb|mb|ml|pages?|pagina|w|mah|inch|in|cm|mm|m)\b")
_PACK = re.compile(r"(\d+)\s?[- ]?(?:pack|pk|stuk|stuks|st|x\b)|\bx\s?(\d+)\b|\b(\d+)\s?(?:x|stuk)")
_WORDS = {"twin": 2, "twinpack": 2, "dual": 2, "triple": 3, "single": 1}
PRIMARY_LANG = "en"
_BRAND_STOP = {"original", "genuine", "new", "the", "for", "with", "and", "black", "ink", "toner", "cartridge", "pack"}


def norm(s: str | None) -> str:
    return _ALNUM.sub("", (s or "").lower().replace("+", "plus"))


def tokens(title: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (title or "").lower().replace("+", " plus ")) if len(t) > 1}


def translation_linked(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """True when each listing names the other as its translation (reciprocal Polylang group, different language)."""
    la, lb = str(a.get("lang") or ""), str(b.get("lang") or "")
    ta, tb = a.get("translations") or {}, b.get("translations") or {}
    return bool(la and lb and la != lb and isinstance(ta, dict) and isinstance(tb, dict)
                and ta.get(lb) == b.get("id") and tb.get(la) == a.get("id"))


def brand_ok(a: dict[str, Any], b: dict[str, Any]) -> bool:
    ba = {norm(x) for x in str(a.get("brand") or "").split("|") if x}
    bb = {norm(x) for x in str(b.get("brand") or "").split("|") if x}
    if ba and bb:
        return bool(ba & bb)
    ref, other = (ba, b) if ba else (bb, a)
    return bool(ref) and any(x in norm(other.get("title")) for x in ref)


def mpn_ok(a: dict[str, Any], b: dict[str, Any]) -> bool:
    sa, sb = norm(a.get("sku")), norm(b.get("sku"))
    if sa and sa == sb:
        return True
    ta, tb = norm(str(a.get("title") or "") + str(a.get("sku") or "")), norm(str(b.get("title") or "") + str(b.get("sku") or ""))
    return (len(sa) >= 5 and sa in tb) or (len(sb) >= 5 and sb in ta)


def _caps(title: str) -> set[str]:
    return {f"{n.replace(',', '.')}{u}" for n, u in _CAP.findall((title or "").lower())}


def _packs(title: str) -> set[int]:
    t = (title or "").lower()
    out = {int(x) for m in _PACK.findall(t) for x in m if x and int(x) > 0}
    out |= {v for w, v in _WORDS.items() if re.search(rf"\b{w}\b", t)}
    return out


def _xl(d: dict[str, Any]) -> bool:
    """High-yield / XL model: '2510XL', '18XL' in title or SKU, or a standalone 'XL'."""
    title = str(d.get("title") or "")
    return bool(re.search(r"[0-9]xx?l", norm(title + str(d.get("sku") or ""))) or re.search(r"(?<![a-z0-9])xx?l(?![a-z0-9])", title.lower()))


def variant_ok(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Capacity, pack size and model suffix must not disagree where both titles state them."""
    ta, tb = str(a.get("title") or ""), str(b.get("title") or "")
    ca, cb = _caps(ta), _caps(tb)
    if ca and cb and not (ca & cb):
        return False
    pa, pb = _packs(ta), _packs(tb)
    if pa and pb and not (pa & pb):
        return False
    ka, kb = tokens(ta), tokens(tb)
    plus_a = {x for x in re.findall(r"[a-z0-9]+(?=\s?\+)", ta.lower())}
    plus_b = {x for x in re.findall(r"[a-z0-9]+(?=\s?\+)", tb.lower())}
    if (plus_a - plus_b) & kb or (plus_b - plus_a) & ka:   # 'DS423+' on one side, plain 'DS423' on the other
        return False
    return _xl(a) == _xl(b)


def title_overlap_ok(a: dict[str, Any], b: dict[str, Any]) -> bool:
    # every word of every declared brand is a brand token ('Hewlett Packard' -> hewlett, packard), as well as its joined form
    brands: set[str] = set()
    for d in (a, b):
        for x in str(d.get("brand") or "").split("|"):
            brands |= tokens(x) | {norm(x)}
    shared = (tokens(str(a.get("title") or "")) & tokens(str(b.get("title") or ""))) - brands - _BRAND_STOP
    if shared:
        return True
    # a model number written two ways ('LC3213' / 'LC-3213VAL') shares no token: accept when the MPN sits inside both titles
    na, nb = norm(str(a.get("title") or "")), norm(str(b.get("title") or ""))
    return any(len(m) >= 5 and m in na and m in nb for m in (norm(a.get("sku")), norm(b.get("sku"))))


def classify(listings: Iterable[dict[str, Any]]) -> tuple[str, str]:
    """-> (class, reason) for the listings that share an identifier. A cluster whose every pair is a linked translation is
    TRANSLATION (one product, nothing to retire); pairs that are translations of each other are skipped; any other pair must
    pass brand, MPN, variant and title-overlap."""
    L = list(listings)
    # a linked translation follows its primary-language post (same product by construction); only the remaining listings are
    # compared with each other, so a Dutch title is never judged against an unrelated English copy
    followers = [x for x in L if str(x.get("lang") or "") not in ("", PRIMARY_LANG)
                 and any(y is not x and str(y.get("lang") or "") == PRIMARY_LANG and translation_linked(x, y) for y in L)]
    linked = len(followers)
    L = [x for x in L if x not in followers]
    if len(L) == 1 and linked:
        return TRANSLATION, "linked translations of one product"
    bad: list[str] = []
    for i, a in enumerate(L):
        for b in L[i + 1:]:
            if translation_linked(a, b):
                linked += 1
                continue
            why = [n for n, ok in (("brand", brand_ok(a, b)), ("mpn", mpn_ok(a, b)), ("variant", variant_ok(a, b)),
                                   ("title", title_overlap_ok(a, b))) if not ok]
            if why:
                bad.append(f"{a['id']}/{b['id']}:{'+'.join(why)}")
    if bad:
        return CONFLICT, "disagree: " + ";".join(bad[:3])
    return DUPLICATE, "brand, MPN, variant and title agree; no linked translation among the retire candidates"


class TranslationRetirementRefused(ValueError):
    """The retire list would include a linked Polylang translation (or strand one): a translation is one product with its
    primary-language post and is never retired on its own."""


def retire_candidates(listings: Iterable[dict[str, Any]], advertised: set[str], certified: set[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Survivor first by advertised > priced > certified v2 > has orders > lower id. Linked translations of the survivor
    are never returned as retire candidates (they stay).

    REFUSED (TranslationRetirementRefused, nothing returned) when a retire candidate is itself a linked translation of any
    other listing of the cluster, or owns a linked translation in the cluster: retiring the primary would strand its
    translation and retiring the translation alone splits one product (2 Dec 2026: a linked NL post was retired by hand
    because its English primary was not the survivor). Such a cluster goes to human review, never to the retire list."""
    def key(d: dict[str, Any]):
        i = str(d["id"])
        return (i not in advertised, not d.get("reg"), i not in certified, not d.get("orders"), int(d["id"]))
    L = list(listings)
    S = sorted(L, key=key)
    sv = S[0]
    retire = [d for d in S[1:] if not translation_linked(sv, d)]
    tied = sorted({str(d["id"]) for d in retire for o in L if o is not d and translation_linked(d, o)})
    if tied:
        raise TranslationRetirementRefused(
            f"survivor {sv['id']}: retire candidate(s) {', '.join(tied)} are linked Polylang translations of another listing "
            f"in the cluster and are never retired; review by hand")
    return sv, retire
