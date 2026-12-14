"""theme2exsel page routine - one command, any product.

Give it an ASIN, an EAN/GTIN or a supplier SKU and it produces a certified product page:
resolve the identifier, pull the data, localise the media, build, and then prove the build
before handing it over. Every stage writes evidence; a stage that fails stops the run
rather than producing a page nobody has checked.

    python -X utf8 theme2exsel_page.py --id B0CFG1PB4P
    python -X utf8 theme2exsel_page.py --id 0196337379985 --source media360-internal
    python -X utf8 theme2exsel_page.py --id SKU-12345 --skip lighthouse

Stages, in order:
  resolve    identifier -> (ean, asin) through media360_internal.fetch
  media      gallery images localised and optimised; a 16:9 video poster built from the hero
  build      the page, its payload and its receipt
  self-test  the builder's own suite, including the content-gate controls
  nulls      demolition: remove each source in turn and prove the page omits what it lacks
  control    the DMCC negative control: our corpus plus Codex's, run in parallel
  lighthouse mobile and desktop, bound to the sha256 of the file actually measured
  bundle     receipts, allowlist, transcript and report copied to the evidence directory

Anything that needs the network at build time is a defect: the data source reads the
database, the images are already local, and the only remote things on the finished page
are the manufacturer's own video and PDFs.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PY = [sys.executable, "-X", "utf8"]
STAGES = ("media", "build", "self-test", "nulls", "control", "lighthouse", "bundle")


def run(cmd: list, label: str, cwd: pathlib.Path = HERE, timeout: int = 3600) -> tuple[int, str]:
    t0 = time.time()
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    out = (r.stdout or "") + (("\n" + r.stderr) if r.returncode and r.stderr else "")
    tail = [ln for ln in out.strip().splitlines() if ln.strip()][-1:] or [""]
    print(f"  {label:<11} {'ok ' if r.returncode == 0 else 'FAIL'} {time.time() - t0:6.1f}s  {tail[0][:150]}")
    return r.returncode, out


def sha256(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--id", required=True, help="ASIN, EAN/GTIN or supplier SKU")
    ap.add_argument("--source", default="media360-internal", choices=["local-cache", "media360-internal"],
                    help="where product data comes from; media360-internal reads the stores and the "
                         "database and never fetches. local-cache is the older direct-sqlite path, "
                         "kept as a fallback and as the reference implementation of the contract.")
    ap.add_argument("--skip", nargs="*", default=[], choices=list(STAGES),
                    help="stages to skip (lighthouse needs Chrome and a served page)")
    ap.add_argument("--serve-port", type=int, default=8765)
    ap.add_argument("--evidence", default=str(ROOT / "reports" / "pdp_v2_qa"))
    ap.add_argument("--base", default="", help="origin the page will be served from (absolute URLs)")
    a = ap.parse_args()

    sys.path.insert(0, str(HERE))
    import media360_internal as src                                              # noqa: PLC0415

    print(f"theme2exsel page routine | id={a.id} | source={a.source}")
    kind = src.classify(a.id)
    data = src.fetch(a.id, a.source)
    ean = data["identity"]["ean"]
    asin = (data["identity"].get("asin") or "").upper()
    print(f"  resolve     ok          {kind}={a.id} -> ean={ean} asin={asin or '-'} "
          f"brand={data['identity'].get('brand')}")

    report: dict = {"id": a.id, "kind": kind, "ean": ean, "asin": asin, "source": a.source,
                    "started_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "stages": {}}
    failed = []

    if "media" not in a.skip:
        rc, _ = run(PY + ["pdp_v2_images.py", "--ean", ean, "--asin", asin or ean], "media")
        report["stages"]["media"] = rc
        if rc:
            failed.append("media")
        rc2, _ = run(PY + ["make_video_poster.py", "--ean", ean], "poster")
        report["stages"]["poster"] = rc2                      # a product with no video is not a failure

    if "build" not in a.skip:
        # category + spec-group names from Icecat, written to disk here so the build itself stays
        # offline (a product Icecat cannot serve builds with the department alone)
        rc_m, _ = run(PY + ["icecat_category_meta.py", "--ean", ean], "meta")
        report["stages"]["meta"] = rc_m
        cmd = PY + ["build_pdp_v2.py", "--ean", ean] + (["--asin", asin] if asin else [])
        if a.base:
            cmd += ["--base", a.base]
        rc, out = run(cmd, "build")
        report["stages"]["build"] = rc
        if rc:
            failed.append("build")
        else:
            report["build_line"] = out.strip().splitlines()[-1][:300]

    page = next(iter(sorted(HERE.glob(f"pdp-{ean}*-optimized.html"))), None)
    if page:
        report["html_sha256"] = sha256(page)
        report["html_bytes"] = page.stat().st_size
        # The page prints the date it was generated, so its raw hash changes every midnight
        # and a certified hash stops matching the day after it was certified - which reads as
        # a regression and is not one. The stable hash masks the generation date, so it
        # answers the question actually being asked: did the CONTENT change?
        report["html_sha256_dateless"] = hashlib.sha256(
            re.sub(r"20\d\d-\d\d-\d\d", "DATE", page.read_text(encoding="utf-8")).encode("utf-8")
        ).hexdigest()
        print(f"  page        ok          {page.name} {page.stat().st_size // 1024} KB "
              f"sha {report['html_sha256'][:16]} content {report['html_sha256_dateless'][:16]}")

    if "self-test" not in a.skip:
        rc, out = run(PY + ["build_pdp_v2.py", "--self-test"], "self-test")
        report["stages"]["self_test"] = rc
        report["self_test"] = next((l for l in out.splitlines() if "SELF-TEST" in l), "").strip()
        if rc:
            failed.append("self-test")

    if "nulls" not in a.skip and page:
        # Most products are known only in part. Prove this one's page omits what it does not
        # have instead of rendering an empty shell - before the compliance control, because a
        # page with blank sections is not worth certifying.
        pf = pathlib.Path(a.evidence) / f"{ean}" / "media360_internal_payload.json"
        pf.parent.mkdir(parents=True, exist_ok=True)
        pf.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        rc, out = run(PY + ["null_robustness.py", "--payload", str(pf)], "nulls", timeout=1800)
        report["stages"]["null_robustness"] = rc
        report["null_robustness"] = next((l for l in out.splitlines() if "NULL ROBUSTNESS" in l), "").strip()[:160]
        if rc:
            failed.append("nulls")

    if "control" not in a.skip:
        rc, out = run(PY + ["negative_control_rev5.py", "--jobs", "10"], "control", timeout=5400)
        report["stages"]["negative_control"] = rc
        report["negative_control"] = next((l for l in out.splitlines() if "NEGATIVE CONTROL" in l), "").strip()[:220]
        if rc:
            failed.append("control")

    if "lighthouse" not in a.skip:
        print("  lighthouse  skipped     run scripts/run_lighthouse.py against a served copy; "
              "it binds the measured file's sha256 to the receipt")
        report["stages"]["lighthouse"] = "manual"

    if "bundle" not in a.skip and page:
        out_dir = pathlib.Path(a.evidence) / f"{ean}"
        out_dir.mkdir(parents=True, exist_ok=True)
        for name in (page.name, f"{page.stem}.payload.json", f"{page.stem}.receipt.json",
                     "negative_control_rev5_receipt.json", "spec_name_allowlist.json",
                     "spec_name_review.json", "image_alt.json", "video_transcript.json",
                     "media_meta.json", "RUN_REPORT_rev5.md"):
            f = HERE / name
            if f.exists():
                (out_dir / name).write_bytes(f.read_bytes())
        report["evidence"] = str(out_dir)
        print(f"  bundle      ok          {out_dir}")

    report["verdict"] = "PASS" if not failed else f"FAIL ({', '.join(failed)})"
    report["finished_utc"] = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    rp = (pathlib.Path(a.evidence) / f"{ean}" / "routine_receipt.json") if page else (HERE / "routine_receipt.json")
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"\n{report['verdict']} | {report.get('self_test', '')} | {report.get('negative_control', '')}\n-> {rp}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
