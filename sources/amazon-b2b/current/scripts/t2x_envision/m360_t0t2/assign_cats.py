"""Store categories for a batch built from Icecat/Rainforest research (outside the repo). Writes <batch>/categories.json
(+ categories_why.json) and prints the products it placed and held, with the reason.

    python -X utf8 assign_cats.py <batch folder>

Order (rewritten 2026-11-26 after "Revlon Satin Ink Lipstick" landed in Ink Cartridges and "Murad Essential-C Toner"
in Toner Cartridges: the old version took the first keyword found anywhere in category + title):
  0. beauty / personal-care words in the title (the page gate's D05 words) -> Health & Beauty, before anything else;
  1. the SOURCE category (Rainforest/Icecat, e.g. "Lipsticks", "Astringents & Toners") looked up exactly in
     category_learned.json (learned from the corrected store);
  2. rules on the source category text only;
  3. beauty/personal-care words in the title (lipstick, shampoo, perfume ...) or a beauty-only brand
     (beauty_brands.json) -> Health & Beauty;
  4. the IT rules on the source category text, then on the title's HEAD NOUN only (text before " for ", " with ", "(", ",", " - ");
  5. the FULL source breadcrumb (Rainforest categories, rainforest_raw/<product_key>.json) looked up exactly in the reviewed
     category_breadcrumbs.json (controller 2026-11-30: one entry per breadcrumb, only breadcrumbs with one clear store
     leaf); last, so it only places products nothing above could place;
  6. otherwise HOLD. make_batch_data.py leaves held products out of the batch instead of guessing.

UPI B3 (30 Nov 2026): research files are research_raw/<kind>/<product_key>.json with product_key in the payload, and the
breadcrumb is read from rainforest_raw/<product_key>.json (else the record saved before B3 under the EAN). A pre-B3 payload
that carries only an EAN is resolved through the UPI first (research_identity.py, one read-only batch per run); an EAN the
UPI does not resolve gets no breadcrumb. categories.json stays keyed by the research file name.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE))
import research_identity as ri  # noqa: E402

RESOLVER = None   # None = the live read-only UPI resolver; tests set a fake
BEAUTY = 32635
HOUSEHOLD = 29851
# Departments are not leaves: the page gate fails a page filed under one (D03). place() never returns these.
DEPARTMENTS = {29850}   # Consumer & Other
# brands that sell only Health & Beauty on the corrected store (2026-11-26); refresh from the store when it grows
BEAUTY_BRANDS = {b.lower() for b in json.loads((HERE / "beauty_brands.json").read_text(encoding="utf-8"))}

# rules for the SOURCE CATEGORY text (strong signal: it names what the product is)
CAT_RULES = [
    (r"fragrance|parfum|perfume|cologne|eau de|lipstick|\blips?\b|make-?up|mascara|eyeliner|foundation|concealer|"
     r"\bnails?\b|skin ?care|serum|moistur|cleanser|astringent|\bface\b|facial|"
     r"shampoo|conditioner|\bhair|beard|shav|razor|deodorant|\bbath\b|shower|\bbody\b|sun ?care|sunscreen|tooth|oral care|dental|"
     r"cosmetic|beauty|personal care|health care|vitamin|supplement|massage|epilat|trimmer|"
     r"\bcreams?\b|lotion|\bgels?\b|\bmasks?\b|\boils?\b|\bfoams?\b|mists?\b|blush|highlighter|luminis|strengthener|"
     r"permanent colou?r|hair colou?r|\bwavers?\b|curling|straighten|foot file|nappy cream", BEAUTY),
    (r"laundry|detergent|dishwasher|cleaning|cleaner|household|kitchen|coffee|kettle|vacuum|air fresh|baby|feeding|"
     r"breast pump|candles?\b|candle light|de-?scaler|limescale|fabric softener", HOUSEHOLD),
    (r"action cameras?|instant cameras?|camera lens|\bdrones?\b|gimbal", 29974),
]
# the same domain words in a title mean the product is not IT, whatever else the title says ("Satin Ink Lipstick")
NON_IT_TITLE = re.compile(
    r"\b(lipstick|lip ?gloss|lip ?liner|mascara|eyeliner|eyeshadow|nail polish|perfume|parfum|"
    r"eau de (parfum|toilette|cologne)|cologne|shampoo|face serum|moisturi[sz]er|(?<!screen )(?<!lens )(?<!keyboard )cleanser|"
    r"(hair|leave-in|deep|thickening|colou?r|moisturi[sz]ing|repair|curl|volume|nourishing|conditioning) conditioner|"
    r"conditioner \d+ ?ml|"
    r"hair ?(spray|dye|colou?r|mask|cream|oil)|body (wash|lotion|spray|cream)|shower gel|deodorant|aftershave|"
    r"face (cream|mask|wash)|eye cream|skin ?care|edp|edt)\b", re.I)

# rules for the title head noun (weak signal; IT catalogue)
TITLE_RULES = [
    (r"warranty|care pack|carepack", 32638),
    (r"memory card|micro ?sd|sdxc|sdhc|sd cards?|compactflash|cfexpress|card reader", 29877),
    (r"shredder|laminator", 29851), (r"flight (control|stick|panel|yoke)|racing wheel|joystick", 32634),
    (r"network (card|adapter)|wi-?fi (usb )?adapter|wireless (usb )?adapter|ethernet adapter|nic", 30069),
    (r"toner cartridge|\btoner\b", 29826), (r"\bdrum\b|imaging unit", 30198), (r"maintenance kit|fuser|waste toner", 30208),
    (r"label (printer|maker)|labelwriter|p-touch|ptouch", 30196), (r"\btze\b|\bdk-|labels?\b|label tapes?\b", 32630),
    (r"ink cartridge|\bink\b|printhead|ink bottle|ecotank ink|\bpg-|\bcl-|\bcli-|\bpgi-|\bpfi-", 30192),
    (r"photo paper|\bpaper\b|instax .*film", 32631), (r"scanner|imageformula", 30179),
    (r"laser printer|laserjet|i-sensys|mfc-l|hl-l|dcp-l", 30187), (r"printer|multifunction|all-in-one printer|pixma|ecotank|officejet|deskjet", 30181),
    (r"uninterruptible|\bups\b|back-ups|smart-ups|surge protect", 30433), (r"\bbattery\b|batteries", 32633),
    (r"projector", 30415), (r"\bmonitor\b|odyssey|ultragear|thinkvision", 29857),
    (r"docking|\bdock\b|\bhub\b|port replicator", 30033), (r"mouse ?pad|mousepad|wrist rest|desk mat", 32624),
    (r"keyboard (and|&) mouse|desktop set|\bmk\d{3}\b", 29866), (r"\bmouse\b|\bmice\b", 29819), (r"keyboard", 29820),
    (r"headset|headphone|earbud|earphone|speaker|microphone|soundbar|\bbuds\b|airpods", 29978), (r"webcam|\bbrio\b|c920|conference cam", 30047),
    (r"graphics? tablet|pen tablet|pen display|cintiq|intuos", 32637), (r"privacy filter", 32625),
    (r"laptop bag|backpack|\bsleeve\b|toploader|carry case|laptop case", 30062), (r"charger|power bank|powerbank", 30007),
    (r"monitor (stand|mount|arm)|tv (mount|bracket)|desk mount|vesa", 30058), (r"\bcables?\b|adapter|adaptor", 30045),
    (r"memory card|micro ?sd|\bsdxc\b|\bsdhc\b|compactflash|cfexpress|card reader", 29877),
    (r"usb flash|flash drive|pen ?drive|usb stick|ultra flair|ultra dual|ultra luxe|ixpand", 29953),
    (r"external (solid state|ssd)|portable ssd|extreme (pro )?portable", 32621),
    (r"external hard|portable hard|desktop hard|my book|my passport|game drive|(wd|western digital) elements|seagate expansion|one touch", 32620),
    (r"\bnas\b|network attached|diskstation", 32622), (r"nvme|m\.2|\bsn\d{3,4}\b|990 pro|980 pro|9100 pro", 29927),
    (r"solid state|\bssd\b", 29930), (r"hard drive|\bhdd\b|ironwolf|barracuda|skyhawk|\bexos\b|wd (red|purple|blue)", 29950),
    (r"memory module|\bram\b|ddr\d|so-?dimm|\bdimm\b|\budimm\b", 29897),
    (r"motherboard|mainboard", 30123), (r"graphics card|geforce|radeon|\brtx\s?\d", 30310),
    (r"processor|\bcpu\b|ryzen \d|core i\d|core ultra", 30245), (r"power supply|\bpsu\b", 29915),
    (r"cpu cooler|cooling|case fan|\bfan\b|\baio\b", 30138), (r"pc case|computer case|chassis|tower case|midi tower", 32618),
    (r"router", 30148), (r"network switch|\bswitch\b", 30074), (r"access point", 30055), (r"mesh wi-?fi|extender|powerline|\bdeco\b", 32626),
    (r"network (card|adapter)|wi-?fi adapter|wireless adapter|ethernet adapter", 30069), (r"ip camera|security camera|tapo c\d|surveillance", 32628),
    (r"notebook|laptop|thinkpad|ideapad|vivobook|zenbook|chromebook|latitude|inspiron|macbook", 30106),
    (r"mini pc|\bnuc\b|thinkcentre m\w*q", 30291), (r"desktop pc|all-in-one pc|thinkcentre|optiplex", 29869),
    (r"workstation", 30908), (r"\btablet\b|galaxy tab|ipad", 29911),
    (r"smartphone|mobile phone|galaxy s\d|galaxy a\d|iphone|\bpixel \d", 32636), (r"smartwatch|smart watch|fitness tracker|forerunner|fenix", 30158),
    (r"controller|gamepad|console|playstation|xbox|nintendo", 32634),
]
SPLIT = re.compile(r"\s(?:for|with|compatible|incl\.?|including|suitable)\s|\(|,|\s[-–]\s", re.I)


def head(title: str) -> str:
    return SPLIT.split(title, maxsplit=1)[0].strip().lower()


def first(rules, text):
    return next((c for pat, c in rules if re.search(pat, text, re.I)), None)


def place(d: dict, learned: dict) -> tuple:
    cid, reason = _place(d, learned)
    if cid in DEPARTMENTS:
        return None, f"{reason} -> department {cid}, not a leaf"
    return cid, reason


def _place(d: dict, learned: dict) -> tuple:
    cat = (d.get("category") or "").strip().lower()
    title = d.get("title") or ""
    # 2026-11-27: a beauty word in the title wins over the source category (Armaf "Odyssey Aqua ... EDP" was listed
    # by its source as "Air Freshener" and landed in Appliances). Same words as the page gate's D05 rule.
    if NON_IT_TITLE.search(title):
        return BEAUTY, "beauty word in title"
    if cat and cat in learned:
        return learned[cat], "learned:" + cat
    by_cat = first(CAT_RULES, cat) if cat else None
    if by_cat:
        return by_cat, "source category:" + cat
    if (d.get("brand") or "").strip().lower() in BEAUTY_BRANDS:
        return BEAUTY, "beauty-only brand: " + d["brand"]
    singular = re.sub(r"(\w{3,})s\b", r"\1", cat)   # "computer monitors" -> "computer monitor"
    by_cat_text = first(TITLE_RULES, cat) or first(TITLE_RULES, singular) if cat else None
    if by_cat_text:
        return by_cat_text, "rules on source category:" + cat
    by_title = first(TITLE_RULES, head(title))
    if by_title:
        return by_title, "title head noun"
    crumb = breadcrumb(d)
    if crumb and crumb in BREADCRUMBS:
        return BREADCRUMBS[crumb], "breadcrumb:" + crumb
    return None, "no rule for: " + (cat or "-")


BREADCRUMBS = {k.lower(): v for k, v in json.loads((HERE / "category_breadcrumbs.json").read_text(encoding="utf-8"))["map"].items()}
RAINFOREST_RAW = HERE / "rainforest_raw"


def with_keys(docs: list[dict]) -> list[dict]:
    """The payloads, with product_key filled in memory for pre-B3 Rainforest payloads that carry only an EAN (the only ones
    the breadcrumb reads; one UPI batch). An EAN the UPI does not resolve gets product_key None. Nothing is written."""
    legacy = [i for i, d in enumerate(docs) if "product_key" not in d and d.get("ean") and d.get("source") == "rainforest"]
    if not legacy:
        return docs
    res = ri.resolve_rows([{"ean": str(docs[i]["ean"])} for i in legacy], RESOLVER)
    found = dict(zip(legacy, (r["product_key"] for r in res)))
    return [{**d, "product_key": found[i]} if i in found else d for i, d in enumerate(docs)]


def research_key(d: dict):
    """product_key of a research payload: its own field (B3, or filled by with_keys; None = unresolved), else the UPI's
    for its EAN, else None."""
    if "product_key" in d:
        return d["product_key"]
    if not d.get("ean"):
        return None
    ok, _ = ri.split([{"ean": str(d["ean"])}], RESOLVER)
    return ok[0][1] if ok else None


def breadcrumb(d: dict) -> str:
    """The full Rainforest category path of a Rainforest-sourced product, lower case, ' > ' joined ('' if none)."""
    if d.get("source") != "rainforest":
        return ""
    key = research_key(d)
    if key is None:
        return ""
    f = ri.keyed(RAINFOREST_RAW, key)
    if not f.exists() and d.get("ean"):
        f = ri.legacy(RAINFOREST_RAW, str(d["ean"]))
    if not f.exists():
        return ""
    product = json.loads(f.read_text(encoding="utf-8")).get("product") or {}
    return " > ".join((c.get("name") or "").strip() for c in product.get("categories") or []).lower()


def main() -> int:
    batch = Path(sys.argv[1])
    learned = json.loads((HERE / "category_learned.json").read_text(encoding="utf-8"))
    out, held, why = {}, [], {}
    files = sorted((batch / "research_raw" / "manufacturer").glob("*.json"))
    docs = with_keys([json.loads(f.read_text(encoding="utf-8")) for f in files])
    for f, d in zip(files, docs):
        cid, reason = place(d, learned)
        out[f.stem] = [cid] if cid else None
        why[f.stem] = reason
        if not cid:
            held.append((f.stem, d.get("category"), (d.get("title") or "")[:60], reason))
    (batch / "categories.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (batch / "categories_why.json").write_text(json.dumps(why, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"placed": sum(1 for v in out.values() if v), "held": held}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
