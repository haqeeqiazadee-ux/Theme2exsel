"""Build a certified product page for every A5 T0/T1 pick the data supports - one command, N products.

Runs the theme2exsel routine (theme2exsel_page.py) once per distinct ASIN of the cloud fill's
fill_matrix.csv, several at a time, with the per-product stages only: media, poster, meta, build,
nulls (demolition proof that the page omits what it lacks) and bundle. The two stages that do not
depend on the product - the builder self-test and the DMCC negative control over the gate corpus - run
ONCE for the batch at the end, so a batch of 137 pages costs one 5-minute control, not 137.

A pick without an Icecat manufacturer record is not attempted: the builder refuses a page with no
manufacturer content ("ABORT: no Icecat row"), and it is listed as such with the reason. Every product
gets a row in the batch receipt (built / failed / skipped, page path, section counts, stage results).

  python -X utf8 build_pick_pages.py [--jobs 4] [--limit N] [--asins A,B,...]
  -> reports/pdp_v2_qa/batch_<UTC>/batch_receipt.json + pages.csv; pages stay in this folder
     (pdp-<ean>-optimized.html), evidence per EAN under reports/pdp_v2_qa/<ean>/
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import csv
import datetime as dt
import json
import pathlib
import re
import sqlite3
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PICKS = ROOT / "reports" / "media360_coverage" / "t0t1_fill_2026-10-08" / "fill_matrix.csv"
ICECAT = ROOT / "reports" / "roadmap" / "phase2" / "icecat_rich_cache.sqlite"
EVIDENCE = ROOT / "reports" / "pdp_v2_qa"
PY = [sys.executable, "-X", "utf8"]
SKIP = ["self-test", "control", "lighthouse"]          # product-independent: run once per batch
BUILD_LINE = re.compile(r"sections=(\d+) specs=(\d+)/(\d+)g images=(\d+) faq=(\d+) video=(\d+) docs=(\d+)")


def load_picks() -> list[dict]:
    """One row per distinct ASIN, keeping every market and tier it was picked in (T0 before T1)."""
    by_asin: dict[str, dict] = {}
    for r in csv.DictReader(PICKS.open(encoding="utf-8", newline="")):
        d = by_asin.setdefault(r["asin"], {"asin": r["asin"], "markets": [], "tiers": [], "tier_rank": 9999,
                                           "brand": r.get("brand", ""), "query": r.get("query", "")})
        d["markets"].append(r["market"])
        d["tiers"].append(r["tier"])
        d["tier_rank"] = min(d["tier_rank"], int(r.get("tier_rank") or 9999))
    return sorted(by_asin.values(), key=lambda d: (min(d["tiers"]), d["tier_rank"], d["asin"]))


def icecat_eans(asins: list[str]) -> dict[str, str]:
    """asin -> the GTIN Icecat matched for it (the record the builder will use)."""
    con = sqlite3.connect(f"file:{ICECAT.as_posix()}?mode=ro", uri=True)
    q = ",".join("?" * len(asins))
    out = {a: (m or e or "") for a, e, m in con.execute(f"SELECT asin, ean, matched_ean FROM icecat_rich WHERE asin IN ({q})", asins)}
    con.close()
    return out


def _routine(ident: str, timeout: int) -> tuple[int, str]:
    cmd = PY + ["theme2exsel_page.py", "--id", ident, "--source", "media360-internal",
                "--evidence", str(EVIDENCE), "--skip", *SKIP]
    try:
        r = subprocess.run(cmd, cwd=str(HERE), capture_output=True, timeout=timeout)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + "\n" + (r.stderr or b"").decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -9, "TIMEOUT"


MIN_FREE_BYTES = 600 * 1024 * 1024    # C: runs near full on this machine; never build into the last 600 MB


def disk_ok(waits: int = 10) -> bool:
    import shutil
    for _ in range(waits):
        if shutil.disk_usage(HERE).free >= MIN_FREE_BYTES:
            return True
        time.sleep(60)
    return False


def run_one(pick: dict, timeout: int) -> dict:
    t0 = time.time()
    if not disk_ok():
        return {**pick, "rc": -1, "seconds": 0.0, "ean": "", "stages": {}, "page": "", "status": "skipped_disk",
                "reason": f"less than {MIN_FREE_BYTES // 2**20} MB free on the build drive for 10 minutes"}
    rc, out = _routine(pick["asin"], timeout)
    if "has no identity.ean" in out and pick.get("icecat_ean"):
        # the identity index does not map this ASIN; the Icecat record names its GTIN, and the
        # reader resolves by GTIN. A GTIN that resolves to a DIFFERENT ASIN is refused (wrong product).
        rc2, out2 = _routine(pick["icecat_ean"], timeout)
        got = re.search(r"-> ean=\d+ asin=(\S+)", out2)
        if got and got.group(1) not in (pick["asin"], "-"):
            out = out + f"\nREFUSED GTIN retry: {pick['icecat_ean']} resolves to asin {got.group(1)}, not {pick['asin']}"
        else:
            rc, out = rc2, out2 + "\n(retried by Icecat GTIN)"
    row = {**pick, "rc": rc, "seconds": round(time.time() - t0, 1)}
    m = re.search(r"-> ean=(\d+)", out)
    row["ean"] = m.group(1) if m else ""
    stages = dict(re.findall(r"^\s{2}(\w[\w-]*)\s+(ok|FAIL|skipped)\b", out, re.M))
    row["stages"] = stages
    b = BUILD_LINE.search(out)
    if b:
        row.update(dict(zip(("sections", "specs", "spec_groups", "images", "faq", "videos", "docs"), map(int, b.groups()))))
    page = HERE / f"pdp-{row['ean']}-optimized.html" if row["ean"] else None
    row["page"] = page.name if page and page.exists() and stages.get("build") == "ok" else ""
    row["status"] = "built" if row["page"] and stages.get("nulls") == "ok" else ("built_nulls_fail" if row["page"] else "failed")
    if row["status"] == "failed":
        tail = [ln.strip() for ln in out.splitlines() if ln.strip() and ("ABORT" in ln or "Error" in ln or "FAIL" in ln)]
        row["reason"] = (tail[-1] if tail else out.strip().splitlines()[-1] if out.strip() else "no output")[:240]
    (EVIDENCE / "_batch_logs").mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "_batch_logs" / f"{pick['asin']}.log").write_text(out, encoding="utf-8")
    return row


def write_index() -> int:
    """catalogue/pick_pages_index.json: every built pick page (EAN, ASIN, title, brand, Icecat
    category, first gallery image, page file) - the source of the 'Similar products on this site'
    section, which offers only products that have a page of their own."""
    picks = load_picks()
    eans = icecat_eans([p["asin"] for p in picks])
    out = []
    for p in picks:
        ean = eans.get(p["asin"])
        page = HERE / f"pdp-{ean}-optimized.html" if ean else None
        payload = HERE / f"pdp-{ean}-optimized.payload.json" if ean else None
        if not page or not page.exists() or not payload.exists():
            continue
        try:
            d = json.loads(payload.read_text(encoding="utf-8"))
            meta = json.loads((HERE / "catalogue" / "icecat_meta" / f"{ean}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        img = f"assets/{ean}/img-01-400.webp"
        out.append({"ean": ean, "asin": p["asin"], "title": d.get("title", ""), "brand": d.get("brand", ""),
                    "category": ((meta.get("category") or {}).get("name") or ""), "page": page.name,
                    "image": img if (HERE / img).exists() else ""})
    target = HERE / "catalogue" / "pick_pages_index.json"
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    write_review_index(out)
    return len(out)


def write_review_index(rows: list[dict]) -> None:
    """picks_index.html beside the pages: every built page as a card, grouped by Icecat category,
    for review in a browser (not a store page; no prices, no claims)."""
    import html as _h
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["category"] or "Uncategorised", []).append(r)
    parts = []
    for cat in sorted(groups, key=lambda c: (-len(groups[c]), c)):
        cards = "".join(
            f'<a class="c" href="{_h.escape(r["page"])}">'
            + (f'<img src="{_h.escape(r["image"])}" alt="" loading="lazy" width="160" height="160">' if r["image"] else '<span class="ph"></span>')
            + f'<b>{_h.escape(r["brand"])}</b><span>{_h.escape(r["title"][:110])}</span><small>{_h.escape(r["asin"])} · {_h.escape(r["ean"])}</small></a>'
            for r in sorted(groups[cat], key=lambda r: (r["brand"].lower(), r["title"])))
        parts.append(f'<section><h2>{_h.escape(cat)} <small>{len(groups[cat])}</small></h2><div class="g">{cards}</div></section>')
    doc = f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pick pages ({len(rows)})</title><style>
body{{margin:0;font:15px/1.4 system-ui,sans-serif;background:#f6f7f8;color:#111}}header{{background:#131921;color:#fff;padding:14px 20px}}
main{{max-width:1280px;margin:0 auto;padding:12px 16px}}h2{{font-size:18px;margin:22px 0 10px}}h2 small{{color:#666;font-weight:400}}
.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}}
.c{{display:flex;flex-direction:column;gap:4px;background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px;text-decoration:none;color:#111}}
.c:hover{{border-color:#007185}}.c img,.ph{{width:100%;height:160px;object-fit:contain;background:#fafafa;display:block}}
.c b{{font-size:13px;color:#007185}}.c span{{font-size:13px}}.c small{{color:#777;font-size:11px}}</style></head>
<body><header><b>fairfields.shop</b> &middot; built product pages for the A5 T0/T1 picks &middot; {len(rows)} pages</header>
<main>{''.join(parts)}</main></body></html>"""
    (HERE / "picks_index.html").write_text(doc, encoding="utf-8")


def batch_controls() -> dict:
    out = {}
    for label, cmd, to in (("self_test", PY + ["build_pdp_v2.py", "--self-test"], 900),
                           ("negative_control", PY + ["negative_control_rev5.py", "--jobs", "10"], 5400)):
        r = subprocess.run(cmd, cwd=str(HERE), capture_output=True, timeout=to)
        text = (r.stdout or b"").decode("utf-8", "replace")
        key = "SELF-TEST" if label == "self_test" else "NEGATIVE CONTROL"
        out[label] = {"rc": r.returncode, "line": next((l.strip() for l in text.splitlines() if key in l), "")[:240]}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--asins", default="")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per product")
    ap.add_argument("--no-controls", action="store_true")
    ap.add_argument("--index-only", action="store_true", help="write catalogue/pick_pages_index.json and stop")
    ap.add_argument("--rebuild", action="store_true",
                    help="pages already built: skip media (cached) and rebuild + re-prove, e.g. after the index changed")
    a = ap.parse_args()
    if a.index_only:
        print(f"index | {write_index()} pages -> catalogue/pick_pages_index.json")
        return 0
    if a.rebuild:
        SKIP.append("media")
    picks = load_picks()
    if a.asins:
        want = {x.strip() for x in a.asins.split(",") if x.strip()}
        picks = [p for p in picks if p["asin"] in want]
    have = icecat_eans([p["asin"] for p in picks])
    todo = [{**p, "icecat_ean": have[p["asin"]]} for p in picks if p["asin"] in have]
    skipped = [{**p, "status": "skipped_no_icecat",
                "reason": "no Icecat manufacturer record: the builder refuses a page without manufacturer content"}
               for p in picks if p["asin"] not in have]
    if a.limit:
        todo = todo[:a.limit]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EVIDENCE / f"batch_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"batch {stamp} | picks {len(picks)} | to build {len(todo)} | skipped (no Icecat) {len(skipped)} | jobs {a.jobs}", flush=True)
    rows: list[dict] = []
    with futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for fut in futures.as_completed([pool.submit(run_one, p, a.timeout) for p in todo]):
            row = fut.result()
            rows.append(row)
            print(f"  [{len(rows):3d}/{len(todo)}] {row['status']:<17} {row['asin']} {row.get('ean', ''):<14} "
                  f"{row['seconds']:6.1f}s sections={row.get('sections', '-')} images={row.get('images', '-')} "
                  f"docs={row.get('docs', '-')} {row.get('reason', '')[:90]}", flush=True)
    receipt_index = write_index()
    print(f"index | {receipt_index} pages -> catalogue/pick_pages_index.json", flush=True)
    controls = {} if a.no_controls else batch_controls()
    all_rows = sorted(rows, key=lambda r: (min(r["tiers"]), r["tier_rank"])) + skipped
    counts = {s: sum(1 for r in all_rows if r["status"] == s) for s in sorted({r["status"] for r in all_rows})}
    receipt = {"stamp": stamp, "picks": len(picks), "counts": counts, "controls": controls,
               "skipped_stages_per_product": SKIP, "rows": all_rows}
    (out_dir / "batch_receipt.json").write_text(json.dumps(receipt, indent=1, default=str), encoding="utf-8")
    cols = ["status", "asin", "ean", "markets", "tiers", "tier_rank", "brand", "page", "sections", "specs", "spec_groups",
            "images", "faq", "videos", "docs", "seconds", "reason"]
    with (out_dir / "pages.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in all_rows:
            w.writerow({**r, "markets": "|".join(r["markets"]), "tiers": "|".join(r["tiers"])})
    print(f"done | {counts} | controls {json.dumps(controls)} | {out_dir}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
