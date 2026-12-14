"""Turn saved Icecat product JSON (icecat_raw/<product_key>.json, licensed account) into the three research files the Envision
page builder reads (founder 2026-11-26: "Use rainforest, icecat or other sources for the missing 582 products").

    python -X utf8 icecat_to_research.py <batch folder> <selection.json>

For each selected product with an Icecat hit: identity is confirmed only when Icecat lists the supplier EAN for the product
AND the Icecat brand is the supplier brand (and, for brands sold in several colours per model, the Icecat part matches the
supplier part number). Photos must be at least 500 px on the short edge. Passing products go to research_raw/, the rest to
research_hold/ with the reason. One line out.

UPI B3 (30 Nov 2026): each selected row is resolved through the UPI first (research_identity.py). The research files are
research_raw/<kind>/<product_key>.json with product_key in the payload (the EAN stays as a content field). A row the UPI
does not resolve gets no research file under any key: it is held ("upi: <STATUS>" in ops/icecat_held.json, details in
ops/upi_held_icecat.json) and AMBIGUOUS / CONFLICT / UNKNOWN are filed in the UPI proposal inbox. The raw record is
icecat_raw/<product_key>.json, else the one saved before B3 under the EAN.
"""
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).absolute().parent
RAW = HERE / "icecat_raw"
sys.path.insert(0, str(HERE))
import research_identity as ri  # noqa: E402
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
COLOUR_BRANDS = {"logitech", "garmin", "dell", "alienware"}
ALIAS = {"wd": "westerndigital", "wdblack": "westerndigital", "logitechg": "logitech", "alienware": "dell",
         "khadlajperfumes": "khadlaj", "patriotmemory": "patriot", "wellaprofessionals": "wella", "sandisk": "sandisk",
         "hugoboss": "boss", "hp": "hp", "hpinc": "hp", "hewlettpackard": "hp"}

# Canonical brands (page gate D07, founder merge 2026-11-26): aliases are never written to a page.
CANON_BRAND = {"wd": "Western Digital", "wd_black": "Western Digital", "wd_black (sandisk)": "Western Digital",
               "instax": "Fujifilm", "logitech g": "Logitech", "asus rog": "ASUS", "asus tuf gaming": "ASUS",
               "patriot": "Patriot Memory", "startech": "StarTech.com"}


def canon_brand(b: str) -> str:
    return CANON_BRAND.get((b or "").strip().lower(), b)


def bkey(b: str) -> str:
    k = re.sub(r"[^a-z0-9]", "", (b or "").lower())
    return ALIAS.get(k, k)


def pkey(p: str) -> str:
    return re.sub(r"[^a-z0-9]", "", re.split(r"[#/ ]", (p or "").strip())[0].lower())


def g13(g: str) -> str:
    """13-digit comparison form. A GTIN-14 whose indicator digit is not 0 keeps all 14 digits (2026-11-29, Codex
    stash_guard r6 P1: cutting it made 15012345678900 and 25012345678900 the same product in both converters); more
    than 14 digits is not a GTIN and gives ''. Same rule as stash_guard._g13."""
    d = re.sub(r"\D", "", str(g))
    if not d or len(d) > 14:
        return ""
    if len(d) == 14 and d[0] != "0":
        return d
    return d.zfill(13)[-13:]


def strip_html(t: str) -> str:
    t = re.sub(r"(?i)<br\s*/?>|</p>|</li>", ". ", t or "")
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"(\.\s*){2,}", ". ", t)


def sentences(t: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", t) if len(s.strip()) > 20]


def feat_rows(data: dict) -> list[dict]:
    groups = []
    for g in data.get("FeaturesGroups") or []:
        name = ((g.get("FeatureGroup") or {}).get("Name") or {}).get("Value") or "Specifications"
        rows = []
        for f in g.get("Features") or []:
            n = ((f.get("Feature") or {}).get("Name") or {}).get("Value")
            v = f.get("PresentationValue") or f.get("Value")
            if not n or v in (None, "") or re.search(r"(?i)footnote|disclaimer", n):
                continue
            v = {"Y": "Yes", "N": "No"}.get(v, v)
            rows.append({"name": n, "value": re.sub(r"\s+", " ", str(v)).strip()})
        if rows:
            groups.append({"group": name, "specs": rows})
    return groups


def convert(sel: dict, payload: dict) -> tuple[dict | None, str]:
    data = payload["data"]
    gi = data["GeneralInfo"]
    ean = sel["ean"]
    gtins = {g13(x) for x in (gi.get("GTIN") or [])} | {g13(x.get("GTIN")) for x in (gi.get("GTINs") or []) if isinstance(x, dict)}
    asked = {g13(ean)} | {g13(x) for x in sel.get("gtins") or []}
    gtins, asked = gtins - {""}, asked - {""}   # Codex r7 P1: an invalid barcode ('') never proves identity
    if not gtins & asked:
        return None, "Icecat does not list this EAN"
    brand = gi.get("Brand") or ""
    brand = {"DELL": "Dell", "SAMSUNG": "Samsung", "LENOVO": "Lenovo"}.get(brand, brand)
    display_brand = canon_brand(brand)
    if bkey(brand) != bkey(sel.get("brand")) and not bkey(brand).startswith(bkey(sel.get("brand"))[:5]):
        return None, f"brand mismatch: Icecat {brand} vs supplier {sel.get('brand')}"
    part = gi.get("BrandPartCode") or ""
    smpn = sel.get("itscope_mpn") or ""
    if bkey(brand) in COLOUR_BRANDS and smpn and pkey(smpn) != pkey(part):
        return None, f"part mismatch: Icecat {part} vs supplier {smpn}"
    desc = gi.get("Description") or {}
    brand_url = desc.get("URL") if str(desc.get("URL") or "").startswith("https://") else ""
    if brand_url and "icecat" in (urlparse(brand_url).hostname or ""):
        brand_url = ""
    src = (f"https://icecat.biz/en/p/{re.sub(r'[^a-z0-9]+', '-', brand.lower())}/{re.sub(r'[^a-z0-9]+', '-', part.lower())}/"
           f"product-{gi.get('IcecatId')}.html") if gi.get("IcecatId") and part else ""
    url = brand_url or src or "https://icecat.biz/"
    imgs = []
    for g in data.get("Gallery") or []:
        w, h = int(g.get("PicWidth") or 0), int(g.get("PicHeight") or 0)
        if g.get("Pic") and not (w and h):   # rebuilt from a cache without sizes: measure (once per URL, cached)
            from rainforest_to_research import img_size  # noqa: PLC0415
            w, h = img_size(g["Pic"])
        if min(w, h) >= 500 and g.get("Pic"):
            imgs.append({"url": g["Pic"], "alt": "", "source_page": src})
    if not imgs:
        return None, "no Icecat photo of 500 px or more"
    pname = gi.get("ProductName") or part
    base = pname if pname.lower().startswith(brand.lower()) else f"{brand} {pname}"
    lpn = (desc.get("LongProductName") or "").strip()
    gen = ((gi.get("TitleInfo") or {}).get("GeneratedIntTitle") or "").strip()
    if lpn and len(lpn) <= 70 and lpn.lower() not in base.lower():
        if pkey(pname) and pkey(pname) in pkey(lpn):
            title = lpn if lpn.lower().startswith(brand.lower()) else f"{brand} {lpn}"
        else:
            title = f"{base} {lpn}"
    elif gen:
        title = gen
    else:
        title = re.sub(r"\s*\d+\s*pc\(s\)", "", gi.get("Title") or base).strip()
    if len(title) > 80 and ", " in title[25:]:
        title = title[:25] + title[25:].split(", ")[0]
    for i in imgs:
        i["alt"] = title
    specs = feat_rows(data)
    flat = {r["name"].lower(): r["value"] for g in specs for r in g["specs"]}
    ld = strip_html(desc.get("LongDesc") or "")
    sents = sentences(ld)
    description = " ".join(sents[:4])[:900] or strip_html(((gi.get("SummaryDescription") or {}).get("LongSummaryDescription")) or "")
    rtb = [r for r in data.get("ReasonsToBuy") or [] if r.get("Value")]
    bullets = [v for v in ((gi.get("BulletPoints") or {}).get("Values") or []) if v]
    if len(bullets) < 4:
        bullets += [strip_html(r.get("Title") or "") for r in rtb if r.get("Title")]
    if len(bullets) < 4:
        bullets += [v for v in ((gi.get("GeneratedBulletPoints") or {}).get("Values") or []) if v]
    seen, bl = set(), []
    for b in bullets:
        b = strip_html(b).rstrip(".")
        if b and b.lower() not in seen and len(b) < 160:
            seen.add(b.lower())
            bl.append(b)
    box = []
    for g in specs:
        for r in g["specs"]:
            n = r["name"]
            if re.search(r"(?i)\bincluded\b", n) and r["value"] not in ("No", "N"):
                item = re.sub(r"(?i)\s*included\s*", "", n).strip()
                box.append(item if r["value"] == "Yes" else f"{item}: {r['value']}")
    docs = [{"label": f"{brand} product page", "href": brand_url, "meta": "Web page"}] if brand_url else []
    for k, lab in (("ManualPDFURL", "User manual"), ("LeafletPDFURL", "Product leaflet")):
        u = desc.get(k)
        if str(u or "").startswith("https://") and "rest/product-pdf" not in u:
            docs.append({"label": lab, "href": u, "meta": "PDF"})
    for m in data.get("Multimedia") or []:
        u = m.get("URL") or ""
        if m.get("ContentType") == "application/pdf" and u.startswith("https://") and "rest/product-pdf" not in u \
                and u not in {d["href"] for d in docs}:
            docs.append({"label": m.get("Description") or "Document", "href": u, "meta": "PDF"})
    faq = []
    for key, q, fmt in (("product colour", "What colour is it?", "The colour is {}."),
                        ("compatibility", "Which products is it compatible with?", "It is compatible with {}."),
                        ("connectivity technology", "How does it connect?", "Connectivity: {}."),
                        ("interface", "Which interface does it use?", "Interface: {}."),
                        ("windows operating systems supported", "Which Windows versions are supported?", "Supported Windows versions: {}."),
                        ("mac operating systems supported", "Which macOS versions are supported?", "Supported macOS versions: {}."),
                        ("warranty period", "What warranty does it have?", "The manufacturer warranty period is {}."),
                        ("product type", "What type of product is it?", "It is a {}.")):
        v = flat.get(key)
        if v and v not in ("Yes", "No") and len(faq) < 6:
            faq.append({"q": q, "a": fmt.format(v)})
    if box and len(faq) < 6:
        faq.append({"q": "What is in the box?", "a": "; ".join(box) + "."})
    if display_brand != brand and title.startswith(brand + " "):
        title = display_brand + title[len(brand):]
    man = {"ean": ean, "mpn": part, "title": title, "brand": display_brand,
           "category": (((gi.get("Category") or {}).get("Name") or {}).get("Value")) or "",
           "identity": {"confirmed": True, "how": f"Icecat manufacturer product feed lists EAN {ean} for {brand}" + (f" part {part}" if part else "")
                        + (f" (supplier part {smpn})" if smpn else ""), "variant": title},
           "source_urls": [u for u in (src, brand_url) if u] or ["https://icecat.biz/"], "fetched_utc": NOW, "bullets": bl[:7],
           "description": description, "specs": specs, "box": box, "documents": docs, "images": imgs[:8], "videos": [],
           "faq": faq, "gaps": ([] if brand_url else ["no brand product page URL in the Icecat record"])
           + ([f"rebuilt from local {payload['_rebuilt_from']}: no part number, category or spec group names"]
              if payload.get("_rebuilt_from") else []),
           "source": "icecat", "rebuilt_from": payload.get("_rebuilt_from")}

    def facts(pat):
        return [{"field": r["name"].lower().replace(" ", "_")[:40], "value": r["value"], "url": url}
                for g in specs for r in g["specs"] if re.search(pat, r["name"], re.I) and r["value"] not in ("No",)]
    m360 = {"ean": ean, "mpn": part, "checked_utc": NOW[:10], "facts": {
        "warranty": facts(r"warranty"),
        "support": [{"field": "support_page", "value": f"{brand} product page", "url": brand_url}] if brand_url else [],
        "security_support": [],
        "compliance": facts(r"certificat|compliance|standards|energy efficiency|RoHS|WEEE"),
        "sustainability": facts(r"sustainab|recycl|packaging"),
        "lifecycle": [{"field": "eol", "value": gi["EndOfLifeDate"], "url": url}] if gi.get("EndOfLifeDate") else []}}
    reasons = [{"text": f"{strip_html(r.get('Title') or '')}: {strip_html(r['Value'])}".strip(": "), "url": url} for r in rtb][:6]
    if len(reasons) < 3:
        reasons += [{"text": s, "url": url} for s in sents[4:10]][: 6 - len(reasons)]
    if not reasons:   # no Reasons-to-buy and a short description: the bullets are the feature statements
        reasons = [{"text": b.rstrip(".") + ".", "url": url} for b in bl[:6] if len(b) >= 20]
    gap = {"ean": ean, "checked_utc": NOW, "reasons": reasons,
           "box_contents": [{"text": b, "url": url} for b in box], "accessories": [],
           "sustainability": [{"label": f["field"].replace("_", " ").capitalize(), "value": f["value"], "url": f["url"]}
                              for f in m360["facts"]["sustainability"]],
           "videos": [], "searched": {"identity": [src or url]}, "notes": "Icecat manufacturer product feed"}
    return {"manufacturer": man, "m360_facts": m360, "gapfill": gap}, "ok"


def main(resolver=None) -> int:
    batch, sel_path = Path(sys.argv[1]), Path(sys.argv[2])
    sel = json.loads(sel_path.read_text(encoding="utf-8"))
    ok, held = 0, {}
    resolved, upi_held = ri.split(sel, resolver)
    for h in upi_held:
        held[h["ean"]] = f"upi: {h['status']}"
    for r, key in resolved:
        f = ri.saved(RAW, r, key)
        if f is None:
            held[r["ean"]] = "not fetched"
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("hit"):
            held[r["ean"]] = "not in Icecat"
            continue
        out, why = convert(r, d["payload"])
        if not out:
            held[r["ean"]] = why
            continue
        for sub, body in out.items():
            p = batch / "research_raw" / sub
            p.mkdir(parents=True, exist_ok=True)
            ri.keyed(p, key).write_text(json.dumps(ri.stamped(body, key, r["upi"]), ensure_ascii=False, indent=1), encoding="utf-8")
        ok += 1
    (batch / "ops").mkdir(parents=True, exist_ok=True)
    (batch / "ops" / "icecat_held.json").write_text(json.dumps(held, indent=1), encoding="utf-8")
    receipt = ri.hold(upi_held, batch / "ops" / "upi_held_icecat.json", "icecat-research")
    print(json.dumps({"written": ok, "held": len(held), **receipt}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
