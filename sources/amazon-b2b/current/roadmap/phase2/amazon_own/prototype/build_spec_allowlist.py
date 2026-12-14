"""Build the CATALOGUE-WIDE spec-name allowlist (founder directive 2026-09-22).

The gate publishes a spec row only when its NAME is on a reviewed list. That list was built
from four printers, so any other category would have rendered nothing. This walks every
product in the Icecat cache, classifies every distinct row name, and writes three files:

  spec_name_allowlist.json   names cleared to publish
  spec_name_review.json      names held back, each with why and an example value
  spec_name_audit.csv        every name, its frequency, its verdict - the reviewable record

Classification is deliberately suspicious. A name is HELD when it carries commerce,
rating, ranking, stock, seller or marketplace vocabulary, when it looks like an internal
identifier, or when it is too rare to have been seen in practice. Everything held is
listed rather than silently dropped, so extending the list is a review decision, not an
accident.

Usage:  python -X utf8 build_spec_allowlist.py [--min-products 2] [--write]
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import pathlib
import re
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CACHE = ROOT / "reports" / "roadmap" / "phase2" / "icecat_rich_cache.sqlite"

# Vocabulary that must never name a published row. These are CONCEPTS, not phrasings:
# price, rating, rank, popularity, stock, seller, marketplace placement, internal cost.
# Word boundaries everywhere: the first pass held "Operating temperature" (ope-RATING),
# "Feet colour" (FEE-t) and "Quick start guide" (STAR-t). Substring matching on concept
# words is the phrasing-blocklist mistake one level up.
HOLD_PATTERNS = [
    # "rate" is throughput in a spec sheet (refresh rate, data transfer rate, haze rate) and is
    # never how a price is named, so it is not commercial vocabulary here.
    (r"\bpric(?:e|es|ing|ed)\b|\bcosts?\b|\bmsrp\b|\brrp\b|\btariffs?\b|\bfees?\b|\bdiscounts?\b|"
     r"\bmargins?\b|\bmark-?ups?\b|\bwholesale\b|\bretail\b",
     "commercial: price or margin vocabulary"),
    # likewise "rating" is technical unless it is somebody's opinion: Energy Star, IP rating and
    # screen-curvature rating are facts; "customer rating" is not.
    (r"\b(?:customer|customers|user|users|buyer|buyers|owner|owners|shopper|seller|average|overall|star)\s+"
     r"(?:ratings?|scores?|reviews?|feedback)\b|\breviews?\b|\btestimonials?\b|\bfeedback\s+score\b|"
     r"\btrustpilot\b|\btrustscore\b|\bsatisfaction\b|\bpopularity\b|\bstars?\s+out\s+of\b",
     "social proof: rating, review or endorsement vocabulary"),
    (r"\branks?\b|\branking\b|\bbest[\s-]?sell\w*|\btop\s*\d+\b|\bsales\b|\bsold\b|"
     r"\bpurchas\w*|\bbought\b|\bunits?\s+per\b",
     "rank or sales-volume vocabulary"),
    (r"\bstock\b|\bin[\s-]stock\b|\blead\s*time\b|\bbackorder\w*|\bdispatch\w*|\bdelivery\s*time\b",
     "stock or dispatch: we confirm these on quotation, never from a feed"),
    (r"\bsellers?\b|\bvendors?\b|\bmerchants?\b|\bfulfil\w*|\bshipped\s+by\b|\bsold\s+by\b|"
     r"\bbuy\s?box\b|\bsponsored\b|\bpromotions?\b",
     "marketplace or seller placement vocabulary"),
    (r"^asin$|^sku$|^listing\b|^offer\b|^deal\b|^coupon\b|^voucher\b", "marketplace listing identifier"),
    (r"^_|^debug\b|^raw\b|^test$", "looks like an internal or scratch field"),
]
HOLD = [(re.compile(p, re.I), why) for p, why in HOLD_PATTERNS]

# Names we publish even though a HOLD pattern fires, because the word is used in its
# physical sense here. Each needs a reason; this list is short by design.
EXCEPTIONS = {
    "print margin bottom (min)": "margin = the unprinted edge of the page, not a commercial margin",
    "print margin left (min)": "margin = the unprinted edge of the page",
    "print margin right (min)": "margin = the unprinted edge of the page",
    "print margin top (min)": "margin = the unprinted edge of the page",
    "data transfer rate": "rate = throughput",
    "refresh rate": "rate = frequency",
    "frame rate": "rate = frequency",
    "sampling rate": "rate = frequency",
    "bit rate": "rate = throughput",
    "duty cycle": "cycle = workload, not commerce",
    "recommended duty cycle": "workload guidance from the manufacturer sheet",
    "recommended monthly page volume": "workload guidance from the manufacturer sheet",
    "recommended humidity operating range": "operating envelope",
    "recommended operating temperature range (t-t)": "operating envelope",
    "star rating (energy)": "an energy label, not a customer rating",
    "memory ranking": "DDR rank (single/dual), a memory organisation, not a position in a chart",
    "print margins (top, bottom, right, left)": "margins = the unprinted edges of the page",
    "dispatch unit": "a logistics COUNT (how many per case), not a delivery time",
    "master (outer) case dispatch unit": "a logistics count per outer case",
    "shipping (inner) case dispatch unit": "a logistics count per inner case",
    "pallet dispatch unit": "a logistics count per pallet",
    "stock pot": "cookware",
}


def feature_name(item: dict) -> str:
    f = item.get("Feature") or {}
    n = (f.get("Name") or {}) if isinstance(f, dict) else {}
    return str(n.get("Value") or item.get("Name") or "").strip()


def verdict(name: str) -> tuple[str, str]:
    key = name.strip().lower()
    if key in EXCEPTIONS:
        return "ALLOW", f"exception: {EXCEPTIONS[key]}"
    for rx, why in HOLD:
        if rx.search(key):
            return "HOLD", why
    if len(key) < 2 or len(key) > 90:
        return "HOLD", "implausible length for a specification name"
    if not re.search(r"[a-z]", key):
        return "HOLD", "no alphabetic content"
    return "ALLOW", "technical attribute"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-products", type=int, default=1,
                    help="a name must appear on at least this many products to be published")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    if not CACHE.exists():
        sys.exit(f"ABORT: cache not found: {CACHE}")
    con = sqlite3.connect(f"file:{CACHE.as_posix()}?mode=ro", uri=True)
    freq: collections.Counter = collections.Counter()
    example: dict[str, str] = {}
    groups: dict[str, collections.Counter] = {}
    products = 0
    for (sj,) in con.execute("SELECT specs_json FROM icecat_rich WHERE http_status=200 AND specs_json IS NOT NULL"):
        products += 1
        try:
            items = json.loads(sj)
        except (TypeError, ValueError):
            continue
        seen_here = set()
        for it in items:
            n = feature_name(it)
            if not n or n in seen_here:
                continue
            seen_here.add(n)
            freq[n] += 1
            example.setdefault(n, str(it.get("PresentationValue") or it.get("Value") or "")[:120])
            groups.setdefault(n, collections.Counter())[str(it.get("CategoryFeatureGroupID"))] += 1
    con.close()

    # The builder emits rows Icecat never named: identifiers it derives, the Rainforest
    # gap-fill labels and the variant rows. They are ours, reviewed, and must survive.
    BUILDER_OWN = ["EAN / GTIN-13", "Manufacturer part number", "Amazon ASIN", "Number of items",
                   "Sibling variants (localisation)", "Localisation (Icecat variant description)",
                   "Interface languages (Icecat variant feature)", "Compatible cartridges", "Compatible devices",
                   "Control method", "Suggested use", "Print media", "Scanner type", "Display", "Unit count",
                   "Spare parts availability (EU, as listed)"]
    allow, hold, rare = list(BUILDER_OWN), [], []
    for name, count in freq.most_common():
        v, why = verdict(name)
        if v == "HOLD":
            hold.append({"name": name, "products": count, "why": why, "example": example.get(name, "")})
        elif count < a.min_products:
            rare.append({"name": name, "products": count, "why": f"seen on {count} product(s); below the {a.min_products} threshold",
                         "example": example.get(name, "")})
        else:
            allow.append(name)

    out = {
        "note": ("Catalogue-wide reviewed spec-row allowlist. Fail-closed: a row whose name is not here is dropped "
                 "and named in the build receipt. Generated mechanically from the Icecat cache, then filtered by a "
                 "suspicious classifier - anything carrying price, rating, rank, stock, seller or marketplace "
                 "vocabulary is held for human review in spec_name_review.json rather than published."),
        "generated_utc": "2026-09-22",
        "source": f"{CACHE.name}: {products} products, {len(freq)} distinct row names",
        "policy": {"min_products": a.min_products, "held": len(hold), "held_as_rare": len(rare),
                   "exceptions_applied": len(EXCEPTIONS)},
        "names": sorted(set(allow)),
        "builder_own_rows": len(BUILDER_OWN),
    }
    review = {"note": "Held back by the classifier. Publishing any of these is a review decision: move the name into "
                      "spec_name_allowlist.json only when you are satisfied it is a technical attribute.",
              "generated_utc": "2026-09-22",
              "held_by_vocabulary": sorted(hold, key=lambda x: -x["products"]),
              "held_as_rare": sorted(rare, key=lambda x: x["name"])}

    if a.write:
        (HERE / "spec_name_allowlist.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        (HERE / "spec_name_review.json").write_text(json.dumps(review, indent=1, ensure_ascii=False), encoding="utf-8")
        with (HERE / "spec_name_audit.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["name", "products", "verdict", "why", "example_value"])
            for name, count in freq.most_common():
                v, why = verdict(name)
                if v == "ALLOW" and count < a.min_products:
                    v, why = "HOLD", f"seen on {count} product(s); below the {a.min_products} threshold"
                w.writerow([name, count, v, why, example.get(name, "")])
    print(f"products {products} | distinct names {len(freq)} | ALLOW {len(allow)} | held: vocabulary {len(hold)}, "
          f"rare {len(rare)} | {'written' if a.write else 'dry run'}")
    for h in hold[:12]:
        print(f"   HOLD  {h['products']:5d}x  {h['name'][:44]:44}  {h['why'][:48]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
