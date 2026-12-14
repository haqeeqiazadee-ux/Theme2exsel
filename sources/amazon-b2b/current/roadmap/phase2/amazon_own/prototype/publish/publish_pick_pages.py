"""Publish the built pick pages into the live theme2exsel WooCommerce store (shop.exsel.ai on Hostinger).

Founder instruction 2026-10-09: update the 68 picks that already exist, create the 66 that do not,
publish all, enquiry-only (no price). Steps, each with a receipt under
reports/pdp_v2_qa/publish_<batch>/:

  1. payloads: one per built page (catalogue/pick_pages_index.json) from the page's own payload -
     title, bullets, description, specs, documents, box contents, reasons, brand, Icecat category
     and the optimised 1600 px gallery images (assets/<ean>/img-NN-1600.jpg);
  2. stage: payloads, images and exsel_pick_worker.php go by SFTP to ~/staging/<batch>/;
  3. backup: a full database export (wp db export | gzip) to ~/backups/ before any write;
  4. dry run of the worker (no write) - stops here with --dry-run;
  5. live run: the worker writes product by product and prints the previous values of every field
     it changes (rollback material) - receipts.jsonl;
  6. verify: every permalink is fetched over HTTPS and must answer 200 with the product's title.

Credentials come from .env.local (WP_SSH_HOST/PORT/USER/PASSWORD_ENVISION) and are never printed.

  python -X utf8 publish/publish_pick_pages.py --dry-run
  python -X utf8 publish/publish_pick_pages.py [--limit N] [--eans E1,E2]
  python -X utf8 publish/publish_pick_pages.py --meta-only [--dry-run]   # ff_* data fields only (2026-10-10)

M10b (2026-11-30): after staging, upi_publish.prepare() resolves each payload's product_key through the UPI, runs the
read-only store census and decides the one listing to update (or create, full mode only, for a resolved product with no
listing); the decided payloads are staged again before the worker runs. upi_decisions.json and receipts carry product_key.
A live run needs the C1e store functions (M0c); a dry run uses the stamp stand-in.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import shlex
import sys
import time
import urllib.request

import paramiko

HERE = pathlib.Path(__file__).resolve().parent
PROTO = HERE.parent
ROOT = PROTO.parents[3]
# The hosting directory retains its original name; WordPress home/siteurl are exsel.shop.
SITE_DIR = "~/domains/shop.exsel.ai/public_html"
SITE_URL = "https://exsel.shop"
STORE = "exsel.shop"   # upi.ent_store.store_code
EVIDENCE = ROOT / "reports" / "pdp_v2_qa"
ADMIN_USER = "1"


def env() -> dict:
    out = {}
    for line in (ROOT / ".env.local").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def largest_jpgs(folder: pathlib.Path) -> list[pathlib.Path]:
    """One JPEG per gallery image, the largest size the media stage made (1600, else 800, else 400):
    an original smaller than 1600 px is never upscaled, so not every image has a 1600 file."""
    best: dict[str, tuple[int, pathlib.Path]] = {}
    for f in folder.glob("img-*-*.jpg"):
        m = re.match(r"(img-\d+)-(\d+)\.jpg$", f.name)
        if m and int(m.group(2)) > best.get(m.group(1), (0, f))[0]:
            best[m.group(1)] = (int(m.group(2)), f)
    return [best[k][1] for k in sorted(best)]


META_FIELDS = ("specs", "documents", "box", "reasons", "faq", "videos", "similar")


def page_extras(r: dict, p: dict) -> dict:
    """The sections the theme renders from ff_faq / ff_videos / ff_similar (2026-10-10).

    faq: the builder's own product questions (build_pdp_v2.publish_faq), store trade questions
    excluded; videos: the manufacturer's https MP4 with its https poster and language, never a
    local file; similar: EANs only - the theme resolves them to published products at render time."""
    if str(PROTO) not in sys.path:
        sys.path.insert(0, str(PROTO))
    import build_pdp_v2 as b  # noqa: PLC0415 - heavy module, imported only when payloads are built
    m = json.loads((ROOT / "reports" / "pdp_v2_qa" / r["ean"] / "media360_internal_payload.json").read_text(encoding="utf-8"))
    specs_json = ((m.get("_raw") or {}).get("icecat") or {}).get("specs_json") or ""
    videos = [{"src": v["src"], "poster": v.get("poster") or "", "title": v.get("title") or "", "lang": v.get("lang") or ""}
              for v in p.get("ff_videos") or [] if str(v.get("src", "")).startswith("https://")]
    similar = [{"ean": s["ean"], "why": s.get("why", "")} for s in p.get("ff_similar") or [] if s.get("ean")]
    return {"faq": b.publish_faq(p, specs_json), "videos": videos, "similar": similar}


def build_payloads(eans: set[str] | None, limit: int, meta_only: bool = False,
                   rights_only: bool = False) -> list[tuple[dict, list[pathlib.Path]]]:
    idx = json.loads((PROTO / "catalogue" / "pick_pages_index.json").read_text(encoding="utf-8"))
    out = []
    for r in idx:
        if eans and r["ean"] not in eans:
            continue
        p = json.loads((PROTO / f"pdp-{r['ean']}-optimized.payload.json").read_text(encoding="utf-8"))
        receipt = json.loads((EVIDENCE / r["ean"] / f"pdp-{r['ean']}-optimized.receipt.json").read_text(encoding="utf-8"))
        attribution = (receipt.get("provenance") or {}).get("attribution") or {}
        if rights_only:
            rights = {}
            if "Amazon" in str(attribution.get("bullets", "")):
                rights["bullets"] = p.get("ff_bullets") or []
            if "Amazon" in str(attribution.get("description", "")):
                rights["description"] = p.get("ff_description") or ""
            if "Amazon" in str(attribution.get("box", "")):
                rights["box"] = p.get("ff_box_contents") or []
            if any("Listing data" in k and "Amazon" in str(v) for k, v in attribution.items()):
                rights["specs"] = "Listing data (Amazon.co.uk capture)"
            if not rights:
                continue
            out.append(({"ean": r["ean"], "asin": r["asin"], "rights": rights}, []))
            if limit and len(out) >= limit:
                break
            continue
        if any("Amazon" in str(value) for value in attribution.values()):
            raise SystemExit(f"ABORT: {r['ean']} has marketplace-attributed fields; rebuild its payload from the corrected source before publishing")
        imgs = [] if meta_only else largest_jpgs(PROTO / "assets" / r["ean"])
        payload = {"ean": r["ean"], "asin": r["asin"], "title": p["title"], "brand": p.get("brand", ""),
                   "category": r.get("category", ""), "bullets": p.get("ff_bullets") or [],
                   "description": p.get("ff_description") or "", "specs": p.get("ff_specs") or [],
                   "documents": p.get("ff_docs") or [], "box": p.get("ff_box_contents") or [],
                   "reasons": p.get("ff_reasons") or [], "images": [f.name for f in imgs], **page_extras(r, p)}
        if meta_only:
            payload = {k: v for k, v in payload.items() if k in ("ean", "asin", "title") + META_FIELDS}
        out.append((payload, imgs))
        if limit and len(out) >= limit:
            break
    return out


class Host:
    def __init__(self, e: dict):
        self.c = paramiko.SSHClient()
        self.c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        self.c.connect(e["WP_SSH_HOST"], port=int(e["WP_SSH_PORT"]), username=e["WP_SSH_USER"],
                       password=e["WP_SSH_PASSWORD_ENVISION"], timeout=30, allow_agent=False, look_for_keys=False)
        self.sftp = self.c.open_sftp()
        self.home = self.run("echo $HOME").strip()

    def run(self, cmd: str, timeout: int = 1800) -> str:
        _, o, e = self.c.exec_command(cmd, timeout=timeout)
        out = o.read().decode("utf-8", "replace")
        err = e.read().decode("utf-8", "replace")
        return out + (("\n[stderr] " + err[-800:]) if err.strip() and not out.strip() else "")

    def mkdirs(self, path: str) -> None:
        self.run(f"mkdir -p {shlex.quote(path)}")

    def put(self, local: pathlib.Path, remote: str) -> None:
        self.sftp.put(str(local), remote)

    def close(self) -> None:
        self.sftp.close()
        self.c.close()


def restage(host, pay_dir: pathlib.Path, remote: str) -> None:
    for pf in sorted(pay_dir.glob("*.json")):
        host.put(pf, f"{remote}/payloads/{pf.name}")


def verify(receipts: list[dict]) -> list[dict]:
    checks = []
    for r in receipts:
        url = r.get("permalink")
        if not url or not r.get("ok"):
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 exsel-publish-verify"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = resp.read().decode("utf-8", "replace")
                status = resp.status
        except Exception as exc:  # noqa: BLE001
            checks.append({"ean": r["ean"], "url": url, "status": getattr(exc, "code", 0), "title_found": False})
            continue
        title = r.get("title_checked", "")
        checks.append({"ean": r["ean"], "url": url, "status": status,
                       "title_found": bool(title) and title.split(" ")[0].lower() in body.lower(),
                       "has_specs": "Product information" in body or "Specifications" in body})
        time.sleep(0.3)
    return checks


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--eans", default="")
    ap.add_argument("--meta-only", action="store_true",
                    help="update only the ff_* data fields of products that already exist: no title, description, image or status write")
    ap.add_argument("--rights-only", action="store_true",
                    help="remove only marketplace-attributed text from existing products; requires matching live values")
    a = ap.parse_args()
    if a.meta_only and a.rights_only:
        ap.error("--meta-only and --rights-only are mutually exclusive")
    batch = "picks_" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EVIDENCE / f"publish_{batch}"
    out_dir.mkdir(parents=True, exist_ok=True)
    items = build_payloads({x for x in a.eans.split(",") if x} or None, a.limit, a.meta_only, a.rights_only)
    if a.rights_only and not items:
        raise SystemExit("ABORT: no rights-attributed products found")
    print(f"{batch} | products {len(items)} | dry_run {a.dry_run} | meta_only {a.meta_only} | rights_only {a.rights_only}", flush=True)

    host = Host(env())
    remote = f"{host.home}/staging/{batch}"
    host.mkdirs(f"{remote}/payloads")
    host.put(HERE / "exsel_pick_worker.php", f"{remote}/exsel_pick_worker.php")
    for payload, imgs in items:
        tmp = out_dir / "payloads" / f"{payload['ean']}.json"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        host.put(tmp, f"{remote}/payloads/{payload['ean']}.json")
        if not a.dry_run and imgs:
            host.mkdirs(f"{remote}/media/{payload['ean']}")
            for f in imgs:
                host.put(f, f"{remote}/media/{payload['ean']}/{f.name}")
    print(f"staged | {len(items)} payloads", flush=True)

    wp = f"cd {SITE_DIR} && wp --user={ADMIN_USER}"
    import upi_publish  # noqa: PLC0415

    host.put(HERE / "upi_listing_census.php", f"{remote}/upi_listing_census.php")
    mode = "rights-only" if a.rights_only else ("meta-only" if a.meta_only else "full")
    pay_dir = out_dir / "payloads"

    def run_census() -> str:   # prepare() has annotated the payloads: stage them, then run the read-only census
        restage(host, pay_dir, remote)
        return host.run(f"{wp} eval-file {shlex.quote(remote + '/upi_listing_census.php')} {shlex.quote(remote)} 2>&1",
                        timeout=1800)

    decisions = upi_publish.prepare(pay_dir, run_census, STORE, mode, not a.dry_run, out_dir)
    restage(host, pay_dir, remote)   # the decided payloads replace the staged ones
    print(f"upi | {upi_publish.summary(decisions)}", flush=True)
    if not a.dry_run:
        host.mkdirs(f"{host.home}/backups")
        bk = f"{host.home}/backups/shop-exsel-ai-{batch}.sql.gz"
        cnf = f"{host.home}/backups/.dump-{batch}.cnf"
        # `wp db export` writes nothing on this host; mysqldump with the site's own credentials, read
        # from wp-config into a 600 option file so the password is never on a command line
        host.run(f"cd {SITE_DIR} && umask 077 && printf '[client]\nuser=%s\npassword=%s\nhost=%s\n' "
                 f"\"$(wp config get DB_USER)\" \"$(wp config get DB_PASSWORD)\" \"$(wp config get DB_HOST)\" > {shlex.quote(cnf)} "
                 f"&& mysqldump --defaults-extra-file={shlex.quote(cnf)} --single-transaction --quick --no-tablespaces "
                 f"\"$(wp config get DB_NAME)\" 2>{shlex.quote(bk)}.err | gzip > {shlex.quote(bk)}; rm -f {shlex.quote(cnf)}",
                 timeout=3600)
        size = host.run(f"stat -c %s {shlex.quote(bk)} 2>/dev/null").strip()
        if not size.isdigit() or int(size) < 1_000_000:
            host.close()
            raise SystemExit(f"ABORT: database backup missing or too small ({size!r}); nothing was written")
        (out_dir / "backup.json").write_text(json.dumps({"path": bk, "bytes": int(size)}), encoding="utf-8")
        print(f"backup | {bk} | {int(size) // 2**20} MB", flush=True)

    raw = host.run(f"{wp} eval-file {shlex.quote(remote + '/exsel_pick_worker.php')} {shlex.quote(remote)}"
                   + (" dry-run" if a.dry_run else "") + (" meta-only" if a.meta_only else "")
                   + (" rights-only" if a.rights_only else "") + " 2>&1", timeout=7200)
    receipts = []
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                receipts.append(json.loads(line))
            except ValueError:
                pass
    (out_dir / "worker_output.txt").write_text(raw, encoding="utf-8")
    titles = {p["ean"]: p.get("title", "") for p, _ in items}
    for r in receipts:
        r["title_checked"] = titles.get(r.get("ean"), "")
    (out_dir / "receipts.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in receipts), encoding="utf-8")
    summary = {"batch": batch, "dry_run": a.dry_run, "rights_only": a.rights_only, "upi": upi_publish.summary(decisions),
               "products": len(items), "receipts": len(receipts),
               "created": sum(1 for r in receipts if r.get("action") == "create"),
               "updated": sum(1 for r in receipts if r.get("action") == "update"),
               "errors": [r for r in receipts if r.get("ok") is False]}
    if not a.dry_run:
        # LiteSpeed serves the page as it was before the write until purged
        summary["cache_purge"] = host.run(f"cd {SITE_DIR} && wp litespeed-purge all 2>&1 | tail -1").strip()[:120]
        checks = verify(receipts)
        (out_dir / "verify.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
        summary["verified_200"] = sum(1 for c in checks if c["status"] == 200)
        summary["verified_title"] = sum(1 for c in checks if c.get("title_found"))
        summary["images_attached"] = sum(r.get("images_attached", 0) for r in receipts)
    host.close()
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "errors"}) + f" | errors {len(summary['errors'])} | {out_dir}")
    for err in summary["errors"][:10]:
        print("  error:", err.get("ean"), err.get("error"))
    return 0 if not summary["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
