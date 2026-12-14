import json
import classify as K
final = json.load(open('final_plan.json', encoding='utf-8'))
slugs = {c['slug'] for c in K.D['cats']}
SLUG = {"PC Cases": "pc-cases", "Optical Drives": "optical-drives", "External Hard Drives": "external-hard-drives-storage",
        "External SSDs": "external-ssds-storage", "NAS & Network Storage": "nas-network-storage",
        "Laptop & Tablet Accessories": "laptop-tablet-accessories", "Mouse Pads & Wrist Rests": "mouse-pads-wrist-rests",
        "Privacy Filters": "privacy-filters-peripherals", "Mesh Wi-Fi, Extenders & Powerline": "mesh-wifi-extenders-powerline",
        "Racks & Cabinets": "racks-cabinets-networking", "IP Cameras": "ip-cameras", "Network Controllers & Gateways": "network-controllers-gateways",
        "Labels & Tapes": "labels-tapes", "Paper & Photo Media": "paper-photo-media", "Server Parts & Accessories": "server-parts-accessories",
        "Batteries": "batteries-power-ups", "Games & Consoles": "games-consoles", "Health & Beauty": "health-beauty",
        "Mobile Phones": "mobile-phones", "Graphics Tablets": "graphics-tablets", "Warranty & Care Packs": "warranty-care-packs"}
new_cats = {}
for k, v in K.LEAF.items():
    if isinstance(v, tuple):
        key = K.catfix_leaf_id(k)
        s = SLUG[v[1]]
        assert s not in slugs, s
        new_cats[key] = {"parent": v[0], "name": v[1], "slug": s}
cat_rename = {30033: "Docking Stations & Hubs", 30117: "Phones & VoIP", 26881: "Access Points", 26812: "Accessories (PC)",
              26831: "External SSDs (old)", 27137: "Wireless Access Points (old)", 26878: "Whole-Home Mesh Wi-Fi",
              26875: "UPS Units", 26879: "Wide Flat Panel Displays", 26874: "Transfer Units", 27189: "Printer Accessories (old)"}
moves = [[m['id'], m['to'], m['from']] for m in final]
image_copy = sorted({(c, K.catfix_leaf_id(k)) for c, k in K.LEGACY.items() if k})
menu = {"26842": 29930, "26846": 30106, "26815": 30181, "26838": 30192, "26834": 30310, "26843": 29820}
bp = json.load(open('brand_plan.json', encoding='utf-8'))
inp = {"new_cats": new_cats, "cat_rename": cat_rename, "moves": moves, "image_copy": [list(x) for x in image_copy], "menu": menu,
       "brand_create": bp['terms']['create'], "brand_rename": bp['terms']['rename'],
       "brand_set": [[c['id'], c['to']] for c in bp['products']]}
json.dump(inp, open('apply_input.json', 'w', encoding='utf-8'), ensure_ascii=False)
print({k: len(v) for k, v in inp.items()})
