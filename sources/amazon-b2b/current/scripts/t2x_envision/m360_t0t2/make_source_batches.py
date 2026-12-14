"""Split the staged Icecat/Rainforest research (founder 2026-11-26) into page batches of up to 50 (outside the repo).

    python -X utf8 make_source_batches.py <staging folder> <first batch number>

Creates C:/q/wt-m360b1/reports/envision_bestseller_b2b/20261126_t3_b<N>/ with research_raw/ (copied), selection.json,
SOURCE.md, brand_domains.json (the brand-page domains Icecat names, plus the Icecat/Amazon source hosts, for brands the
gapfill tool does not define itself), empty text_rules.json, and categories.json (assign_cats.py). One line out.

UPI B3 (30 Nov 2026): the staged research files are research_raw/<kind>/<product_key>.json (icecat_to_research.py,
rainforest_to_research.py). They are copied under the same name; a product's queue row (selection.json) is found by the
EAN its own manufacturer payload carries, never by the file name.
"""
import json
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).absolute().parent
ROOT = Path("C:/q/wt-m360b1/reports/envision_bestseller_b2b")
SIZE = 50
NOTE = """# Source note: UK T3 products the brand sites would not serve (founder 2026-11-26)

Founder instruction: "Use rainforest, icecat or other sources for the missing 582 products".
These pages were built from:
- Icecat (licensed manufacturer content feed, account fairfields): identity = Icecat lists the supplier EAN for the
  brand's part; photos are Icecat's manufacturer images (500 px or more on the short edge); reasons cite the brand page
  URL Icecat records, else the Icecat product page.
- Rainforest (Amazon UK listing data, prepaid credits) where Icecat has no record: identity = listing barcode, supplier
  part number, or exact name + size (not for colour-variant brands); text never names Amazon; photos come from the
  supplier's own record (Qogita), because the publisher refuses Amazon-hosted photos and documents.
Converters: C:/q/m360_t0t2/icecat_to_research.py, rainforest_to_research.py. Raw records: icecat_raw/, rainforest_raw/.
"""


def reg(host: str) -> str:
    parts = host.lower().split(".")
    return ".".join(parts[-3:]) if parts[-2] in ("co", "com", "org") and len(parts) > 2 else ".".join(parts[-2:])


def main() -> int:
    stage, n = Path(sys.argv[1]), int(sys.argv[2])
    rem = {str(r["ean"]): r for r in json.loads((HERE / __import__("os").environ.get("QUEUE_FILE", "t3_uk_remaining.json")).read_text(encoding="utf-8"))}
    keys = sorted(p.stem for p in (stage / "research_raw" / "manufacturer").glob("*.json"))
    for k in keys:   # every staged payload is checked before anything is written: no half-built batch to block a re-run
        for sub in ("manufacturer", "m360_facts", "gapfill"):
            if not json.loads((stage / "research_raw" / sub / f"{k}.json").read_text(encoding="utf-8")).get("upi"):
                raise SystemExit(f"research_raw/{sub}/{k}.json has no UPI; re-run the converter (never guessed)")
    made = []
    for i in range(0, len(keys), SIZE):
        chunk = keys[i:i + SIZE]
        b = ROOT / f"20261126_t3_b{n}"
        # 2026-11-29: an EMPTY existing folder is allowed - new batches are pre-created as junctions onto S: (C: is low on
        # space). A folder with anything in it is still refused, so a built batch is never overwritten.
        if b.exists() and any(b.iterdir()):
            raise SystemExit(f"{b} exists; nothing more written")
        doms = defaultdict(set)
        sel = []
        for e in chunk:
            for sub in ("manufacturer", "m360_facts", "gapfill"):
                (b / "research_raw" / sub).mkdir(parents=True, exist_ok=True)
                shutil.copy2(stage / "research_raw" / sub / f"{e}.json", b / "research_raw" / sub / f"{e}.json")
            m = json.loads((stage / "research_raw" / "manufacturer" / f"{e}.json").read_text(encoding="utf-8"))
            g = json.loads((stage / "research_raw" / "gapfill" / f"{e}.json").read_text(encoding="utf-8"))
            sel.append({**rem[str(m["ean"])], "upi": m["upi"]})   # queue row found by the payload's EAN attribute
            for u in [d["href"] for d in m.get("documents") or []] + [r["url"] for r in g.get("reasons") or []] + m.get("source_urls", []):
                h = urlparse(u or "").hostname
                if h:
                    doms[m["brand"]].add(reg(h))
        (b / "brand_domains.json").write_text(json.dumps({k: sorted(v) for k, v in doms.items()}, indent=1), encoding="utf-8")
        (b / "selection.json").write_text(json.dumps(sel, ensure_ascii=False, indent=1), encoding="utf-8")
        (b / "text_rules.json").write_text("[]", encoding="utf-8")
        (b / "SOURCE.md").write_text(NOTE, encoding="utf-8")
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "assign_cats.py"), str(b)], check=True,
                       stdout=open(b / "ops_cats.json", "w", encoding="utf-8"))
        subprocess.run([sys.executable, "-X", "utf8", str(HERE / "strip_builtin.py"), str(b)], check=True, stdout=subprocess.DEVNULL)
        made.append((b.name, len(chunk)))
        n += 1
    print(json.dumps({"batches": made}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
