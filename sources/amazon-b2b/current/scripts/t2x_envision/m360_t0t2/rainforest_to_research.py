"""Turn saved Rainforest Amazon UK product records (rainforest_raw/<product_key>.json) into the three research files the
Envision page builder reads, for UK T3 products Icecat could not supply (founder 2026-11-26).

    python -X utf8 rainforest_to_research.py <batch folder> <selection.json>

Identity (all need the Amazon brand to be the supplier brand):
  gtin - the listing's own GTIN/UPC/EAN field is the supplier EAN (or one of its alternative barcodes);
  part - the supplier part number is the listing's model number or appears in its title;
  name - brands without colour variants only: most supplier-title words and every size figure (ml, g, GB, TB...) appear
         in the listing title.
Photos come from the supplier's own record (Qogita), never Amazon, and must be at least 500 px on the short edge. Passing products go to research_raw/, the
rest to research_hold/ reasons in ops/rainforest_held.json. Text never names Amazon. One line out.

UPI B3 (30 Nov 2026): each selected row is resolved through the UPI first (research_identity.py). The research files are
research_raw/<kind>/<product_key>.json with product_key in the payload (the EAN stays as a content field). A row the UPI
does not resolve gets no research file under any key: it is held ("upi: <STATUS>" in ops/rainforest_held.json, details in
ops/upi_held_rainforest.json) and AMBIGUOUS / CONFLICT / UNKNOWN are filed in the UPI proposal inbox. Raw records are read
as rainforest_raw/<product_key>.json (Icecat identity: icecat_raw/<product_key>.json), else the pre-B3 file under the EAN.
"""
import json
import os
import re
import sqlite3
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).absolute().parent))
from icecat_to_research import COLOUR_BRANDS, bkey, canon_brand, g13, pkey  # noqa: E402
import stash_guard  # noqa: E402 - uk_listing(): the one hostname check shared with the guard
import research_identity as ri  # noqa: E402

HERE = Path(__file__).absolute().parent
RAW = HERE / "rainforest_raw"

# identity cross-check (2026-11-30): the page gate's own module and alias list, the store's brand names (brand_terms.json,
# refreshed per wave), the saved Icecat records and, when present, the UPI identities for this wave (upi_identity.json)
GATE = Path(os.environ.get("M360_GATE_DIR") or "S:/q/catfix2/gate")
if not (GATE / "brand_identity.py").exists():
    GATE = HERE.parent / "page_gate"   # the repo copy of the gate
sys.path.insert(0, str(GATE))
import brand_identity as bi  # noqa: E402
from catrules import BRAND_ALIASES  # noqa: E402

_terms_file = HERE / "brand_terms.json"
TERMS = bi.BrandTerms(t["name"] for t in json.loads(_terms_file.read_text(encoding="utf-8"))) if _terms_file.exists() else None
_upi_file = HERE / "upi_identity.json"
UPI = json.loads(_upi_file.read_text(encoding="utf-8")) if _upi_file.exists() else {}


DISPUTES: list[dict] = []   # this run's Icecat-vs-UPI disagreements (ops/upi_identity_disputes.json; never applied)


def _identity(ean: str, product_key=None) -> dict | None:
    """This product's identity (brand + part numbers): the UPI's wins over a saved Icecat record (consumer contract rule 4.6,
    page_gate brand_identity.pick_identity, the page gate's own rule); Icecat alone still gives one when the UPI holds
    none. A disagreement is recorded in DISPUTES (the page gate files it as a UPI proposal), never applied. The Icecat
    record is icecat_raw/<product_key>.json (UPI B3), else the one saved before B3 under the EAN."""
    raw = HERE / "icecat_raw"
    f = ri.keyed(raw, product_key) if product_key is not None else None
    if f is None or not f.exists():
        f = ri.legacy(raw, ean)
    chosen, fields = bi.pick_identity(UPI.get(str(ean).lstrip("0")), bi.icecat_identity(f))
    if fields:
        DISPUTES.append({"ean": str(ean), "fields": fields})
    return chosen
AMAZON_IMAGES = "--amazon-images" in sys.argv
# 2026-11-30 (controller): products the UPI proves - the supplier GTIN and the listing ASIN resolve to the SAME
# product_key (UPI identity check verdict TIED) - are tied by that proof. --upi-tied <identity_check_result.json>
UPI_TIED: dict[str, dict] = {}
if "--upi-tied" in sys.argv:
    _res = json.loads(Path(sys.argv[sys.argv.index("--upi-tied") + 1]).read_text(encoding="utf-8"))
    UPI_TIED = {str(i["gtin"]).lstrip("0"): i for i in _res["items"] if str(i.get("verdict", "")).startswith("TIED")}
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
DROP_SPECS = re.compile(r"(?i)^(asin|best sellers? rank|customer reviews|delivery information|date first available|"
                        r"brand name|is discontinued.*|item model number|global trade identification number|upc|ean|"
                        r"guaranteed software updates until|manufacturer reference|department|special feature|"
                        r"other special features of the product|product features)$")
AMZ = re.compile(r"(?i)\b(amazon|prime|alexa-enabled seller|customer reviews?|best ?sell\w*|bestseller)\b")
SHADE = re.compile(r"(?i)\b(shade|colou?r|foundation|lipstick|lip ?gloss|lip liner|mascara|nail|eyeliner|eye ?shadow|concealer|blush|bronzer|highlighter|brow|primer|powder|tint|hair dye|hair colou?r)\b")
ADDITIONAL = re.compile(r"(?i)^(item weight|product dimensions|package dimensions|item dimensions.*|model (name|number)|manufacturer|"
                        r"number of (items|pieces|packs)|unit count|country of origin|item type name|batteries (required|included)|"
                        r"date first available|colour|color|size|item package quantity)$")
FAQ_KEYS = (("colour", "What colour is it?", "The colour is {}."), ("compatible devices", "Which devices is it compatible with?", "It is compatible with {}."),
            ("connectivity technology", "How does it connect?", "Connectivity: {}."), ("item volume", "What size is it?", "The volume is {}."),
            ("size", "What size is it?", "The size is {}."), ("scent", "What is the scent?", "Scent: {}."),
            ("fragrance concentration", "What is the fragrance concentration?", "Concentration: {}."),
            ("hair type", "Which hair type is it for?", "Hair type: {}."), ("skin type", "Which skin type is it for?", "Skin type: {}."),
            ("material", "What is it made of?", "Material: {}."), ("form factor", "What form factor is it?", "Form factor: {}."),
            ("item form", "What form does it come in?", "It comes as a {}."), ("power source", "How is it powered?", "Power source: {}."),
            ("country of origin", "Where is it made?", "Country of origin: {}."))
STOP = {"the", "and", "for", "with", "of", "a", "an", "in", "to", "by", "-", "&", "x"}
SIZE = re.compile(r"(?i)(\d+(?:[.,]\d+)?)\s*(ml|g|kg|gb|tb|mb|mm|cm|w|mah|oz|l)\b")


_SIZE_DB = HERE / "img_size_cache.sqlite"
_size_local = __import__("threading").local()


def _size_db():
    db = getattr(_size_local, "db", None)
    if db is None:
        db = _size_local.db = sqlite3.connect(_SIZE_DB, timeout=30)
        db.execute("create table if not exists s (url text primary key, w integer, h integer)")
    return db


def img_size(url: str) -> tuple[int, int]:
    """Photo size from the image header; checked once per URL, then read from img_size_cache.sqlite (never fetched again)."""
    try:
        db = _size_db()
        row = db.execute("select w, h from s where url=?", (url,)).fetchone()
    except sqlite3.Error:   # a damaged or locked cache must not stop a run: measure without it
        db, row = None, None
    if row:
        return row[0], row[1]
    w, h = _img_size_fetch(url)
    if w and h and db is not None:
        try:
            db.execute("insert or replace into s values (?,?,?)", (url, w, h))
            db.commit()
        except sqlite3.Error:
            pass
    return w, h


def _img_size_fetch(url: str) -> tuple[int, int]:
    try:
        r = requests.get(url, headers={"Range": "bytes=0-65535"}, timeout=30)
        b = r.content
        if b[:2] == b"\xff\xd8":
            i = 2
            while i < len(b) - 9:
                if b[i] != 0xFF:
                    i += 1
                    continue
                m = b[i + 1]
                if m in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", b[i + 5:i + 9])
                    return w, h
                i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
        if b[:8] == b"\x89PNG\r\n\x1a\n":
            return struct.unpack(">II", b[16:24])
    except Exception:  # noqa: BLE001
        pass
    return 0, 0


def words(t: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (t or "").lower()) if w not in STOP and len(w) > 1]


def sizes(t: str) -> set[str]:
    return {(n.replace(",", ".").rstrip("0").rstrip("."), u.lower()) for n, u in SIZE.findall(t or "")}


def clean(t: str) -> str:
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return "" if AMZ.search(t) else t


def convert(sel: dict, p: dict) -> tuple[dict | None, str]:
    ean = sel["ean"]
    brand = p.get("brand") or ""
    if bkey(brand) != bkey(sel.get("brand")) and not bkey(brand).startswith(bkey(sel.get("brand"))[:5]):
        return None, f"brand mismatch: listing {brand} vs supplier {sel.get('brand')}"
    specs_raw = p.get("specifications") or []
    flat = {}
    for s in specs_raw:
        if s.get("name") and s.get("value"):
            flat.setdefault(s["name"].strip().lower(), str(s["value"]).strip())
    asked = {g13(ean)} | {g13(x) for x in sel.get("gtins") or []}
    codes = {g13(c) for v in (p.get("gtin"), flat.get("global trade identification number"), flat.get("upc"), flat.get("ean"))
             for c in re.findall(r"\d{8,14}", str(v or ""))}
    asked, codes = asked - {""}, codes - {""}   # Codex r7 P1: an invalid barcode ('') never proves identity
    model = p.get("model_number") or flat.get("model number") or flat.get("item model number") or ""
    if re.fullmatch(r"\d{8,14}", model or "") and re.fullmatch(r"[A-Za-z0-9-]*\d[A-Za-z0-9-]*", flat.get("model name") or ""):
        model = flat["model name"]
    smpn = sel.get("itscope_mpn") or ""
    title_full = p.get("title") or ""
    # 2026-11-30 (controller blocker): Rainforest never supplies a page whose brand, model number or leading title brands
    # disagree with the identity Icecat or the UPI holds for this GTIN - a mismatch holds the product, it never falls back
    # (the Canon CL-541 EAN matched a junk listing titled "CAMBRIONIX ... POWERPAD15S" and went live as "Canon CAMBRIONIX")
    ident = _identity(ean, sel.get("product_key"))
    why = bi.research_conflict({"brand": brand, "title": title_full, "model": model}, ident, TERMS, BRAND_ALIASES)
    if why:
        return None, f"identity: {why}"
    how = ""
    if codes & asked:
        how = f"listing barcode {sorted(codes & asked)[0]} is the supplier EAN"
    elif smpn and (pkey(smpn) == pkey(model) or pkey(smpn) in re.sub(r"[^a-z0-9]", "", title_full.lower())):
        how = f"supplier part {smpn} is the listing model number"
    elif bkey(brand) not in COLOUR_BRANDS and not SHADE.search(f"{sel.get('title')} {title_full}"):
        sw = [w for w in words(sel.get("title")) if w not in words(brand)]
        tw = set(words(title_full))
        cover = sum(w in tw for w in sw) / max(1, len(sw))
        if cover >= 0.6 and sizes(sel.get("title")) <= sizes(title_full):
            how = f"listing title names the exact product and size ({cover:.0%} of the supplier title)"
    tied = UPI_TIED.get(str(ean).lstrip("0"))
    if not how and tied and tied.get("product_key") and str(tied.get("asin_in_queue") or "") == str(p.get("asin") or "") \
            and tied.get("asin_product_key") == tied.get("product_key"):
        how = f"UPI: supplier GTIN and listing {p.get('asin')} are the same product_key {tied['product_key']}"
    if not how:
        return None, "listing cannot be tied to the supplier EAN or part"
    # 2026-11-29 (Codex stash_guard r4 P1): a saved listing for ANOTHER ASIN than the one selected (Amazon redirects) is
    # accepted only on the strongest proof - its own barcode is the supplier EAN. A part-number or title match is not enough.
    want = str(sel.get("asin") or "").strip()
    if want and str(p.get("asin") or "").strip() != want and not (codes & asked):
        return None, f"saved listing is ASIN {p.get('asin')}, not the selected {want}, and its barcode does not prove it"
    # The publisher refuses Amazon-hosted photos and documents (BANNED_HOSTS), so photos come from the supplier's own
    # product record (Qogita imageUrl; founder 2026-11-25: supplier data may stand in when the brand site blocks reading).
    imgs = []
    try:
        sup = json.loads((HERE / "supplier_records" / f"{ean}.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        sup = {}
    q = sup.get("qogita") or {}
    for u in [q.get("imageUrl")] + list(q.get("images") or []):
        if isinstance(u, dict):
            u = u.get("url")
        if u and u.startswith("https://") and u not in {i["url"] for i in imgs}:
            w, h = img_size(u)
            if min(w, h) >= 500:
                imgs.append({"url": u, "alt": "", "source_page": q.get("productUrl") or ""})
    if not imgs and AMAZON_IMAGES:   # founder 2026-11-26: "use Amazon photos for the remaining 280"
        for im in ([p.get("main_image")] if p.get("main_image") else []) + (p.get("images") or []):
            u = (im or {}).get("link")
            if not u or not u.startswith("https://m.media-amazon.com/images/I/") or u in {i["url"] for i in imgs} or len(imgs) >= 6:
                continue
            w, h = img_size(u)
            if min(w, h) >= 500:
                imgs.append({"url": u, "alt": "", "source_page": p.get("link") or ""})
    if not imgs:
        return None, "no supplier photo of 500 px or more (Amazon photos are not allowed on the store)"
    head = re.split(r"\s[-|–]\s|,\s|\s\(", title_full)[0].strip()
    title = head if len(head.split()) >= 3 else title_full[:120]
    if not title.lower().startswith(brand.lower()) and bkey(title.split()[0]) != bkey(brand):
        title = f"{brand.title() if brand.isupper() else brand} {title}"
    if len(title) > 80 and ", " in title[25:]:
        title = title[:25] + title[25:].split(", ")[0]
    for i in imgs:
        i["alt"] = title
    bullets, reasons = [], []
    for b in p.get("feature_bullets") or []:
        b = clean(b)
        if not b:
            continue
        m = re.match(r"^([A-Z0-9][A-Za-z0-9 &/+'’]{2,60}?)\s*(?::|\s[-–—])\s+(.+)$", b)
        if m and len(m.group(1).split()) <= 6:
            hb = m.group(1).strip()
            head_b, body = (hb.capitalize() if hb.isupper() else hb), m.group(2).strip()
        else:
            head_b, body = "", b
        if body.lower() in {x["text"].split(": ", 1)[-1].lower() for x in reasons}:
            continue
        first = re.split(r"(?<=[.!?])\s", body)[0].rstrip(".")
        bullets.append(first[:160] if len(first) <= 160 else (head_b or first[:157].rsplit(" ", 1)[0]))
        reasons.append({"text": (f"{head_b}: {body}" if head_b else body)[:400], "url": p.get("link") or ""})
    # v2 standard (founder 2026-11-26 "Fix, rebuild, then continue"): two specification tables (Technical details +
    # Additional information), listing ingredients / directions / safety text as facts, 4-6 literal questions, and NO
    # "From the manufacturer" block - listing bullets are not manufacturer content, so they feed About this item only.
    seen, tech, extra = set(), [], []
    for s in specs_raw:
        n, v = (s.get("name") or "").strip(), clean(s.get("value"))
        if not n or not v or DROP_SPECS.match(n) or n.lower() in seen:
            continue
        seen.add(n.lower())
        (extra if ADDITIONAL.match(n) else tech).append({"name": n, "value": v})
    info = {}
    for sec in ((p.get("important_information") or {}).get("sections") or []):
        k = re.sub(r"[:\s]+$", "", str(sec.get("title") or "")).strip().lower()
        body = clean(re.sub(r"\s+", " ", str(sec.get("body") or "")))
        if k and body:
            info[k] = body[:1500]
    if info.get("ingredients"):
        tech.append({"name": "Ingredients", "value": info["ingredients"]})
    if info.get("directions"):
        tech.append({"name": "Directions for use", "value": info["directions"]})
    specs = [g for g in ({"group": "Technical details", "specs": tech}, {"group": "Additional information", "specs": extra}) if g["specs"]]
    box = [clean(x) for x in (p.get("whats_in_the_box") or []) if clean(x)]
    if not box:
        bc = next((flat[k] for k in ("box contents", "included components", "what's in the box") if flat.get(k)), "")
        box = [x.strip() for x in re.split(r"[,;]", bc) if x.strip() and clean(x)]
    docs = [{"label": re.sub(r"\s*\(PDF\)\s*$", "", d.get("name") or "Document"), "href": d["link"], "meta": "PDF"}
            for d in p.get("documents") or [] if str(d.get("link") or "").startswith("https://") and "amazon" not in d["link"]]
    seen_d, docs_u = set(), []
    for d in docs:
        if d["href"] not in seen_d:
            seen_d.add(d["href"])
            docs_u.append(d)
    desc = clean(re.sub(r"(?i)^\s*(product description|about this item)\s*", "", str(p.get("description") or "")))
    desc = re.split(r"(?i)\b(ingredients|safety (warning|information)|directions)\b", desc)[0].strip() if desc else ""
    if len(desc) < 60:
        desc = " ".join(r["text"].split(": ", 1)[-1].rstrip(".") + "." for r in reasons[:3])
    desc = re.sub(r"\s+", " ", desc)[:900]
    lf = {k: v for k, v in flat.items()}
    faq, asked = [], set()

    def add(q, a):
        if a and q not in asked and len(faq) < 6:
            asked.add(q)
            faq.append({"q": q, "a": a})
    for key, q, fmt in FAQ_KEYS:
        v = clean(lf.get(key))
        if v:
            add(q, fmt.format(v))
    if info.get("directions"):
        add("How do I use it?", info["directions"][:400])
    if info.get("safety information"):
        add("Are there any safety warnings?", info["safety information"][:400])
    if box:
        add("What is in the box?", "; ".join(box) + ".")
    for r in tech:   # top up to four with literal spec answers
        if len(faq) >= 4:
            break
        if len(r["value"]) <= 120 and r["name"] not in ("Ingredients", "Directions for use") and not re.search(r"(?i)discontinued|asin|rank|review", r["name"]):
            add(f"What is the {r['name'].lower()}?", f"{r['name']}: {r['value']}.")
    src = p.get("link") or ""
    man = {"ean": ean, "mpn": smpn or (model if model and not re.fullmatch(r"\d{8,14}", model) else ""), "title": title,
           "brand": canon_brand(brand.title() if brand.isupper() else brand), "category": (p.get("categories") or [{}])[-1].get("name", ""),
           "identity": {"confirmed": True, "how": f"Amazon UK listing {p.get('asin')}: {how}", "variant": title},
           "source_urls": [src], "fetched_utc": NOW, "bullets": bullets[:7], "description": desc, "specs": specs, "box": box,
           "documents": docs_u[:6], "images": imgs, "videos": [], "faq": faq, "gaps": [], "source": "rainforest"}
    compliance = []
    if info.get("safety information"):
        compliance.append({"field": "safety_warning", "value": info["safety information"][:600], "url": src})
    for k, field in (("country of origin", "country_of_origin"), ("manufacturer", "manufacturer"), ("batteries required", "batteries"),
                     ("batteries included", "batteries"), ("material composition", "material")):
        if clean(lf.get(k)):
            compliance.append({"field": field, "value": clean(lf[k]), "url": src})
    m360 = {"ean": ean, "mpn": man["mpn"], "checked_utc": NOW[:10], "facts": {
        "warranty": [{"field": "length", "value": clean(lf[k]), "url": src} for k in ("manufacturer warranty", "warranty description") if clean(lf.get(k))],
        "support": [], "security_support": [], "compliance": compliance,
        "sustainability": [], "lifecycle": [{"field": "update_period", "value": lf["guaranteed software updates until"], "url": src}]
        if lf.get("guaranteed software updates until") and "unknown" not in lf["guaranteed software updates until"].lower() else []}}
    gap = {"ean": ean, "checked_utc": NOW, "reasons": [], "box_contents": [{"text": b, "url": src} for b in box],
           "accessories": [], "sustainability": [], "videos": [], "searched": {"identity": [src]},
           "notes": "Rainforest Amazon UK listing: no manufacturer block (listing text is not manufacturer content)"}
    return {"manufacturer": man, "m360_facts": m360, "gapfill": gap}, "ok"


def main(resolver=None) -> int:
    batch, sel_path = Path(sys.argv[1]), Path(sys.argv[2])
    sel = json.loads(sel_path.read_text(encoding="utf-8"))
    ok, held = 0, {}
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415
    resolved, upi_held = ri.split(sel, resolver)
    for h in upi_held:
        held[h["ean"]] = f"upi: {h['status']}"

    def work(item):   # photo checks are network-bound: 8 products at a time
        r, key = item
        r = {**r, "product_key": key}   # in memory only: _identity() reads the Icecat record by product_key
        f = ri.saved(RAW, r, key)
        if f is None:
            return r, None, "not fetched"
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("product"):
            return r, None, f"no listing: {d.get('error')}"
        if not stash_guard.uk_listing(d["product"].get("link")):   # 2026-11-29 (Codex stash_guard r1/r2): host must be amazon.co.uk
            return r, None, "saved listing is not amazon.co.uk"
        return (r, *convert(r, d["product"]))
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(work, resolved))
    for r, out, why in results:
        if not out:
            held[r["ean"]] = why
            continue
        for sub, body in out.items():
            p = batch / "research_raw" / sub
            p.mkdir(parents=True, exist_ok=True)
            ri.keyed(p, r["product_key"]).write_text(json.dumps(ri.stamped(body, r["product_key"], r["upi"]), ensure_ascii=False, indent=1),
                                                     encoding="utf-8")
        ok += 1
    (batch / "ops").mkdir(parents=True, exist_ok=True)
    (batch / "ops" / "rainforest_held.json").write_text(json.dumps(held, indent=1), encoding="utf-8")
    receipt = ri.hold(upi_held, batch / "ops" / "upi_held_rainforest.json", "rainforest-research")
    (batch / "ops" / "upi_identity_disputes.json").write_text(json.dumps(DISPUTES, indent=1), encoding="utf-8")
    receipt["identity_disputes"] = len(DISPUTES)
    print(json.dumps({"written": ok, "held": len(held), **receipt}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
