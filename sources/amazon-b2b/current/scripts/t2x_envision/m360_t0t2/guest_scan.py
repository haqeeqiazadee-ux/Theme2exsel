"""Guest render scan of a T0-T2 batch's live pages (read-only; outside the repo). Run through via_uk.py (the store refuses
this PC's own address).

    via_uk.py guest_scan.py <batch folder>

For each page in the newest live publish run's verify.json: v2 template present, no staff panel, off-site links in the
product content, source-note wording, enquiry button, section headings. Writes <batch>/ops/live_scan.json; one line out.

Controller ruling R43 addendum (3 Dec 2026): a missing "From the manufacturer" block does NOT block a page (skip-if-absent). It is
REPORTED (ops/enrichment_missing_segments.json, "missing_mfr" in the output line) as enrichment work. Every other flag
(template missing, staff panel, off-site link, fetch error) still blocks.
"""
import html as H
import json
import pathlib
import re
import sys
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # via_uk.py runs this file with runpy
import batch_runs  # noqa: E402

NOTE = re.compile(r"(?i)\b(per the|as stated|according to|listed (on|in)|footnote|the manufacturer (says|states)|"
                  r"\(uk page\)|spec sheet says|source:)")


MFR_SEGMENT = "From the manufacturer"


def blocking(row: dict) -> bool:
    """True when a scanned page must stay private. The manufacturer block is deliberately NOT a blocking flag (R43 addendum)."""
    return bool(row.get("error") or not row.get("v2") or row.get("staff") or row.get("offsite"))


def missing_segments(rows: list[dict]) -> list[dict]:
    """Report-only list of pages published without the optional manufacturer block (enrichment work)."""
    return [{"ean": r["k"], "missing": MFR_SEGMENT} for r in rows if not r.get("error") and r.get("v2") and not r.get("mfr")]


def main() -> int:
    batch = pathlib.Path(sys.argv[1])
    run, _ = batch_runs.latest_live_receipts(batch)
    try:
        rows = json.loads((batch / "publish" / run / "verify.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"ABORT: newest live run {run} has unreadable verify.json; nothing done") from exc
    if not isinstance(rows, list) or not rows:
        raise SystemExit(f"ABORT: newest live run {run} has no verify rows; nothing done")
    out = []
    for v in rows:
        url = v["url"] + "?nocache=t0t2scan"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130"})
        try:
            page = urllib.request.urlopen(req, timeout=90).read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            out.append({"k": v["ean"], "error": type(exc).__name__})
            continue
        main_part = page.split('class="pdp', 1)[-1].split("<footer", 1)[0]
        links = re.findall(r'<a[^>]+href="(https?://[^"]+)"', main_part)
        offsite = [u for u in links if "envision-connect.com" not in u]
        text = H.unescape(re.sub(r"<[^>]+>", " ", main_part))
        out.append({
            "k": v["ean"], "v2": 'class="pdp' in page, "mfr": MFR_SEGMENT in page,
            "staff": bool(re.search(r"m360[-_]staff|t2x-staff|Staff only", page)),
            "offsite": len(offsite), "offsite_hosts": sorted({re.sub(r"^https?://([^/]+).*$", r"\1", u) for u in offsite}),
            "notes": sorted({m.group(0) for m in NOTE.finditer(text)}),
            "enquiry": bool(re.search(r"(?i)ask for a quote|enquir", page)),
            "heads": [H.unescape(re.sub(r"<[^>]+>", "", h)).strip() for h in re.findall(r"<h2[^>]*>(.*?)</h2>", page, re.S)],
        })
    (batch / "ops").mkdir(exist_ok=True)
    (batch / "ops" / "live_scan.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r["k"] for r in out if blocking(r)]
    miss = missing_segments(out)
    (batch / "ops" / "enrichment_missing_segments.json").write_text(json.dumps(miss, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pages": len(out), "bad": bad, "missing_mfr": [m["ean"] for m in miss],
                      "notes": sorted({n for r in out for n in r.get("notes", [])})}))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
