"""Build the theme2exsel demo content: 6 departments x 4 products with licence-clean images drawn here
(no supplier, manufacturer or stock imagery; fictional brands). Writes plugin/theme2exsel-core/demo/.

Run: python build/make_demo.py   (needs Pillow). Deterministic: same output every run.
Prints one receipt line.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "plugin" / "theme2exsel-core" / "demo"
SIZE = 800

DEPARTMENTS = [
    ("kitchen-dining", "Kitchen & dining", "Cookware, tableware and storage for busy kitchens.", "#f4e4d4"),
    ("home-office", "Home office", "Desk, paper and lighting essentials for productive work.", "#dfe7f5"),
    ("garden-outdoor", "Garden & outdoor", "Planters, tools and outdoor living.", "#dcefdc"),
    ("tools-hardware", "Tools & hardware", "Hand tools and fixings for trade and DIY.", "#f1ead2"),
    ("health-beauty", "Health & beauty", "Bathroom and personal care for every day.", "#f4dde6"),
    ("sports-travel", "Sports & travel", "Bottles, bags and kit for active days.", "#d9eef0"),
]

# (dept, shape, brand, name, price, colour, attributes)
PRODUCTS = [
    ("kitchen-dining", "mug", "Oakmere", "Stoneware Mug 350 ml, Slate Grey", 8.50, "#5b6573", {"Material": "Stoneware", "Capacity": "350 ml", "Colour": "Slate grey"}),
    ("kitchen-dining", "bottle", "Oakmere", "Glass Oil Bottle 500 ml with Pourer", 11.00, "#a3b18a", {"Material": "Glass, stainless steel", "Capacity": "500 ml"}),
    ("kitchen-dining", "box", "Harbour & Pine", "Bamboo Storage Box with Lid, Medium", 14.95, "#c8a165", {"Material": "Bamboo", "Size": "24 x 16 x 10 cm"}),
    ("kitchen-dining", "pot", "Harbour & Pine", "Enamel Saucepan 18 cm, Cream", 24.00, "#e9dcc3", {"Material": "Enamelled steel", "Diameter": "18 cm"}),
    ("home-office", "lamp", "Brightfold", "LED Desk Lamp with Dimmer, Matt Black", 32.00, "#2d2f36", {"Power": "8 W LED", "Colour": "Matt black"}),
    ("home-office", "book", "Brightfold", "A5 Hardback Notebook, Dot Grid, Navy", 9.25, "#23395d", {"Pages": "192", "Paper": "100 gsm"}),
    ("home-office", "box", "Kestrel Works", "Desk Organiser with Five Compartments", 18.50, "#9aa5b1", {"Material": "Recycled plastic", "Colour": "Light grey"}),
    ("home-office", "mug", "Kestrel Works", "Ceramic Pen Pot, Sage", 7.80, "#9cb59b", {"Material": "Ceramic", "Height": "10 cm"}),
    ("garden-outdoor", "pot", "Greenhollow", "Terracotta Plant Pot 20 cm", 12.00, "#c96f4a", {"Material": "Terracotta", "Diameter": "20 cm"}),
    ("garden-outdoor", "can", "Greenhollow", "Galvanised Watering Can 5 L", 27.50, "#9ea7ad", {"Material": "Galvanised steel", "Capacity": "5 litres"}),
    ("garden-outdoor", "lamp", "Greenhollow", "Solar Garden Lantern, Warm White", 19.95, "#3e4a3d", {"Power": "Solar, 600 mAh", "Light": "Warm white"}),
    ("garden-outdoor", "bag", "Greenhollow", "Reusable Garden Waste Bag 120 L", 9.99, "#4f7942", {"Material": "Woven polypropylene", "Capacity": "120 litres"}),
    ("tools-hardware", "tool", "Kestrel Works", "Claw Hammer 16 oz with Fibreglass Handle", 15.50, "#d35400", {"Head weight": "16 oz", "Handle": "Fibreglass"}),
    ("tools-hardware", "box", "Kestrel Works", "Assorted Wood Screws, 200 Pieces", 8.40, "#7f8c8d", {"Material": "Zinc-plated steel", "Pieces": "200"}),
    ("tools-hardware", "tool", "Kestrel Works", "Steel Tape Measure 5 m", 7.25, "#f1c40f", {"Length": "5 m", "Blade": "19 mm"}),
    ("tools-hardware", "bag", "Kestrel Works", "Canvas Tool Bag 16 in", 29.00, "#6b5b3e", {"Material": "Waxed canvas", "Pockets": "12"}),
    ("health-beauty", "bottle", "Lumen & Co", "Hand Wash 500 ml, Cedar and Bergamot", 6.95, "#8e7f6f", {"Volume": "500 ml", "Scent": "Cedar and bergamot"}),
    ("health-beauty", "bottle", "Lumen & Co", "Body Lotion 300 ml, Unscented", 8.90, "#e8e1d9", {"Volume": "300 ml", "Skin type": "All"}),
    ("health-beauty", "box", "Lumen & Co", "Cotton Face Cloths, Set of Three", 10.50, "#f0f0ea", {"Material": "Organic cotton", "Size": "30 x 30 cm"}),
    ("health-beauty", "mug", "Lumen & Co", "Bamboo Toothbrush Holder", 5.40, "#cdb38b", {"Material": "Bamboo", "Height": "11 cm"}),
    ("sports-travel", "bottle", "Northwake", "Insulated Water Bottle 750 ml, Teal", 18.00, "#1f8a8a", {"Capacity": "750 ml", "Keeps cold": "24 hours"}),
    ("sports-travel", "bag", "Northwake", "Packable Daypack 20 L, Charcoal", 26.00, "#3a3d42", {"Capacity": "20 litres", "Weight": "220 g"}),
    ("sports-travel", "box", "Northwake", "Travel Packing Cubes, Set of Three", 21.50, "#5d7ea8", {"Material": "Recycled polyester", "Pieces": "3"}),
    ("sports-travel", "mug", "Northwake", "Enamel Camping Mug 300 ml", 9.00, "#e7e3d7", {"Material": "Enamelled steel", "Capacity": "300 ml"}),
]


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def shade(rgb, f):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)


def canvas(bg: str):
    im = Image.new("RGB", (SIZE, SIZE), "#ffffff")
    d = ImageDraw.Draw(im)
    # soft floor shadow
    sh = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(sh).ellipse((210, 610, 590, 670), fill=90)
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    im.paste(Image.new("RGB", (SIZE, SIZE), "#d9dde2"), (0, 0), sh)
    return im, d


def draw_shape(shape: str, colour: str, seed: int) -> Image.Image:
    im, d = canvas("#ffffff")
    c = hex_rgb(colour)
    dark, light = shade(c, 0.78), shade(c, 1.15)
    if shape == "mug":
        d.rounded_rectangle((260, 300, 500, 630), radius=28, fill=c)
        d.rectangle((260, 300, 300, 630), fill=light)
        d.arc((450, 380, 580, 540), start=-80, end=80, fill=dark, width=34)
        d.ellipse((260, 282, 500, 330), fill=dark)
    elif shape == "bottle":
        d.rounded_rectangle((300, 300, 500, 640), radius=40, fill=c)
        d.polygon([(330, 300), (470, 300), (430, 220), (370, 220)], fill=c)
        d.rectangle((365, 160, 435, 225), fill=dark)
        d.rectangle((320, 400, 480, 520), fill=light)
    elif shape == "box":
        d.polygon([(220, 360), (400, 290), (580, 360), (400, 430)], fill=light)
        d.polygon([(220, 360), (400, 430), (400, 640), (220, 570)], fill=c)
        d.polygon([(580, 360), (400, 430), (400, 640), (580, 570)], fill=dark)
    elif shape == "pot":
        d.polygon([(250, 330), (550, 330), (510, 630), (290, 630)], fill=c)
        d.rectangle((230, 300, 570, 350), fill=dark)
        if seed % 2 == 0:
            for k in range(5):
                a = math.radians(200 + k * 35)
                d.ellipse((400 + 150 * math.cos(a) - 55, 230 + 120 * math.sin(a) - 30, 400 + 150 * math.cos(a) + 55, 230 + 120 * math.sin(a) + 30), fill="#4f8a4b")
    elif shape == "lamp":
        d.ellipse((300, 600, 500, 650), fill=dark)
        d.line((400, 620, 330, 420), fill=c, width=22)
        d.line((330, 420, 470, 300), fill=c, width=22)
        d.polygon([(430, 260), (560, 330), (520, 380), (400, 320)], fill=c)
        d.ellipse((500, 340, 560, 400), fill="#fff3c4")
    elif shape == "book":
        d.rounded_rectangle((260, 220, 540, 640), radius=12, fill=c)
        d.rectangle((260, 220, 296, 640), fill=dark)
        d.rectangle((500, 220, 512, 640), fill="#d94f4f")
    elif shape == "can":
        d.rounded_rectangle((280, 360, 500, 630), radius=30, fill=c)
        d.line((500, 420, 640, 300), fill=c, width=26)
        d.ellipse((620, 270, 680, 330), fill=dark)
        d.arc((300, 250, 480, 450), start=180, end=360, fill=dark, width=20)
    elif shape == "bag":
        d.rounded_rectangle((250, 320, 550, 640), radius=36, fill=c)
        d.arc((320, 220, 480, 400), start=180, end=360, fill=dark, width=24)
        d.rounded_rectangle((300, 470, 500, 580), radius=18, fill=dark)
    elif shape == "tool":
        if seed % 2:
            d.rounded_rectangle((380, 300, 420, 650), radius=16, fill="#2c3e50")
            d.polygon([(290, 250), (520, 250), (540, 310), (270, 310)], fill=c)
        else:
            d.rounded_rectangle((260, 320, 540, 600), radius=60, fill=c)
            d.ellipse((340, 400, 460, 520), fill=dark)
            d.rectangle((520, 540, 640, 570), fill="#e8e8e8")
    return im


def ean13(base12: str) -> str:
    """EAN-13 from 12 digits (prefix 20-29 is reserved for in-store use, so these never collide with a real product)."""
    digits = [int(c) for c in base12[:12]]
    check = (10 - sum(d * (3 if i % 2 else 1) for i, d in enumerate(digits)) % 10) % 10
    return base12[:12] + str(check)


def make_assets() -> None:
    """A one-page datasheet PDF and a 4-second MP4, both drawn from the demo's own product drawing."""
    (OUT / "documents").mkdir(parents=True, exist_ok=True)
    (OUT / "video").mkdir(parents=True, exist_ok=True)
    img = Image.open(OUT / "images" / "t2x-demo-001-1.jpg").convert("RGB")
    page = Image.new("RGB", (1240, 1754), "white")
    page.paste(img.resize((600, 600)), (320, 260))
    d = ImageDraw.Draw(page)
    d.text((120, 120), "Demo product datasheet - Stoneware Mug 350 ml (fictional brand)", fill="black")
    d.text((120, 960), "Capacity 350 ml | Height 9.5 cm | Diameter 8.5 cm | Dishwasher and microwave safe", fill="black")
    page.save(OUT / "documents" / "t2x-demo-001-datasheet.pdf", "PDF", resolution=150.0)
    frame = OUT / "video" / "_frame.png"
    img.resize((640, 640)).save(frame)
    try:
        import imageio_ffmpeg  # bundled ffmpeg; installed in the build environment
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001
        ff = shutil.which("ffmpeg") or ""
    if not ff:
        raise SystemExit("make_demo: ffmpeg not available (pip install imageio-ffmpeg)")
    subprocess.run([ff, "-y", "-loglevel", "error", "-loop", "1", "-i", str(frame), "-t", "4", "-r", "12",
                    "-vf", "scale=640:640,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart",
                    str(OUT / "video" / "t2x-demo-001.mp4")], check=True)
    frame.unlink()


def main() -> None:
    (OUT / "images").mkdir(parents=True, exist_ok=True)
    depts = []
    for slug, name, desc, bg in DEPARTMENTS:
        im = Image.new("RGB", (SIZE, SIZE), bg)
        first = next(p for p in PRODUCTS if p[0] == slug)
        prod = draw_shape(first[1], first[5], 1)
        im.paste(prod.resize((600, 600)), (100, 100))
        rel = f"images/dept-{slug}.jpg"
        im.save(OUT / rel, "JPEG", quality=82, optimize=True, progressive=True)
        depts.append({"slug": slug, "name": name, "description": desc, "image": rel})

    products = []
    for i, (dept, shape, brand, name, price, colour, attrs) in enumerate(PRODUCTS, start=1):
        sku = f"T2X-DEMO-{i:03d}"
        imgs = []
        for v in range(2):
            im = draw_shape(shape, colour, i + v)
            if v == 1:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            rel = f"images/{sku.lower()}-{v + 1}.jpg"
            im.save(OUT / rel, "JPEG", quality=82, optimize=True, progressive=True)
            imgs.append(rel)
        full = f"{brand} {name}"
        rows = "".join(f"<li><strong>{k}:</strong> {v}</li>" for k, v in attrs.items())
        products.append({
            "sku": sku,
            "name": full,
            "brand": brand,
            "department": dept,
            "regular_price": f"{price:.2f}",
            "stock": 40 + (i * 7) % 60,
            "weight": f"{0.2 + (i % 5) * 0.15:.2f}",
            "short": f"<p>{name}. Demo product: replace it with your own catalogue.</p>",
            "description": f"<p>{full} is part of the theme2exsel demo catalogue. Its picture is a drawing made for the demo, "
                           f"and the brand is fictional.</p><ul>{rows}</ul>",
            "attributes": attrs,
            "images": imgs,
            "gtin": ean13(f"20{i:010d}"),
        })

    # One complete product (T2X-DEMO-001) carries data for EVERY structure-v2 block (BUILD-SPEC §3.7, Codex r12
    # Z26): maker reasons, two spec groups, box contents, questions, similar products (by EAN), a version chip,
    # a datasheet PDF and a demo video - all made here from the demo's own drawing, nothing downloaded.
    make_assets()
    first = products[0]
    first["meta_json"] = {
        "ff_reasons": ["Glazed inside and out for easy cleaning.", "Thick stoneware walls keep drinks warm for longer.",
                       "Dishwasher and microwave safe."],
        "ff_specs": [
            {"group": "Dimensions", "specs": [{"name": "Height", "value": "9.5 cm"}, {"name": "Diameter", "value": "8.5 cm"},
                                              {"name": "Capacity", "value": "350 ml"}]},
            {"group": "Material and care", "specs": [{"name": "Material", "value": "Stoneware"}, {"name": "Finish", "value": "Gloss glaze"},
                                                     {"name": "Dishwasher safe", "value": "Yes"}]},
        ],
        "ff_box_contents": ["1 x Stoneware mug", "1 x Care leaflet"],
        "ff_faq": [{"q": "Is the mug microwave safe?", "a": "Yes, the glaze and body are microwave safe."},
                   {"q": "Does the colour vary between batches?", "a": "Slightly, as each piece is glazed by hand."}],
        "ff_similar": [{"ean": products[k]["gtin"], "why": "Same department"} for k in (3, 7, 23)],
        "ff_m360": {"variants": [{"mpn": products[3]["sku"], "attribute": "Cream enamel version"}]},
        "ff_documents": [{"label": "Product datasheet", "asset": "documents/t2x-demo-001-datasheet.pdf", "meta": "PDF"}],
        "ff_videos": [{"asset": "video/t2x-demo-001.mp4", "title": "Product overview", "lang": "EN"}],
    }

    data = {"version": 1, "departments": depts, "products": products}
    (OUT / "demo.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(json.dumps({"departments": len(depts), "products": len(products), "files": sum(1 for _ in OUT.rglob('*.jpg')) + 1, "bytes": size}))


if __name__ == "__main__":
    main()
