"""Build the Media-360 page data for a batch of Envision products (founder 2026-11-07: "build all 16 product pages
according to this structure", the structure being reports/envision_bestseller_b2b/20261106/product_page_structure.html).

Per product it writes <out>/<ean>.json with two blocks that m360_meta_worker.php stores as post meta:
  ff_m360           public sections (variants, accessories, compliance, sustainability, warranty, security, licence),
                    each row a manufacturer-published fact with its URL, every string through the build_pdp_v2 gates.
  _t2x_m360_staff   the staff-only panel: all 302 Media-360 contract fields (value or the reason there is none, source,
                    tier, the page section that shows it), research facts held back from buyers with the reason,
                    and marketplace listing facts (seller-entered, unverified).

Inputs: <batch>/m360_facts/<ean>.json (manufacturer research), <internal>/<ean>.json (media360_internal payloads,
302 fields), <live>/<ean>_rainforest.json (marketplace pull) and the page-structure section map (build_structure.py).
No network, no database.

  python -X utf8 publish/build_m360_sections.py --batch reports/envision_bestseller_b2b/20261106 \
      --internal E:/archive/envision_bestseller_b2b_20261106/internal_360 --live E:/archive/envision_bestseller_b2b_20261106/live \
      --structure reports/envision_bestseller_b2b/20261107_m360_build/inputs/build_structure.py --out <dir>
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

VALUE_MAX = 300
DIM = {
    "D1": "Identity", "D2": "Classification", "D3": "Physical and technical", "D4": "Variants and compatibility",
    "D5": "Content and media", "D6": "Market lens", "D7": "Price and commercial", "D8": "Availability and logistics",
    "D9": "Search and discovery", "D10": "Reviews and Q&A", "D11": "Trust and regulation", "D12": "Sustainability",
    "D13": "Service and support", "D14": "Brand", "D15": "Commercial performance", "D16": "Channels and data governance",
    "D17": "Accessibility", "D18": "Security", "D19": "B2B trade", "D20": "Pre-contract information",
    "D21": "Price and review practice", "D22": "Provenance and authenticity", "D23": "Software and licences",
    "D24": "Trade units and logistics", "D25": "Producer registrations", "D26": "Payment and credit",
    "D27": "Demand and trend signals",
}
SECTION_NAME = {
    "title": "Title block", "crumb": "Breadcrumb", "gallery": "Gallery", "glance": "At a glance", "about": "About this item",
    "buy": "Buy box", "maker": "In the maker's words", "desc": "Description", "video": "Video", "specs": "Product information",
    "variants": "Versions and variants", "box": "In the box", "acc": "Accessories and spares", "docs": "Documents",
    "comply": "Safety and compliance", "green": "Sustainability and repair", "care": "Warranty, returns and support",
    "secure": "Security and support life", "digital": "Licence and delivery", "trust": "How we rank and review",
    "faq": "Questions and answers", "reviews": "Customer reviews (off)", "similar": "Similar products",
    "machine": "Search-engine and accessibility layer",
}
# Research fact category -> public block in ff_m360.
CATEGORY_BLOCK = {"warranty": "warranty", "support": "warranty", "security_support": "security", "lifecycle": "security",
                  "compliance": "compliance", "sustainability": "sustainability"}
LABELS = {
    "length": "Warranty length", "length_webstore": "Warranty, direct from the manufacturer",
    "length_reseller": "Warranty, through a reseller", "condition": "Warranty condition", "region": "Where the warranty applies",
    "registration": "Registration", "claim_route": "How to claim", "proof_of_purchase": "Proof of purchase",
    "rma_address": "Returns address", "extension": "Extended cover", "eol_rule": "After end of life", "support_page": "Support page",
    "firmware": "Firmware", "firmware_download": "Firmware and software", "contact": "Technical support",
    "tech_specs": "Technical specification", "installation_guide": "Installation guide", "help_centre": "Help centre",
    "product_page": "Product page", "psti_statement": "UK security statement (PSTI)", "support_period_rule": "Security support period",
    "default_password": "Default passwords", "vulnerability_disclosure": "Report a vulnerability",
    "security_advisories": "Security advisories", "recent_advisory": "Recent security fix", "update_policy": "Update policy",
    "cybersecurity_standard": "Cybersecurity standard", "certifications": "Certifications", "eu_doc": "EU declaration of conformity",
    "uk_doc": "UK declaration of conformity", "notified_body": "Notified body", "manufacturer": "Manufacturer",
    "weee_reach": "WEEE and REACH", "regulatory_contact": "Regulatory contact", "rohs": "RoHS", "voltage": "Operating voltage",
    "power": "Power", "energy": "Energy use", "ecodesign": "Ecodesign", "status": "Product status", "brand_exit": "Brand status",
    "shipments_end": "Supply", "warranty_continuity": "Warranty service", "launch": "Launch date",
    "boxed_vs_tray": "Boxed and tray parts",
    "ce": "CE marking",
    "cooler_warranty": "Cooler warranty",
    "data_recovery": "Data recovery service",
    "data_sheet": "Data sheet",
    "datasheet_date": "Data sheet date",
    "datasheet_release": "Data sheet date",
    "device_management": "Device management",
    "device_security": "Device security",
    "doc_scope": "Declarations of conformity",
    "documents": "Documents",
    "drivers": "Drivers and downloads",
    "eea_minimum": "Minimum cover in the EEA",
    "emea_entity": "EU entity",
    "eu_contact": "EU contact",
    "eu_doc_v1": "EU declaration (version 1)",
    "eu_doc_v3": "EU declaration (version 3)",
    "firmware_tools": "Firmware tools",
    "issuer": "Warranty issuer",
    "launch_date": "Launch date",
    "manufacturer_v1_doc": "Manufacturer (version 1 declaration)",
    "manufacturer_v3_doc": "Manufacturer (version 3 declaration)",
    "no_proof": "Without proof of purchase",
    "ordering_compliance": "Ordering and compliance",
    "overclocking": "Overclocking",
    "packaging": "Packaging",
    "product_manual": "Product manual",
    "psti_manufacturer": "Manufacturer (PSTI statement)",
    "reach": "REACH",
    "reach_weee": "REACH and WEEE",
    "recycled_plastic": "Recycled plastic",
    "region_pdf": "Regional limits (warranty document)",
    "region_uk_page": "Regional limits (UK page)",
    "regulatory_model": "Regulatory model number",
    "replacement_cover": "Replacement cover",
    "reseller": "Reseller purchases",
    "rma": "Returns authorisation",
    "serial_lookup": "Warranty lookup",
    "spec_code": "Spec code",
    "specifications": "Specification page",
    "start": "Warranty start",
    "statements_location": "UK security statements",
    "terms": "Warranty terms",
    "trade": "Export classification",
    "uk_contact": "UK contact",
    "uk_page": "UK warranty page",
    "vintage_legacy": "Legacy status",
    "vmin_extension": "Extended warranty (Vmin Shift)",
    "warranty_check": "Warranty check",
    "warranty_guide": "Warranty guide",
}
# Facts held back from buyers, with the reason (the research agent's own doubts, 2026-11-07).
HOLD = {
    ("6935364084233", "security_support", "support_end_v1"): "PDF table read two ways; hardware version of this EAN unknown",
    ("6935364084233", "security_support", "support_end_v2"): "PDF table read two ways; hardware version of this EAN unknown",
    ("6935364084233", "security_support", "support_end_v3"): "PDF table read two ways; hardware version of this EAN unknown",
    ("6935364084233", "warranty", "length"): "inferred from page structure; the table never names the OC200",
    ("6935364084233", "warranty", "condition"): "belongs to the lifetime warranty not confirmed for this model",
    ("6935364084233", "warranty", "eol_rule"): "belongs to the lifetime warranty not confirmed for this model",
    ("6935364084233", "lifecycle", "capacity"): "a specification, not a lifecycle fact",
    ("0097855170002", "compliance", "in_box"): "box contents, already shown in What's in the box",
    ("0097855170002", "sustainability", "carbon"): "carbon-neutral claims rest on offsetting; EU 2024/825 bars them from 27 Sep 2026",
    ("5032037279178", "lifecycle", "documentation_change"): "internal document notice, not useful to a buyer",
    ("0730143314930", "warranty", "wof_note"): "concerns FX-series parts only; would confuse buyers",
    ("0730143315289", "warranty", "wof_note"): "concerns FX-series parts only; would confuse buyers",
    ("0730143315555", "warranty", "wof_note"): "concerns FX-series parts only; would confuse buyers",
    ("0730143315609", "warranty", "wof_note"): "concerns FX-series parts only; would confuse buyers",
    ("0730143314190", "warranty", "wof_note"): "concerns FX-series parts only; would confuse buyers",
    ("0730143314190", "compliance", "tdp"): "a specification, already in Product information",
    ("0730143314190", "compliance", "thermal_solution"): "box contents, already in What’s in the box",
    ("0810010071156", "compliance", "power_supply"): "box contents, not a compliance fact",
    ("8719706009812", "lifecycle", "workload"): "a specification, already in Product information",
}
HOLD_ACCESSORIES = {"0810084693650", "0810010071156", "0817882028554", "0810084691090"}  # names paired to MPNs by shop price
AVAILABILITY = re.compile(r"available|in stock|store|no longer|listed as", re.I)
HOLD_FIELD_BY_EAN = {
    "8719706009812": (re.compile(r"address|entity|^eu_|^emea_|authori[sz]ed_rep|importer", re.I), "EU address from a February 2020 guide; may be out of date"),
    "5032037279178": (re.compile(r"address|contact|^eu_|^uk_", re.I), "contact address from a change notice without a company name"),
    "0097855170002": (re.compile(r"security|update|support_period|policy|psti", re.I), "company-wide consumer policy that does not name Tap IP"),
}
# A manufacturer fact row is structured data with its source linked beside it, so the sentence-level number binder
# (built for marketing copy, where an unbound number may be a price) refuses dates, street numbers and warranty terms.
# These rows pass on the concept gate (money, rating, rank, urgency, social proof) plus a currency check instead.
CURRENCY = re.compile(r"[£$€¥]|\b(?:GBP|EUR|USD)\b|\b(?:price[sd]?|costs?|cheap\w*|discount\w*|save|saving|free of charge)\b", re.I)
# Our own wording where the gate's collocation rules misread a neutral phrase ("bought in" reads as social proof).
# The rewording keeps the purchase-time qualifier (Codex A01): "in original sealed packaging" alone reads as a
# condition on the product today. Checked against the live gate on 2026-11-08 ("purchased in" is refused).
REWORD = {"Covers product bought in original sealed packaging": "Covers products that were in original sealed packaging when purchased"}
STORE_TERMS_REASON = "store terms in this record belong to fairfields.shop; Envision's own terms show in Warranty, returns and support"


def load_sections(structure: pathlib.Path) -> dict:
    """The S table (section -> sub-dimension prefixes) from the page-structure generator."""
    src = structure.read_text(encoding="utf-8")
    scope: dict = {}
    exec(src[src.index("S = {"):src.index("ORDER_BELOW")], scope)  # noqa: S102 - our own generator file, a literal dict
    return scope["S"]


def place_of(row: dict, sections: dict) -> str:
    if row["dmcc_tier"] == "D":
        return "Staff only: never public"
    if row["dmcc_tier"] == "C" or row["dimension"] == "D27":
        return "Staff only"
    hits = [k for k, v in sections.items() if any(row["sub_dimension"].startswith(p) for p in v[3])]
    return SECTION_NAME.get(hits[0], hits[0]) if hits else "Unplaced"


def short(value) -> str:
    if value in (None, "", [], {}):
        return ""
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= VALUE_MAX else text[: VALUE_MAX - 1] + "…"


def host(url: str) -> str:
    m = re.match(r"https://(?:www\.)?([^/]+)", url or "")
    return m.group(1) if m else ""


def hold_reason(ean: str, cat: str, fact: dict) -> str:
    field = str(fact.get("field", ""))
    if (ean, cat, field) in HOLD:
        return HOLD[(ean, cat, field)]
    if field == "thermal_solution":
        return "box contents, already in What’s in the box"
    if cat == "accessories" and ean in HOLD_ACCESSORIES:
        return "accessory names were paired to part numbers by matching shop prices"
    if cat == "lifecycle" and AVAILABILITY.search(str(fact.get("value", ""))):
        return "availability or shop listing, not a manufacturer product fact"
    rule = HOLD_FIELD_BY_EAN.get(ean)
    if rule and cat in ("compliance", "security_support", "lifecycle") and rule[0].search(field):
        return rule[1]
    if not str(fact.get("url", "")).startswith("https://"):
        return "no https source"
    return ""


def fact_text(text: str, gates) -> str:
    """The fact as written if it passes the concept gate and names no money; else what the full scrub keeps."""
    text = REWORD.get(text.strip(), text.strip())
    if text and gates.is_clean(text) and not CURRENCY.search(text):
        return text
    return gates.scrub_text(text).strip()


def public_blocks(ean: str, facts: dict, gates, dropped: list, held: list) -> dict:
    blocks: dict = {k: [] for k in ("variants", "accessories", "compliance", "sustainability", "warranty", "security", "licence")}
    for cat, rows in (facts.get("facts") or {}).items():
        for fact in rows or []:
            why = hold_reason(ean, cat, fact)
            if why:
                held.append({"category": cat, "fact": fact, "why": why})
                continue
            if cat in ("variants", "accessories"):
                key = "attribute" if cat == "variants" else "name"
                text = fact_text(str(fact.get(key, "")), gates)
                mpn = re.sub(r"\s+", " ", str(fact.get("mpn", "")).strip())
                if not text or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+._/ -]{1,39}", mpn):
                    dropped.append({"category": cat, "fact": fact, "why": "gate emptied the text or the part number is malformed"})
                    continue
                row = {"mpn": mpn, key: text, "url": fact.get("url", "")}
                if fact.get("ean"):
                    row["ean"] = str(fact["ean"])
                blocks[cat].append(row)
                continue
            block = CATEGORY_BLOCK.get(cat)
            if not block:
                continue
            field = str(fact.get("field", ""))
            label = LABELS.get(field) or field.replace("_", " ").strip().capitalize()
            value = fact_text(str(fact.get("value", "")), gates)
            if not value or not gates.is_clean(label):
                dropped.append({"category": cat, "fact": fact, "why": "gate removed the value"})
                continue
            blocks[block].append({"label": label, "value": value, "source": host(fact.get("url", "")), "url": fact.get("url", "")})
    return {k: v for k, v in blocks.items() if v}


def staff_block(internal: dict, sections: dict, held: list, market: list) -> dict:
    dims: dict = {}
    with_value = 0
    for r in internal.get("fields") or []:
        value = short(r.get("value"))
        reason = r.get("null_reason") or ""
        if r.get("source") == "master_product" and isinstance(r.get("value"), dict) and r["value"].get("cite"):
            value, reason = "", STORE_TERMS_REASON
        with_value += 1 if value else 0
        dims.setdefault(r["dimension"], []).append({
            "el": r["data_element"], "sub": r["sub_dimension"], "value": value, "reason": reason,
            "source": r.get("source") or "", "tier": r["dmcc_tier"], "place": place_of(r, sections),
        })
    out = [{"dim": d, "name": f"{d} {DIM.get(d, '')}".strip(), "rows": dims[d]} for d in sorted(dims, key=lambda x: int(x[1:]))]
    if held:
        out.append({"dim": "HELD", "name": "Manufacturer facts held back from buyers", "rows": [
            {"el": f"{h['category']}: {h['fact'].get('field') or h['fact'].get('mpn', '')}", "sub": h["fact"].get("url", ""),
             "value": short(h["fact"].get("value") or h["fact"].get("name") or h["fact"].get("attribute")), "reason": "",
             "source": "held: " + h["why"], "tier": "", "place": "Staff only"} for h in held]})
    return {"read_utc": str(internal.get("_read_utc", "")), "dims": out, "marketplace": market,
            "counts": {"fields": sum(len(v) for v in dims.values()), "with_value": with_value, "held_back": len(held)}}


MARKET_KEEP = re.compile(r"warrant|origin|manufacturer|material|batter|first available|model", re.I)


def marketplace_facts(path: pathlib.Path) -> list:
    if not path.exists():
        return []
    seen: set = set()
    out: list = []

    def walk(o) -> None:
        if isinstance(o, dict):
            if isinstance(o.get("name"), str) and "value" in o and MARKET_KEEP.search(o["name"]):
                key = (o["name"].strip().lstrip("\u200e"), short(o["value"]).lstrip("\u200e"))
                if key not in seen:
                    seen.add(key)
                    out.append({"label": key[0], "value": key[1], "source": "Rainforest (Amazon listing, seller-entered, unverified)"})
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(json.loads(path.read_text(encoding="utf-8")))
    return out[:40]


def research_path(batch: pathlib.Path, sub: str, item: dict, required: bool = False) -> pathlib.Path:
    """<batch>/<sub>/<product_key>.json for a UPI-B3 batch (batch.json carries product_key), else the pre-B3 <ean>.json.
    A B3 item never falls back to an EAN-named file; a required B3 file that is missing stops the build."""
    key = item.get("product_key")
    path = batch / sub / f"{key if key else item['ean']}.json"
    if key and required and not path.exists():
        raise SystemExit(f"ABORT: {sub}/{key}.json (product_key of {item['ean']}) is missing; nothing built")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    for name in ("--batch", "--internal", "--live", "--structure", "--out"):
        ap.add_argument(name, required=True, type=pathlib.Path)
    a = ap.parse_args()
    import build_pdp_v2 as gates  # noqa: PLC0415 - heavy module

    sections = load_sections(a.structure)
    spec = json.loads((a.batch / "batch.json").read_text(encoding="utf-8"))
    a.out.mkdir(parents=True, exist_ok=True)
    report = []
    for item in spec["products"]:
        ean = item["ean"]
        facts_path = research_path(a.batch, "m360_facts", item)
        facts = json.loads(facts_path.read_text(encoding="utf-8")) if facts_path.exists() else {}
        internal = json.loads((a.internal / f"{ean}.json").read_text(encoding="utf-8"))
        dropped: list = []
        held: list = []
        public = public_blocks(ean, facts, gates, dropped, held)
        counts = {k: len(v) for k, v in public.items()}
        public.update(v=1, checked_utc=facts.get("checked_utc", ""))
        staff = staff_block(internal, sections, held, marketplace_facts(a.live / f"{ean}_rainforest.json"))
        doc = {"ean": ean, "sku": item["sku"], "ff_m360": public, "_t2x_m360_staff": staff, "dropped": dropped}
        (a.out / f"{ean}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        report.append({"ean": ean, "sku": item["sku"], **counts, "held": len(held), "dropped": len(dropped),
                       "staff_fields": staff["counts"]["fields"], "staff_with_value": staff["counts"]["with_value"],
                       "market": len(staff["marketplace"])})
    stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    (a.out / "_report.json").write_text(json.dumps({"built_utc": stamp, "products": report}, indent=1), encoding="utf-8")
    for r in report:
        print(json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
