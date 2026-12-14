"""Category and brand rules for the Envision page gate (envision-connect.com).

Learned on 2026-11-26, when keyword categorisation had filed "Revlon Satin Ink Lipstick" under Ink Cartridges and
"Murad Essential-C Toner" under Toner Cartridges. The same rules drive C:/q/m360_t0t2/assign_cats.py (the T3 batch
categoriser); keep the two in step. Term ids are envision-connect.com product_cat ids.
"""
from __future__ import annotations

import re

BEAUTY = 32635          # Consumer & Other > Health & Beauty
SOFTWARE = 30250        # Software & Licensing (not sold: founder 2026-11-11)
WARRANTY = 32638        # Warranty & Care Packs (not sold)
SERVICE_CATS = {SOFTWARE, WARRANTY}

# Childless top-level terms that are real departments; every other childless top-level term is a legacy flat bucket.
CHILDLESS_DEPARTMENTS = {29841}  # Smart Home & IoT
# Old duplicate branches emptied on 2026-11-11: nothing may be filed under them again.
LEGACY_BRANCHES = {29823, 29816}  # Components > Memory (> RAM), Components > Storage

# Merged on 2026-11-26: a product must carry the canonical name, never the alias.
BRAND_ALIASES = {
    "logitech g": "Logitech", "asus rog": "ASUS", "asus tuf gaming": "ASUS", "wd": "Western Digital",
    "wd_black": "Western Digital", "wd_black (sandisk)": "Western Digital", "instax": "Fujifilm",
    "patriot": "Patriot Memory", "startech": "StarTech.com",
}
NON_BRANDS = {"diverse hersteller", "generic", "unbranded", "no brand", "n/a", "-", "tape", "raid"}

SERVICE_TITLE = re.compile(
    r"\b(care ?pack|carepack|warranty extension|extended warranty|support contract|subscription|licen[cs]e key|"
    r"microsoft (windows|office)|windows \d+ (pro|home)|office (home|professional) \d+|path failover|"
    r"\d-years? (it hardware|support|warranty))\b", re.I)

# Words that make a product non-IT whatever else its title says ("Satin Ink Lipstick", "Essential-C Toner").
BEAUTY_TITLE = re.compile(
    r"\b(lipstick|lip ?gloss|lip ?liner|mascara|eyeliner|eyeshadow|nail polish|perfume|parfum|"
    r"eau de (parfum|toilette|cologne)|cologne|shampoo|face serum|moisturi[sz]er|(?<!screen )(?<!lens )(?<!keyboard )cleanser|"
    r"(hair|leave-in|deep|thickening|colou?r|moisturi[sz]ing|repair|curl|volume|nourishing|conditioning) conditioner|"
    r"conditioner \d+ ?ml|"
    r"hair ?(spray|dye|colou?r|mask|cream|oil)|body (wash|lotion|spray|cream)|shower gel|deodorant|aftershave|"
    r"face (cream|mask|wash)|eye cream|skin ?care|edp|edt)\b", re.I)

# Head-noun rules (weak signal): text before " for ", " with ", "(", ",", " - ". Maps to a leaf id.
TITLE_RULES = [
    (r"uninterruptible|\bups\b", 30433), (r"\bbattery\b|batteries", 32633),
    (r"graphics card|geforce|radeon|\bgt \d{3,4}\b|\brtx\b", 30310),
    (r"memory card|micro ?sd|\bsdxc\b|\bsdhc\b|compactflash|cfexpress|card reader", 29877),
    (r"toner cartridge|\btoner\b", 29826), (r"\bdrum\b|imaging unit", 30198),
    (r"ink cartridge|\bink\b|printhead", 30192), (r"laser printer|laserjet", 30187),
    (r"\bmonitor\b", 29857), (r"\bmouse\b|\bmice\b", 29819), (r"keyboard", 29820),
    (r"headset|headphone|earbud|speaker|microphone", 29978), (r"webcam", 30047),
    (r"nvme|m\.2", 29927), (r"\bssd\b|solid state", 29930), (r"hard drive|\bhdd\b", 29950),
    (r"\bram\b|ddr\d|so-?dimm|\bdimm\b", 29897), (r"motherboard|mainboard", 30123),
    (r"graphics card|geforce|radeon", 30310), (r"processor|\bcpu\b", 30245), (r"power supply|\bpsu\b", 29915),
    (r"router", 30148), (r"network switch|\bswitch\b", 30074), (r"access point", 30055),
    (r"laptop|notebook", 30106), (r"projector", 30415),
]
SPLIT = re.compile(r"\s(?:for|with|compatible|incl\.?|including|suitable)\s|\(|,|\s[-–]\s", re.I)
MOJIBAKE = re.compile("\ufffd|\u00c3[\u0080-\u00bf]|\u00e2\u20ac|\u00c2[\u00a0-\u00bf]")


def head(title: str) -> str:
    return SPLIT.split(title or "", maxsplit=1)[0].strip().lower()


def head_rule(title: str) -> int | None:
    h = head(title)
    return next((c for pat, c in TITLE_RULES if re.search(pat, h, re.I)), None)


def is_beauty_title(title: str) -> bool:
    return bool(BEAUTY_TITLE.search(title or ""))


def is_service(title: str) -> bool:
    """A service is what the product IS (its head noun), not what it comes with ("Laptop with 3-year warranty")."""
    return bool(SERVICE_TITLE.search(head(title)))


def gtin_ok(code: str) -> bool:
    """GS1 check digit for GTIN-8/12/13/14 (digits only)."""
    c = (code or "").strip()
    if not c.isdigit() or len(c) not in (8, 12, 13, 14):
        return False
    digits = [int(x) for x in c]
    body, check = digits[:-1], digits[-1]
    total = sum(d * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check
