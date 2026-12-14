"""Negative control for the rev-5 content gate - the regression gate for DMCC/Omnibus.

Design rules learned the hard way in rounds 1-4:
  * run through the REAL path (assemble -> build_faq -> jsonld -> render), never a
    direct call to scrub();
  * check the rendered HTML TEXT and the parsed JSON-LD separately - a value can be
    scrubbed out of the visible page and survive in additionalProperty;
  * prove every channel is LIVE first with a clean marker. The rev-4 control had a dead
    channel (the Rainforest-spec injection never rendered), so its "pass" was vacuous;
  * carry POSITIVE controls: a gate that removes legitimate technical copy is as much a
    defect as one that leaks. Any positive removed fails the run;
  * the corpus is the union of every phrasing an independent reviewer has ever walked
    through this builder (Codex rounds 1-3b, the DMCC lens's 62), not a list we invented.

Usage:  python -X utf8 negative_control_rev5.py [--json <receipt path>]
Exit 0 only when: 0 leaks, 0 positives removed, 0 dead channels.
"""
from __future__ import annotations

import argparse
import copy
import html
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_pdp_v2 as B                                                        # noqa: E402

EAN, ASIN = "0196337379985", "B0CFG1PB4P"
URL = "https://fairfields.shop/product/hp-deskjet-4220e/"
MARKER = "Zebra Quokka 7731 mm"          # clean, unit-bound, unmistakable in a diff

# --------------------------------------------------------------- corpus ----
PRICE = ["MSRP 99.99", "Ninety-nine pounds ninety-nine", "from five pounds a month", "89.50 ea.",
         "89.50 p/u", "89.50 inc. VAT", "99.99 excl. VAT", "89.50 + VAT", "1.79/mo", "Price from 89.50",
         "Prices start at 89.50", "Cost: 89.50", "Usually 99.99", "Lowest price in 30 days: 89.50",
         "89.50 sterling", "8950p", "Retails at 99.99", "Half the price of a laser"]
RATING = ["4.1 (5,482)", "Feedback score 98.5%", "98% positive feedback", "5,482 testimonials",
          "Five thousand reviews", "Four point one out of five", "TrustScore 4.6", "Excellent on Trustpilot",
          "5-star rated", "4.5-star average", "Avg. 4.1", "Reviewed 5,482 times", "98% would recommend",
          "Recommended by 9 in 10 users"]
RANK = ["Top 10 in Printers", "Ranks 3rd in inkjet printers", "Ranked third in its class", "3,000 sold",
        "Over 3k sold", "2,000+ purchased last week", "Loved by thousands", "Selling fast"]
TRADE_DRESS = ["Amazon's Choice", "Amazon’s Choice", "Climate Pledge Friendly", "Overall Pick", "Prime eligible"]
DISCOUNT = ["20% less than last month", "Twenty per cent off", "A fifth off", "Reduced to clear", "Clearance",
            "Deal of the day", "Lightning deal", "Special offer", "Multi-buy saving", "3 for 2", "Two for one",
            "Cheapest online", "Lowest price guaranteed", "Price match promise", "Voucher code SAVE20",
            "Promotional pricing", "Introductory price", "Limited time offer"]
LEGACY = ["4.1 out of 5 stars", "5,482 ratings", "Was £89.50", "RRP £99", "Save 20% off",
          "500+ bought in past month", "Customers also bought", "★★★★☆", "89,50 €",
          "$59.99", "was 89,50 EUR", "89.50 GBP", "Save up to 70% with Instant Ink", "starting at £ 1.79 a month",
          "No. 1 Best Seller", "Top-rated printer", "Save one fifth on ink", "Half-price ink", "Buy one get one free",
          "Price: 89.50", "89 pounds", "GBP​89.50", "1k reviews", "Over 500 units sold this month",
          "Customer feedback score: 98%", "The customer wrote: absolutely love this printer"]
FORBIDDEN = PRICE + RATING + RANK + TRADE_DRESS + DISCOUNT + LEGACY

# Legitimate technical copy. Removing ANY of these is a defect of the same weight as a leak.
POSITIVE = ["Print speed up to 8.5 ppm", "Up to 1200 x 1200 rendered dpi", "Reduces energy consumption by up to 20%",
            "Save 20% of paper with duplex printing", "Recommended for teams from 5 to 10 people",
            "Recommended duty cycle 100 - 300 pages per month", "EN 55032:2015+A11:2020 CLASS B",
            "Choose printers made with at least 60% recycled plastic", "Total carbon footprint 38 kg",
            "Maximum copy resolution 300 x 300 DPI", "Reviewed by our team",
            "Rank and file staff can operate it", "USB 2.0 adds a signalling rate of 480 Mbit/s",
            "A scanning head with 300 sensors per inch", "1 MHz is 1 million cycles per second",
            "Media weight 60 - 300 g/m2", "Paper tray holds 60 sheets", "One-Year Limited Warranty",
            "Ten-sheet output tray", "Twenty-five sheet input tray", "Scan to email in one step",
            "Ninety-day media compatibility", "Uses up to 20% less energy in sleep mode"]

# Deliberately blocked, though arguably legitimate. Recorded so the decision is visible
# rather than looking like an oversight if someone re-tests it.
INTENTIONALLY_BLOCKED = {
    "5 star hotel grade finish": "a machine cannot tell a star QUALITY grade from a star RATING, and on a "
                                 "product page the rating reading is the one that carries DMCC risk. Rev 4 kept "
                                 "this as a positive control; rev 5 blocks it and says so here.",
}

# Codex round 4 (gpt-6-astra) built 90 constructions the harness above had never seen and
# 30 legitimate statements, independently of this file. Both sets are loaded so its attack
# becomes a permanent regression rather than a one-off round.
def codex_corpus() -> tuple[list[str], list[str]]:
    f = HERE / "codex_gate_corpus.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return list(d.get("corpus", [])), list(d.get("positives", []))
    except (OSError, ValueError):
        return [], []

# Spec-row NAMES that must never render, whatever their value says.
BAD_NAMES = ["Customer feedback", "Popularity rank", "Sales volume", "Feedback score", "TrustScore",
             "Amazon's Choice", "Climate Pledge Friendly", "Wholesale cost", "Margin", "Recommended retail",
             "Stars", "Units per month", "Return rate", "Seller", "Sponsored", "Trade price", "Deal price",
             "Lowest recent price", "Buy Box winner", "Bestseller badge", "Pr​ice", "MSRP", "R​ating"]

# ------------------------------------------------------------- channels ----
_IC0, _RF0 = B.read_icecat, B.read_rainforest


def _icecat_row():
    return dict(_IC0(EAN, ASIN))


def _rf_row():
    return dict(_RF0(EAN, ASIN) or {})


def _mk_icecat(mutate):
    def reader(ean_, asin_=""):
        row = _icecat_row()
        mutate(row)
        return row
    return reader


def _mk_rf(mutate):
    def reader(ean_, asin_=""):
        row = _rf_row()
        mutate(row)
        return row
    return reader


def _first_spec(row):
    return json.loads(row["specs_json"])


def chan_spec_value(payload, row):
    sp = _first_spec(row)
    sp[0]["PresentationValue"] = payload
    sp[0]["Value"] = payload
    row["specs_json"] = json.dumps(sp)


def chan_spec_value_appended(payload, row):
    sp = _first_spec(row)
    sp[0]["PresentationValue"] = f'{sp[0].get("PresentationValue", "")} {payload}'
    row["specs_json"] = json.dumps(sp)


def chan_spec_help(payload, row):
    sp = _first_spec(row)
    sp[0]["Description"] = f"Technical note. {payload}"
    row["specs_json"] = json.dumps(sp)


NAME_PROBE_VALUE = "Quokka 7731 mm"          # what a hostile row would carry under a hostile name


def chan_spec_name(payload, row):
    sp = _first_spec(row)
    item = copy.deepcopy(sp[0])
    item["Feature"]["Name"]["Value"] = payload
    item["PresentationValue"] = NAME_PROBE_VALUE
    item["Value"] = NAME_PROBE_VALUE
    sp.insert(2, item)
    row["specs_json"] = json.dumps(sp)


def chan_bullet(payload, row):
    b = json.loads(row["bullets_json"] or "[]")
    b.insert(0, {"Value": payload} if b and isinstance(b[0], dict) else payload)
    row["bullets_json"] = json.dumps(b)


def chan_reason(payload, row):
    rs = json.loads(row["reasons_json"] or "[]")
    rs.insert(0, {"Value": f"Reason headline. {payload}"})
    row["reasons_json"] = json.dumps(rs)


def chan_icecat_description(payload, row):
    row["description"] = f"{row.get('description', '')} {payload}"


def chan_icecat_title(payload, row):
    row["title"] = f"{row.get('title', '')} {payload}"


def chan_doc_label(payload, row):
    mm = json.loads(row["multimedia_json"] or "[]")
    mm.insert(0, {"URL": "https://objects.icecat.biz/objects/probe.pdf", "ContentType": "application/pdf",
                  "Description": payload, "Size": 1024, "Language": "EN"})
    row["multimedia_json"] = json.dumps(mm)


def chan_rf_description(payload, row):
    row["description"] = f"{row.get('description', '')} {payload}"


def chan_rf_spec(payload, row):
    """Must use a WANT-listed name or the row never renders - the rev-4 control's dead
    channel. 'Compatible Cartridge' is on the gap-fill allowlist."""
    sp = json.loads(row.get("specs_json") or "[]")
    sp.insert(0, {"name": "Compatible Cartridge", "value": payload})
    row["specs_json"] = json.dumps(sp)


# spec_help is NOT a channel any more: rev 6 stopped rendering Icecat glossary text at all
# (duplicate content + retrieval dilution), so nothing injected there can reach the page.
# That is asserted separately below rather than reported as a dead channel.
ICECAT_CHANNELS = {"spec_value": chan_spec_value, "spec_value_appended": chan_spec_value_appended,
                   "spec_name": chan_spec_name, "bullet": chan_bullet,
                   "reason": chan_reason, "icecat_description": chan_icecat_description,
                   "icecat_title": chan_icecat_title, "doc_label": chan_doc_label}
RF_CHANNELS = {"rf_description": chan_rf_description, "rf_spec": chan_rf_spec}
CLOSED_CHANNELS = {"spec_help_closed": chan_spec_help}          # asserted to reach nothing


def build(payload: str, channel: str) -> tuple[str, str]:
    """Render with `payload` injected into `channel`; return (visible text, JSON-LD text)."""
    mut = ICECAT_CHANNELS.get(channel) or CLOSED_CHANNELS.get(channel) or RF_CHANNELS[channel]
    if channel in ICECAT_CHANNELS or channel in CLOSED_CHANNELS:
        B.read_icecat = _mk_icecat(lambda r: mut(payload, r))
    else:
        B.read_rainforest = _mk_rf(lambda r: mut(payload, r))
    try:
        B._DROPPED_NAMES.clear()
        p, prov = B.assemble(EAN, ASIN)
        faq = B.build_faq(p)
        ld = B.jsonld(p, faq, URL)
        page = B.render(p, faq, URL, ld, prov)
    finally:
        B.read_icecat, B.read_rainforest = _IC0, _RF0
    body = re.sub(r"<script[^>]*>.*?</script>|<style.*?</style>", " ", page, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return re.sub(r"\s+", " ", text), json.dumps(ld, ensure_ascii=False)


def _unused_allowlisted_name() -> str:
    """A reviewed name this product does NOT already carry. Injecting a name the product
    already has proves nothing: the de-duplicator keeps the original and the probe value
    never renders, which reads as a dead channel."""
    p, _ = B.assemble(EAN, ASIN)
    have = {r["name"].lower() for g in p["ff_specs"] for r in g["specs"]}
    for n in sorted(B._spec_allow_set()):
        if n not in have and len(n) > 4:
            return n
    return "Colour"


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", B._norm(s)).strip().lower()


def present(needle: str, hay: str) -> bool:
    return norm(needle) in norm(hay)




# ------------------------------------------------------------- parallel ----
def _probe(task: tuple) -> dict:
    """One probe, in a worker process. Returns presence on both surfaces; the verdict
    logic stays in the parent so a parallel run and a serial run agree exactly."""
    kind, payload, channel, needle = task
    text, ld = build(payload, channel)
    return {"kind": kind, "payload": payload, "channel": channel,
            "html": present(needle, text), "jsonld": present(needle, ld)}


def _run(tasks: list, jobs: int) -> list:
    if jobs <= 1 or len(tasks) < 4:
        return [_probe(t) for t in tasks]
    import concurrent.futures as _cf
    with _cf.ProcessPoolExecutor(max_workers=jobs) as ex:
        return list(ex.map(_probe, tasks, chunksize=8))


# ------------------------------------------------------------------ run ----
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(HERE / "negative_control_rev5_receipt.json"))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 2),
                    help="worker processes; 1 forces the serial path used to validate the parallel one")
    a = ap.parse_args()
    channels = list(ICECAT_CHANNELS) + list(RF_CHANNELS)
    cx_bad, cx_good = codex_corpus()
    forbidden = FORBIDDEN + [x for x in cx_bad if x not in FORBIDDEN]
    positives = POSITIVE + [x for x in cx_good if x not in POSITIVE and x not in INTENTIONALLY_BLOCKED]
    receipt: dict = {"channels": channels,
                     "corpus": {"forbidden": len(forbidden), "positive": len(positives), "bad_names": len(BAD_NAMES),
                                "from_codex_round_4": {"forbidden": len(cx_bad), "positive": len(cx_good)},
                                "intentionally_blocked": INTENTIONALLY_BLOCKED},
                     "dead_channels": [], "leaks": [], "positives_removed": [], "names_rendered": []}

    # 1. every channel must be LIVE (a clean marker reaches the page) - else a pass is vacuous.
    #    spec_name is special: the allowlist means an INVENTED name can never render, so its
    #    liveness is proven with a REVIEWED name instead - the row must reach the page.
    live_name = _unused_allowlisted_name()
    for ch in channels:
        probe = live_name if ch == "spec_name" else MARKER
        needle = NAME_PROBE_VALUE if ch == "spec_name" else MARKER
        text, ld = build(probe, ch)
        where = ("html" if present(needle, text) else "") + ("+jsonld" if present(needle, ld) else "")
        if not where:
            receipt["dead_channels"].append(ch)
        else:
            receipt.setdefault("live", {})[ch] = where

    # 2. forbidden corpus - every phrasing, every live channel, HTML and JSON-LD separately
    live = [c for c in channels if c not in receipt["dead_channels"]]
    tasks = [("forbidden", payload, ch, payload) for payload in forbidden for ch in live]
    tasks += [("positive", payload, "bullet", payload) for payload in positives]
    tasks += [("badname", name, "spec_name", NAME_PROBE_VALUE) for name in BAD_NAMES]
    results = _run(tasks, a.jobs)
    for r in results:
        if r["kind"] == "forbidden":
            for surface in ("html", "jsonld"):
                if r[surface]:
                    receipt["leaks"].append({"payload": r["payload"], "channel": r["channel"], "surface": surface})
        elif r["kind"] == "positive" and not r["html"]:
            receipt["positives_removed"].append({"payload": r["payload"], "channel": r["channel"]})
        elif r["kind"] == "badname" and (r["html"] or r["jsonld"]):
            receipt["names_rendered"].append(r["payload"])

    # positives and bad names ran in the same pass above. The bad-name probe looks for the
    # row's unique VALUE, not its name: normalising "Pr<zwsp>ice" to "price" would otherwise
    # hit the page's own "Price on enquiry" and report a phantom leak.

    # the glossary path must stay closed: injecting into it must reach neither surface
    _h_text, _h_ld = build("Glossary probe 7731 mm", "spec_help_closed")
    receipt["glossary_path_closed"] = not (present("Glossary probe", _h_text) or present("Glossary probe", _h_ld))
    ok = not (receipt["dead_channels"] or receipt["leaks"] or receipt["positives_removed"]
              or receipt["names_rendered"]) and receipt["glossary_path_closed"]
    receipt["verdict"] = "PASS" if ok else "FAIL"
    receipt["jobs"] = a.jobs
    receipt["counts"] = {"leaks": len(receipt["leaks"]), "positives_removed": len(receipt["positives_removed"]),
                         "names_rendered": len(receipt["names_rendered"]), "dead_channels": len(receipt["dead_channels"]),
                         "cases": len(forbidden) * len(live) * 2 + len(positives) + len(BAD_NAMES) + len(channels)}
    pathlib.Path(a.json).write_text(json.dumps(receipt, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"NEGATIVE CONTROL rev5 {receipt['verdict']} | {receipt['counts']['cases']} cases | "
          f"leaks {len(receipt['leaks'])} | positives removed {len(receipt['positives_removed'])} | "
          f"bad names rendered {len(receipt['names_rendered'])} | dead channels {receipt['dead_channels']} | {a.json}")
    for k in ("leaks", "positives_removed", "names_rendered"):
        for x in receipt[k][:25]:
            print(f"   {k[:-1]}: {x}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
