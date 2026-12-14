"""Brand / identity cross-checks shared by the page gate and the wave research converters (2026-11-30).

Why: a Rainforest record matched the Canon CL-541 cartridge's EAN to a junk Amazon listing titled "CAMBRIONIX CBRX1098S
POWERPAD15S ..."; the builder prefixed the brand ("Canon CAMBRIONIX ...") and the page gate passed it. Two rules:

  * title_conflict: the run of brand names at the START of a title must be the product's own brand (or a brand of the same
    family, or a reviewed co-brand pair, below). "Canon CAMBRIONIX ..." -> Cambrionix conflicts with Canon. Brand names
    later in a title ("... for Canon", "ASUS ROG Strix ... AMD") are not judged: compatibility and chipsets are named there.
  * research_conflict: a non-Icecat source (Rainforest) may supply a page only when its brand, its model number and the
    brands leading its title agree with the identity Icecat or the UPI holds for that GTIN. A mismatch means hold, never
    fall back.

Two strengths of "the same brand" (Codex r1):
  * related(): identity agreement - the same name, one name a prefix of the other (ASUS / ASUS ROG), an alias, or a
    reviewed FAMILY (parent / sub-brand, maker / product brand). Used for research_conflict and gate D18.
  * cobranded(): related() plus reviewed CO-BRAND pairs - an OEM part title naming the component maker or the OEM it
    rebadges ("DELL HBA QLOGIC ..."). Used ONLY for the leading-title check, never to accept an identity.
Families and pairs come from the 2026-11-30 back-test over 10,327 published pages; every entry was looked at.
"""
from __future__ import annotations

import json
import re
import unicodedata
from itertools import combinations
from pathlib import Path
from typing import Any, Iterable

# brand terms that are ordinary words in titles; never judged as brands
STOP = {"sas", "raid", "tape", "grey", "mac", "online", "ref", "ace", "phyto", "cherry", "sapphire", "boss", "geh", "creative",
        "sole"}

FAMILIES = [
    {"hp", "hpinc", "hewlettpackard", "hpe", "hewlettpackardenterprise", "aruba"},
    {"amd", "advancedmicrodevices"},
    {"seagate", "lacie"},
    {"westerndigital", "wd", "wdblack", "sandisk"},
    {"sandisk", "nintendo"},          # licensed Nintendo Switch cards
    {"kanebo", "sensai"},
    {"schwarzkopf", "igora", "got2b"},
    {"revlon", "cutex"},
    {"fragranceworld", "frenchavenue"},
    {"sebastianprofessional", "sebman"},
    {"epos", "sennheiser"},
    {"myperfumes", "arabiyat"},
    {"sterlingparfums", "armaf"},
    {"fujifilm", "instax"},
    {"ibm", "lenovo"},
    {"wella", "wellaprofessionals", "eimi"},
    {"joanna", "rzepa"},
    {"avm", "fritz"},
    {"tigi", "bedhead"},
    {"garnier", "fructis"},
    {"revolutionbeautylondon", "revolutionbeauty", "makeuprevolution", "revolutionpro"},
    {"logitech", "logitechg", "bluemicrophones"},
    {"marvis", "ludovicomartelli"},
    {"organicshop", "naturasiberica"},
    {"poly", "plantronics", "plantronicspoly"},
    {"fonex", "gummy", "fonexgummy"},
]

# reviewed OEM co-brand pairs seen leading live titles (server and PC parts): {page brand, other brand}
COBRANDS = {frozenset(p) for p in [
    ("ibm", "qlogic"), ("ibm", "emulex"), ("ibm", "brocade"), ("ibm", "cisco"), ("ibm", "dell"),
    ("dell", "qlogic"), ("dell", "intel"), ("dell", "broadcom"), ("dell", "cisco"), ("dell", "kingston"),
    ("lenovo", "qlogic"), ("lenovo", "emulex"), ("lenovo", "intel"), ("lenovo", "micron"), ("lenovo", "brocade"),
    ("supermicro", "aoc"), ("asrock", "amd"),
]}


def key(s: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _ascii(s: Any) -> str:
    return unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()


ARTICLES = {"le", "la", "les", "l", "el", "al", "the", "il", "lo"}


def _spellings(s: Any) -> set[str]:
    """Keys a brand name is stored under: accents transliterated (L'Oréal -> loreal) and accents dropped (L'Oréal -> loral)."""
    s = str(s or "")
    dropped = "".join(c for c in s if ord(c) < 128)
    return {k for k in (key(_ascii(s)), key(dropped)) if k}


def _unarticled(s: Any) -> str:
    """The name without a leading article (Le Falcone -> falcone, as the UPI keys some houses); '' when it has none.
    Codex r1: compared by EXACT equality only, never by prefix (Le Falcone must not agree with Falcon)."""
    words = re.findall(r"[a-z0-9]+", _ascii(s).lower())
    return key(" ".join(words[1:])) if len(words) > 1 and words[0] in ARTICLES else ""


def _same(ka: str, kb: str) -> bool:
    if ka == kb:
        return True
    short, long_ = sorted((ka, kb), key=len)
    if len(short) >= 2 and long_.startswith(short):    # ASUS / ASUS ROG, HP / HP Inc
        return True
    return any(ka in f and kb in f for f in FAMILIES)


def _keys(a: str, aliases: dict[str, str] | None) -> set[str]:
    canon = {key(k): key(v) for k, v in (aliases or {}).items()}
    return {canon.get(k, k) for k in _spellings(a)}


def related(a: str, b: str, aliases: dict[str, str] | None = None) -> bool:
    """Identity agreement: same brand, a name prefix (ASUS / ASUS ROG), an alias pair, one reviewed family, or the same
    name once a leading article is dropped (exact match only)."""
    ka, kb = _keys(a, aliases), _keys(b, aliases)
    if any(_same(x, y) for x in ka for y in kb):
        return True
    ua, ub = _unarticled(a), _unarticled(b)
    return bool((ua and (ua in kb or ua == ub)) or (ub and ub in ka))


def cobranded(a: str, b: str, aliases: dict[str, str] | None = None) -> bool:
    """related(), or a reviewed OEM co-brand pair. Only for the leading-title check."""
    if related(a, b, aliases):
        return True
    return any(frozenset((x, y)) in COBRANDS for x in _keys(a, aliases) for y in _keys(b, aliases))


class BrandTerms:
    """The store's brand names, longest first, as start-of-text matchers."""

    def __init__(self, names: Iterable[str]):
        clean = {n.strip() for n in names if n and n.strip()}
        self.names = sorted((n for n in clean if n.lower() not in STOP and len(key(n)) >= 3), key=lambda s: -len(s))
        self._pats = [(n, re.compile(re.escape(n.lower()) + r"(?![a-z0-9])")) for n in self.names]

    def leading(self, title: str) -> list[str]:
        """Brand names at the very start of the title, in order ('Canon CAMBRIONIX CBRX...' -> ['Canon', 'Cambrionix'])."""
        s, out = (title or "").lower().lstrip(), []
        for _ in range(4):
            hit = next(((n, m) for n, p in self._pats if (m := p.match(s))), None)
            if not hit:
                break
            out.append(hit[0])
            s = s[hit[1].end():].lstrip(" -/&|")
        return out


def title_conflict(title: str, brand: str, terms: BrandTerms, aliases: dict[str, str] | None = None,
                   identity: dict[str, Any] | None = None) -> list[str]:
    """Brands leading the title that are not `brand`, nor of its family, nor a reviewed co-brand of it.

    Product-name exception (controller 2026-11-30, page 126217 "Le Falcone Risala For You"): when the FIRST leading brand
    is the product's own brand AND agrees with the GTIN's identity (Icecat / UPI), a store-brand word that comes only after
    it is part of the product name - but only when the identity names no product, or its product name contains that word.
    "Canon CAMBRIONIX ..." still conflicts: Icecat names the product "CL-541", which has no Cambrionix in it."""
    lead = terms.leading(title)
    bad = [n for n in lead if not cobranded(n, brand, aliases)]
    if not bad or not identity or not lead or lead[0] in bad or not brand_agrees(lead[0], identity, aliases, False):
        return bad
    names = [_tokens(x) for x in identity.get("names") or [] if _tokens(x)]
    return [n for n in bad if names and not any(_has_phrase(nm, _tokens(n)) for nm in names)]


def _tokens(s: Any) -> list[str]:
    return re.findall(r"[a-z0-9]+", _ascii(s).lower())


def _has_phrase(words: list[str], phrase: list[str]) -> bool:
    """The whole phrase, word for word, inside the word list (Codex r1: never a substring of another word)."""
    n = len(phrase)
    return n > 0 and any(words[i:i + n] == phrase for i in range(len(words) - n + 1))


def _norm_part(s: Any) -> str:
    return key(s).upper()


def _base_part(s: Any) -> str:
    """A part number without its region / pack suffix: 34BA75QE-B.AEU -> 34BA75QEB, F6U16AE#BGX -> F6U16AE."""
    return _norm_part(re.split(r"[.#/]", str(s or ""), maxsplit=1)[0])


UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
BARCODE = re.compile(r"\d{8,14}")


def part_agrees(model: str, mpns: Iterable[str], title: str = "") -> bool:
    """A source model number agrees with the identity part numbers when one contains the other (3YM62AE vs 3YM62AE#BGX),
    or an identity part number appears in the source title. Nothing to compare (no model, a barcode or a listing id in the
    model field, no identity part number) agrees."""
    m = _norm_part(model)
    real = [x for x in mpns if not BARCODE.fullmatch(str(x or "").strip())]   # a barcode stored as a part number is not one
    parts = [p for p in (_norm_part(x) for x in real) if len(p) >= 4]
    bases = [b for b in (_base_part(x) for x in real) if len(b) >= 4]
    if not m or BARCODE.fullmatch(m) or UUID.match(str(model or "").strip()) or not parts:
        return True
    if any(p in m or m in p for p in parts + bases):
        return True
    t = _norm_part(title)
    return any(p in t for p in parts + bases)


ACCENTABLE = set("aeiouycn")   # letters that carry the accents a UPI brand key loses (é, ö, ç, ñ ...)


def lossy_match(upi_key: str, brand: str) -> bool:
    """The UPI builds brand keys with accented letters DROPPED (L'Oréal -> 'loral'). A source brand spelled without the
    accent names the same brand when deleting at most two accent-bearing letters from the key of its leading whole words
    gives exactly the UPI key ('L'Oreal Paris' -> 'loreal' -> 'loral'). Codex r1: never an in-order subsequence match
    ('dior' must not match 'Director'). Only for UPI keys of 4+ characters."""
    k = key(upi_key)
    if len(k) < 4:
        return False
    words = re.findall(r"[a-z0-9']+", _ascii(brand).lower())
    for i in range(1, len(words) + 1):
        w = key(" ".join(words[:i]))
        if w == k:
            return True
        extra = len(w) - len(k)
        if not 1 <= extra <= 2:
            continue
        spots = [j for j, c in enumerate(w) if c in ACCENTABLE]
        for drop in combinations(spots, extra):
            if "".join(c for j, c in enumerate(w) if j not in drop) == k:
                return True
    return False


# upi.brand_key(): upi.alnum() plus these fixed corporate-name keys (mirrored; the back-test checks parity with the database)
UPI_KEY_FIXES = {"hewlettpackard": "hp", "hpinc": "hp", "hewlettpackardinc": "hp", "hewlettpackardenterprise": "hpe",
                 "hpenterprise": "hpe", "advancedmicrodevices": "amd", "westerndigital": "wd", "lenovogroup": "lenovo",
                 "samsungelectronics": "samsung", "logitechinternational": "logitech"}


def upi_brand_key(s: Any) -> str:
    """upi.brand_key(): lower case, every character outside a-z/0-9 dropped (accented letters too), fixed corporate names."""
    a = re.sub(r"[^a-z0-9]", "", str(s or "").lower())
    return UPI_KEY_FIXES.get(a, a)


def upi_canonical(brand: Any, canon: dict[str, Any]) -> str | None:
    """upi.canonical_brand(brand, product_key) from the alias rows fetched with the identity (upi_identity.identities):
    a product-scoped alias wins ('' = recorded as unknown, or two different canonicals -> None), then a global alias,
    else the brand key itself. None = unknown."""
    b = upi_brand_key(brand)
    if not b:
        return None
    scoped = canon.get("product_aliases") or {}
    if b in scoped:
        return scoped[b] or None
    return (canon.get("global_aliases") or {}).get(b) or b


def _db_canonical(brand: Any, identity: dict[str, Any]) -> tuple[str | None, str | None] | None:
    """(brand's canonical, product's own canonical) as upi.canonical_brand answered them in the identity fetch
    (upi_identity.identities with brands_by_gtin, M10c), or None when this brand was not asked for this identity."""
    if identity.get("source") != "UPI" or "canonical_self" not in identity:
        return None
    answers = identity.get("canonical") or {}
    b = "" if brand is None else str(brand)
    for k in (b, b.strip()):
        if k in answers:
            return answers[k] or None, identity["canonical_self"] or None
    return None


def upi_brand_verdict(brand: Any, identity: dict[str, Any] | None) -> str | None:
    """'agree' / 'disagree' / 'unknown' for a brand against a UPI identity, or None when the UPI has no brand row for it
    (callers then fall back to the local lists).

    M10c: when the identity carries the database's own upi.canonical_brand answers for this brand (canonical /
    canonical_self), they decide: agree when the two canonical codes are equal, unknown when either is NULL, disagree
    otherwise. Without them, the offline rebuild from the fetched alias rows (canon, upi.v_product_brand) decides as
    before: 'unknown' = the product's brand or the page brand's canonical is recorded as unknown, or nothing is known; the
    lossy rebuild of a UPI key (accents dropped) still counts as the same spelling."""
    db = _db_canonical(brand, identity or {})
    if db is not None:
        mine, own = db
        if not mine or not own:
            return "unknown"
        return "agree" if mine == own else "disagree"
    canon = (identity or {}).get("canon") if (identity or {}).get("source") == "UPI" else None
    if not canon or not canon.get("product"):
        return None
    known = {c for c in canon["product"] if c}
    pc = upi_canonical(brand, canon)
    if pc and (pc in known or any(lossy_match(c, str(brand)) for c in known)):
        return "agree"
    if not pc or not known or any(not c for c in canon["product"]):
        return "unknown"
    return "disagree"


def brand_agrees(page_or_source_brand: str, identity: dict[str, Any], aliases: dict[str, str] | None = None,
                 unknown_agrees: bool = True) -> bool:
    """A brand agrees with an identity's brand. A UPI identity with a canonical brand row agrees when upi.canonical_brand
    says so (upi_brand_verdict); 'unknown' is no evidence - it agrees when unknown_agrees (never a fail or a hold).

    M10c: when the database's own upi.canonical_brand answers were fetched for this brand, a 'disagree' (two different
    non-NULL codes) is final - no local name rule overrides it (Codex r1). Otherwise the local name rules decide:
    related(), or for a UPI identity its lossy key rebuilt (lossy_match). An OFFLINE 'disagree' is not final on its own
    (back-test 2026-11-30: the alias table holds 84 reviewed rows, so a strict offline reading would hold 'Rimmel' against
    'rimmellondon' and 'Jo Malone' against 'jomalonelondon' - 176 new false holds)."""
    verdict = upi_brand_verdict(page_or_source_brand, identity)
    if verdict == "agree" or (verdict == "unknown" and unknown_agrees):
        return True
    if verdict == "disagree" and _db_canonical(page_or_source_brand, identity) is not None:
        return False
    ib = identity.get("brand") or ""
    if related(page_or_source_brand, ib, aliases):
        return True
    return identity.get("source") == "UPI" and lossy_match(ib, page_or_source_brand)


def research_conflict(source: dict[str, Any], identity: dict[str, Any] | None, terms: BrandTerms | None = None,
                      aliases: dict[str, str] | None = None) -> str | None:
    """Why a non-Icecat source record may NOT supply this product's page, or None. `source` = {brand, title, model};
    `identity` = {brand, mpns, source} from Icecat or the UPI for the same GTIN (None: nothing to compare)."""
    if not identity:
        return None
    ib, src = identity.get("brand") or "", identity.get("source") or "identity"
    if len(key(ib)) < 3:
        ib = ""   # a one- or two-letter brand key (UPI 'ky') identifies nothing to compare against
    if ib and source.get("brand") and not brand_agrees(source["brand"], identity, aliases):
        return f"brand {source['brand']!r} disagrees with {src} brand {ib!r}"
    if not part_agrees(source.get("model") or "", identity.get("mpns") or [], source.get("title") or ""):
        return f"model {source.get('model')!r} disagrees with {src} part {list(identity.get('mpns') or [])}"
    if terms and ib:
        # leading brands are judged against the SOURCE brand once it agrees with the identity (a UPI key is not a name)
        own = source.get("brand") or ib
        bad = [n for n in title_conflict(source.get("title") or "", own, terms, aliases)
               if not brand_agrees(n, identity, aliases, False)]
        if bad:
            return f"title leads with {bad}, not the {src} brand {ib!r}"
    return None


def icecat_identity(path: Path) -> dict[str, Any] | None:
    """Brand + part number of a saved Icecat record (icecat_raw/<ean>.json), only when Icecat found the product."""
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not d.get("hit"):
        return None
    gi = ((d.get("payload") or {}).get("data") or {}).get("GeneralInfo") or {}
    brand, part = gi.get("Brand") or "", gi.get("BrandPartCode") or ""
    if not brand:
        return None
    names = [x for x in (gi.get("ProductName"), gi.get("Title")) if x]
    return {"brand": brand, "mpns": [part] if part else [], "source": "Icecat", "names": names,
            "gtins": [g.get("GTIN") for g in gi.get("GTINs") or [] if g.get("GTIN")]}


def pick_identity(upi: dict[str, Any] | None, icecat: dict[str, Any] | None,
                  aliases: dict[str, str] | None = None) -> tuple[dict[str, Any] | None, list[str]]:
    """The GTIN's identity and the fields a saved Icecat record disputes (UPI contract rule 4.6, migration step M10a).

    The UPI wins when it holds an identity; a disagreement is filed as a UPI proposal by the caller, never applied. Icecat
    alone still gives the identity (the UPI holds none). An agreeing Icecat record may still fill content: its product
    names, which the D17 name exception reads. Nothing to compare is no dispute: an 'unknown' UPI brand, a one- or
    two-letter UPI brand key, a missing part number. No local alias list settles a brand dispute (callers pass none);
    the UPI's own upi.canonical_brand answers carried on the identity may (M10c)."""
    if not upi or not icecat:
        return upi or icecat, []
    fields = []
    if icecat.get("brand") and len(key(upi.get("brand"))) >= 3 and not brand_agrees(icecat["brand"], upi, aliases):
        fields.append("brand")
    if not all(part_agrees(m, upi.get("mpns") or []) for m in icecat.get("mpns") or []):
        fields.append("mpn")
    if fields:
        return upi, fields
    return {**upi, "names": icecat.get("names") or []}, []
