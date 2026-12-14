"""Data prep for a T0-T2 Media360 batch (outside the repo; writes only data files in the batch folder).

    python -X utf8 make_batch_data.py <batch folder>

Reads <batch>/manufacturer/<ean>.json (cleaned), <batch>/categories.json {ean: [store category id, ...]} and the store
barcode matches in store_match.json. Writes <batch>/batch.json and <batch>/gapfill/products.json. A product already on
the store is updated under its store SKU (create=false); a new one is created enquiry-only under the brand part number,
else its EAN. Stops on any product without a category.

UPI B3 (30 Nov 2026): research files are named by the UPI product_key (<batch>/manufacturer/<product_key>.json, from
research_raw/manufacturer/<product_key>.json) and carry product_key; the EAN is read from the payload, never from the file
name. Each batch.json product carries product_key next to its EAN. The SKU fallback stays the EAN: product_key is
internal and is never a store SKU. Every batch.json product carries its UPI, read from the research file;
a product whose research file has none (including every pre-B3 file) is left out and listed in held_for_upi.json.
"""
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).absolute().parent
NOTE = re.compile(r"(?i)\b(per the|as stated|according to|listed (on|in)|source|retailer|amazon)\b")


def identity(batch: pathlib.Path, key: str, cleaned: dict) -> tuple[str, object, str | None]:
    """(EAN, product_key or None, UPI or None) for one product, from its RESEARCH file (research_raw/manufacturer/<key>.json), never from
    the cleaned copy alone: a B3 research file must be named by its own product_key and carry an EAN, and the cleaned copy
    must not disagree. A pre-B3 research file (no product_key) is named by its EAN. A product_key never stands in for an
    EAN or a SKU (it is internal)."""
    raw = json.loads((batch / "research_raw" / "manufacturer" / f"{key}.json").read_text(encoding="utf-8"))
    pk = raw.get("product_key")
    if pk is None:   # pre-B3: accepted only when the file is named by the EAN its own payload carries (Codex B3 r2 P1)
        if cleaned.get("product_key") is not None or str(raw.get("ean") or "").strip() != key:
            raise SystemExit(f"ABORT: research_raw/manufacturer/{key}.json carries neither a product_key nor its own EAN "
                             "as the file name; nothing written")
        return key, None, None
    ean = str(raw.get("ean") or "").strip()
    if str(pk) != key or not ean:
        raise SystemExit(f"ABORT: research_raw/manufacturer/{key}.json is not a B3 file named by its product_key with an "
                         "EAN; nothing written")
    if cleaned.get("product_key", pk) != pk or str(cleaned.get("ean") or ean).strip() != ean:
        raise SystemExit(f"ABORT: manufacturer/{key}.json disagrees with its research file; nothing written")
    return ean, pk, raw.get("upi") or None


def main() -> int:
    batch = pathlib.Path(sys.argv[1]).absolute()
    cats = json.loads((batch / "categories.json").read_text(encoding="utf-8"))
    hits = json.loads((HERE / "store_match.json").read_text(encoding="utf-8"))
    on_store = {}
    for h in hits["hits"]:
        on_store.setdefault(str(h["gtin14"])[-13:], h["id"])
    sku_of = {p["id"]: p["sku"] for p in hits["products"]}
    keys = sorted(p.stem for p in (batch / "research_raw" / "manufacturer").glob("*.json"))
    products, names, missing_cat, missing_upi = [], set(), [], []
    for key in keys:
        m = json.loads((batch / "manufacturer" / f"{key}.json").read_text(encoding="utf-8"))
        if not cats.get(key):
            missing_cat.append(key)
            continue
        ean, pk, upi = identity(batch, key, m)
        if not upi:
            missing_upi.append(key)
            continue
        mpn = str(m.get("mpn") or "").strip()
        title = str(m["title"]).strip()
        if mpn and mpn.lower() not in title.lower():
            title = f"{title} ({mpn})"
        sid = on_store.get(ean)
        sku = sku_of.get(sid) if sid else (mpn or ean)
        spec_names = [s["name"] for g in m.get("specs") or [] for s in g.get("specs") or g.get("rows") or [] if s.get("name")]
        names |= {n for n in spec_names if not NOTE.search(n)}
        facts = []
        for n in spec_names:
            if n.lower() not in facts:
                facts.append(n.lower())
        products.append({
            "upi": upi, "ean": ean, "product_key": pk, "sku": sku, "title": title, "brand": m["brand"],
            "category_ids": cats[key], "facts": facts[:5],
            "similar": [], "create": sid is None, "max_videos": 1, "skip_documents": [],
            "seo": {"title": f"{title} | Envision Connect",
                    "description": f"{title}: manufacturer specifications, documents and trade supply for UK businesses from Envision Connect."},
        })
    if missing_cat:   # assign_cats.py held these (no confident category): leave them out, never guess (2026-11-26)
        (batch / "held_for_category.json").write_text(json.dumps(missing_cat, indent=1), encoding="utf-8")
    if missing_upi:
        (batch / "held_for_upi.json").write_text(json.dumps(missing_upi, indent=1), encoding="utf-8")
    if not products:
        raise SystemExit(f"ABORT: every product held (category {missing_cat}, no UPI {missing_upi}); nothing written")
    (batch / "batch.json").write_text(json.dumps({"reviewed_spec_names": sorted(names), "products": products},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
    gap = [{"upi": p["upi"], "ean": p["ean"], "sku": p["sku"], "brand": p["brand"],
            "missing": ["reasons", "box_contents", "videos", "accessories", "sustainability"]} for p in products]
    (batch / "gapfill").mkdir(exist_ok=True)
    (batch / "gapfill" / "products.json").write_text(json.dumps(gap, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"products": len(products), "updates": sum(not p["create"] for p in products), "spec_names": len(names),
                      "held_for_category": missing_cat, "held_for_upi": missing_upi}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
