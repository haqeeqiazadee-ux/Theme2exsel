"""Brand label plan: merge duplicate brand terms, rename messy ones, drop junk brands, and give
unbranded products the brand their title opens with. Output: brand_plan.json + brand_summary.txt."""
import collections
import json
import re

D = json.load(open("export.json", encoding="utf-8"))
BY = {b["name"]: b["id"] for b in D["brands"]}
NAME = {b["id"]: b["name"] for b in D["brands"]}

# duplicate term -> surviving term (by current name)
MERGE = {
    "Apple Computer": "Apple", "Asustek": "ASUS", "Bequiet_": "Be Quiet", "Datalogi": "Datalogic",
    "Delonghi": "De'longhi", "Ekleer Co., Ltd.": "Ekleer Co.", "Fujitsu Technology": "Fujitsu",
    "Gigaset_": "Gigaset", "Hewlett Packard": "HP", "HPI": "HP", "Kioxia Holdings Corporation": "Kioxia",
    "Krcher": "Kärcher", "LG Electronics": "LG", "Neomount": "Neomounts", "PNY Technologies": "PNY",
    "Plantronics/poly": "POLY", "Razer___": "Razer", "Transcen": "Transcend", "Ubiquiti Networks": "Ubiquiti",
    "WD": "Western Digital", "Advanced Micro Devices": "AMD",
}
# surviving term -> clean display name
RENAME = {
    "Barco___": "Barco", "Contour_": "Contour Design", "De'longhi": "De'Longhi", "Ekleer Co.": "Ekleer",
    "Be Quiet": "be quiet!", "POLY": "Poly", "Cisco Systems": "Cisco", "G.skill": "G.Skill",
    "Lc-power": "LC-Power", "Eq-3": "eQ-3", "Oral-b": "Oral-B", "Coolermaster": "Cooler Master",
    "Steelseries": "SteelSeries", "Asrock": "ASRock", "I-tec": "i-tec", "Iiyama": "iiyama", "Khler": "Kähler",
    "Baaske Medical Gmbh & Co.kg": "Baaske Medical", "Digi International Inc.": "Digi International",
    "ID11 Gmbh": "ID11", "Shark Ninja": "SharkNinja", "Team Group": "TeamGroup",
}
# brand terms that are not brands: products lose them (and may get a real one from the title)
JUNK = {"Diverse Hersteller", "Tape", "Raid", "SAS", "Ltd.", "Generic"}

# title opening words -> brand (existing name after merge/rename, or a new term)
LEAD = [
    (r"hewlett[- ]packard enterprise|hpe", "HPE"), (r"hewlett[- ]packard|hp", "HP"), (r"canon", "Canon"),
    (r"epson", "Epson"), (r"brother", "Brother"), (r"corsair", "Corsair"), (r"logitech", "Logitech"),
    (r"asus(?:tek)?|rog", "ASUS"), (r"tp-?link", "TP-Link"), (r"dell", "Dell"), (r"samsung", "Samsung"),
    (r"sandisk", "SanDisk"), (r"apc", "APC"), (r"lenovo", "Lenovo"), (r"msi", "MSI"),
    (r"western digital|wd", "Western Digital"), (r"crucial", "Crucial"), (r"jabra", "Jabra"),
    (r"kingston", "Kingston"), (r"dymo", "Dymo"), (r"razer", "Razer"), (r"startech(?:com|\.com)?", "StarTech.com"),
    (r"seagate", "Seagate"), (r"gigabyte", "Gigabyte"), (r"ubiquiti|unifi", "Ubiquiti"), (r"netgear", "Netgear"),
    (r"lindy", "Lindy"), (r"kensington", "Kensington"), (r"nzxt", "NZXT"), (r"intel", "Intel"),
    (r"philips", "Philips"), (r"cooler ?master", "Cooler Master"), (r"microsoft|ms surface", "Microsoft"),
    (r"poly|plantronics", "Poly"), (r"targus", "Targus"), (r"xerox", "Xerox"), (r"transcend", "Transcend"),
    (r"aoc", "AOC"), (r"lg", "LG"), (r"synology", "Synology"), (r"apple", "Apple"), (r"equip", "Equip"),
    (r"integral", "Integral"), (r"amd", "AMD"), (r"arctic", "Arctic"), (r"be quiet!?", "be quiet!"),
    (r"trust", "Trust"), (r"yealink", "Yealink"), (r"patriot", "Patriot"), (r"toshiba", "Toshiba"),
    (r"benq", "BenQ"), (r"d-?link", "D-Link"), (r"lexar", "Lexar"), (r"cherry", "Cherry"),
    (r"cyberpower", "Cyberpower"), (r"wenger", "Wenger"), (r"kyocera", "Kyocera"), (r"acer", "Acer"),
    (r"digitus", "Digitus"), (r"nintendo", "Nintendo"), (r"belkin", "Belkin"), (r"iiyama", "iiyama"),
    (r"sony", "Sony"), (r"qnap", "QNAP"), (r"lexmark", "Lexmark"), (r"wacom", "Wacom"), (r"panasonic", "Panasonic"),
    (r"lacie", "LaCie"), (r"fractal(?: design)?", "Fractal Design"), (r"zebra", "Zebra"), (r"viewsonic", "ViewSonic"),
    (r"sapphire", "Sapphire"), (r"dicota", "Dicota"), (r"kodak", "Kodak"), (r"creative", "Creative"),
    (r"durable", "Durable"), (r"vonhaus", "VonHaus"), (r"ibm", "IBM"), (r"pny", "PNY"), (r"linksys", "Linksys"),
    (r"xiaomi", "Xiaomi"), (r"intenso", "Intenso"), (r"leitz", "Leitz"), (r"draytek", "DrayTek"),
    (r"hyperx", "HyperX"), (r"instax|fujifilm", "Fujifilm"), (r"steelseries", "SteelSeries"), (r"samsonite", "Samsonite"),
    (r"epos(?: sennheiser)?", "EPOS"), (r"sennheiser", "Sennheiser"), (r"honor", "Honor"), (r"g\.?skill", "G.Skill"),
    (r"asrock", "ASRock"), (r"anker", "Anker"), (r"xfx", "XFX"), (r"honeywell", "Honeywell"), (r"verbatim", "Verbatim"),
    (r"zotac", "Zotac"), (r"antec", "Antec"), (r"aerocool", "Aerocool"), (r"oki", "OKI"), (r"ricoh", "Ricoh"),
    (r"konica(?: minolta)?", "Konica Minolta"), (r"fujitsu", "Fujitsu"), (r"supermicro", "Supermicro"),
    (r"netapp", "Netapp"), (r"juniper", "Juniper"), (r"cisco", "Cisco"), (r"zyxel", "Zyxel"), (r"lancom", "Lancom"),
    (r"securepoint", "Securepoint"), (r"avm|fritz\S*", "AVM"), (r"gigaset", "Gigaset"), (r"hitachi", "Hitachi"),
    (r"inno ?3d", "Inno3D"), (r"bose", "Bose"), (r"jbl", "JBL"), (r"garmin", "Garmin"), (r"amazon", "Amazon"),
    (r"tornado", "Tornado"), (r"severin", "Severin"), (r"dyson", "Dyson"), (r"braun", "Braun"), (r"oral-?b", "Oral-B"),
    (r"de'?longhi", "De'Longhi"), (r"neomounts?", "Neomounts"), (r"ergotron", "Ergotron"), (r"noctua", "Noctua"),
    (r"chieftec", "Chieftec"), (r"micron", "Micron"), (r"hynix|sk hynix", "Hynix"), (r"emulex", "Emulex"),
    (r"qlogic", "Qlogic"), (r"broadcom", "Broadcom"), (r"datalogic", "Datalogic"), (r"utax", "UTAX"), (r"sharp", "Sharp"),
    (r"develop", "Develop"), (r"riso", "Riso"), (r"quantum", "Quantum"), (r"thrustmaster", "Thrustmaster"),
    (r"elgato", "Elgato"), (r"eaton", "Eaton"), (r"wortmann", "Wortmann"), (r"conceptronic", "Conceptronic"),
    (r"lc-?power", "LC-Power"), (r"klevv", "Klevv"), (r"apacer", "Apacer"), (r"barco", "Barco"),
    (r"reiner(?: sct)?", "Reiner"), (r"mitac", "Mitac"), (r"shuttle", "Shuttle"), (r"aqara", "Aqara"),
]
LEAD_RX = [(re.compile(r"^(?:" + p + r")(?![a-z0-9])"), n) for p, n in LEAD]
# brand named later in the title ("Gaming Headset with Microphone Razer RZ04...", "Router TP-Link M7000")
LATE_OK = {"HPE", "Supermicro", "Broadcom", "Quantum", "Razer", "TP-Link", "Kingston", "Seagate", "Western Digital", "Jabra", "StarTech.com", "Toshiba",
           "Ubiquiti", "Samsung", "Epson", "HP", "Canon", "Brother", "Logitech", "Kyocera", "Lexmark", "Xerox",
           "Ricoh", "OKI", "Synology", "QNAP", "Netgear", "Lenovo", "Dell", "Sony", "Microsoft"}
LATE_RX = [(re.compile(r"(?<![a-z0-9])(?:" + p + r")(?![a-z0-9])"), n) for p, n in LEAD if n in LATE_OK and p not in ("hp", "lg")]


def catfix_title_brand(title):
    t = re.sub(r"^private: ", "", title.strip(), flags=re.I).lower().replace("–", "-")
    if re.match(r"(?:compatible|replacement|generic|remanufactured)\b", t):
        return None
    for rx_, n in LEAD_RX:
        if rx_.search(t):
            return n
    t = re.sub(r"\s(?:compatible|fits|works with|suitable|replaces?|replacement)\b.*$", "", t)
    head = " ".join(t.split()[:6])
    # a brand the product is "for" ("Sleeve Case for 15.6in Samsung Galaxy") is the device's maker, not the product's
    hits = {n for rx_, n in LATE_RX for m in [rx_.search(head)] if m and not re.search(r"\bfor (?:\S+ )?$", head[: m.start()])}
    return hits.pop() if len(hits) == 1 else None


def catfix_brand_name(name):
    name = MERGE.get(name, name)
    return RENAME.get(name, name)


if __name__ == "__main__":
    changes, why = [], collections.Counter()
    for p in D["prods"]:
        cur = [NAME[i] for i in p["br"]]
        want = None
        real = [catfix_brand_name(n) for n in cur if n not in JUNK]
        if real:
            want = real[0]
        else:
            want = catfix_title_brand(p["t"])
        cur_final = [catfix_brand_name(n) for n in cur]
        # merges/renames of the term itself are handled at term level; product edits only when the term set changes
        if want is None and not cur:
            why["unbranded:unknown"] += 1
            continue
        if want is None and cur:
            changes.append({"id": p["id"], "from": cur, "to": None})
            why["junk:drop"] += 1
            continue
        if cur and cur_final[0] == want and len(cur) == 1 and cur[0] not in MERGE:
            why["term-level-or-same"] += 1
            continue
        changes.append({"id": p["id"], "from": cur, "to": want})
        why["assign:" + ("new" if not cur else "replace")] += 1
    terms = {
        "merge": {a: b for a, b in MERGE.items() if a in BY},
        "rename": {a: b for a, b in RENAME.items() if a in BY},
        "create": sorted({c["to"] for c in changes if c["to"] and c["to"] not in {catfix_brand_name(n) for n in BY}}),
    }
    json.dump({"terms": terms, "products": changes}, open("brand_plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    print(dict(why), "create", len(terms["create"]), terms["create"])
