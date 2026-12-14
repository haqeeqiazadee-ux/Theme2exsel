"""Publish an explicit product list onto envision-connect.com through the same worker as the exsel.shop picks.

Founder 2026-11-06: picture-perfect pages for the Bestseller B2B list. Reuses exsel_pick_worker.php, the content gates
in build_pdp_v2 (scrub_text, spec_name_allowed, is_clean) and live_ops.take_backup; publish_pick_pages.py is tied to
exsel.shop's built page files, this driver takes a batch folder of source JSON instead. Prices, stock, weight and
dimensions are never written. Every field the worker changes comes back with its previous value in receipts.jsonl.
M10b (2026-11-30): before the worker runs, upi_publish.prepare() resolves each payload's product_key through the UPI, runs
the read-only store census and decides the one listing to update (or create, for a resolved product with no listing);
everything else is refused. upi_decisions.json and every receipt carry product_key. A live run needs the C1e store
functions (M0c); a dry run uses the stamp stand-in.

  python -X utf8 publish/publish_envision_batch.py build  <batch_dir>   # gates + images, no network write
  python -X utf8 publish/publish_envision_batch.py dry    <batch_dir>   # stage + worker dry run on the host
  python -X utf8 publish/publish_envision_batch.py live   <batch_dir>   # backup, write (new pages PRIVATE), purge
Controller 2026-11-30: a live run always holds - a new page is created PRIVATE and goes public only through the page gate
(scripts/t2x_envision/m360_t0t2/release_passed.py). --hold is accepted and changes nothing; any other flag is refused.

<batch_dir> holds batch.json (the product list), manufacturer/<ean>.json and icecat/<ean>.json.
Credentials come from .env.local through live_theme_sync.client() and are never printed.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import re
import shlex
import sys
import tarfile
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
PROTO = HERE.parent
ROOT = PROTO.parents[3]
sys.path[:0] = [str(HERE), str(PROTO), str(ROOT / "scripts" / "t2x_envision")]

SITE_DIR = "~/domains/xtreme-sols.com/public_html"
STORE = "envision-connect.com"   # upi.ent_store.store_code
WP = "wp --user=1 --skip-plugins=one-click-demo-import"
MAX_EDGE = 1600
MIN_EDGE = 500
MAX_IMAGES = 8
BANNED_HOSTS = ("amazon.", "media-amazon", "ssl-images-amazon", "ebayimg")
IMAGE_CACHE = pathlib.Path("S:/q/m360_image_cache")   # processed photos by URL hash, shared by every batch build
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def fact_picks(spec_rows: list[dict], wanted: list[str]) -> list[dict]:
    """Key-fact tiles: the first spec row whose name contains each wanted term, in the batch's order."""
    out, used = [], set()
    for term in wanted:
        for row in spec_rows:
            name = row["name"]
            if term.lower() in name.lower() and name not in used:
                out.append({"name": name, "value": row["value"]})
                used.add(name)
                break
    return out[:6]


def icecat_source(path: pathlib.Path) -> dict:
    """The fields the page uses from one saved Icecat row; specs keep Icecat's own group names."""
    if not path.exists():
        return {}
    row = json.loads(path.read_text(encoding="utf-8"))

    def load(key: str):
        value = row.get(key)
        return json.loads(value) if isinstance(value, str) and value else (value or [])

    groups: dict[str, list[dict]] = {}
    for spec in load("specs_json"):
        feature = (spec.get("Feature") or {}).get("Name", {}).get("Value", "")
        value = str(spec.get("PresentationValue") or "").strip()
        group = str(spec.get("_group") or spec.get("GroupName") or "Specifications")
        if feature and value:
            groups.setdefault(group, []).append({"name": feature, "value": value})
    reasons = [r.get("Value", "") if isinstance(r, dict) else str(r) for r in load("reasons_json")]
    docs, videos = [], []
    for media in load("multimedia_json"):
        url = str(media.get("URL") or "")
        if media.get("IsVideo") and url.startswith("https://") and re.search(r"\.mp4(\?|$)", url, re.I):
            videos.append({"src": url, "title": media.get("Description") or "", "lang": (media.get("Language") or "").lower()})
        elif "pdf" in str(media.get("ContentType")).lower() and url.startswith("https://"):
            size = int(media.get("Size") or 0)
            meta = f"PDF, {size / 1048576:.1f} MB" if size else "PDF"
            if str(media.get("Language") or "EN").upper() in ("", "EN", "EN_GB", "EN_US", "INT"):
                docs.append({"label": str(media.get("Description") or "Document")[:80], "href": url, "meta": meta})
    return {"bullets": load("bullets_json"), "specs": [{"group": g, "specs": s} for g, s in groups.items()],
            "documents": docs[:8], "videos": videos[:3], "reasons": reasons,
            "images": [{"url": u, "alt": ""} for u in load("gallery_json")], "source_urls": ["Icecat product data"]}


def merge_sources(primary: dict, extra: dict) -> dict:
    merged = dict(primary)
    for key, value in extra.items():
        if not merged.get(key):
            merged[key] = value
    return merged


def strip_marks(text: str) -> str:
    """The gate's normaliser turns ™ into the letters TM, which reads as a typo on the page."""
    return re.sub(r"[™®†‡*]+", "", text)


def without_facts(groups: list[dict], facts: list[dict]) -> list[dict]:
    """The theme prints key-fact attributes as their own "Product details" group; do not list them twice."""
    shown = {(f["name"], f["value"]) for f in facts}
    out = []
    for group in groups:
        rows = [r for r in group["specs"] if (r["name"], r["value"]) not in shown]
        if rows:
            out.append({"group": group["group"], "specs": rows})
    return out


def gate_texts(texts: list, scrub, dropped: list) -> list[str]:
    kept = []
    for text in texts or []:
        clean = scrub(strip_marks(str(text))).strip()
        if clean:
            kept.append(clean)
        else:
            dropped.append(str(text)[:120])
    return kept


def tidy_spec(name: str, value: str) -> tuple[str, str]:
    """Same fact, in a form the theme's number gate can bind: metric only, a range as a measure, a rare unit in the row name."""
    if name in ("Weight", "Dimensions"):
        name = f"Product {name.lower()}"     # the theme's "Weight" row is the packed shipping weight, a different number
    value = re.sub(r"\s*\([^()]*(?:ft²|\"|″|\boz\b|\blb\b|°F)[^()]*\)", "", value).strip()
    value = re.sub(r"^(\d+)\s+to\s+(\d+)\s*%(.*)$", r"\1 - \2%\3", value)
    value = re.sub(r"^(-?\d+)\s+to\s+(-?\d+)\s*°C$", r"\1 - \2 °C", value)
    value = value.replace("®", "").replace("™", "").replace("PCIe ", "PCI Express ")
    if name == "PCI Express Revision":
        value = re.sub(r"(\d\.\d)", r"PCI Express \1", value)
    value = re.sub(r"^Zen (\d)$", r"Zen, \1th generation", value)
    value = re.sub(r"^Precision Boost (\d)$", r"Precision Boost version \1", value)
    value = re.sub(r"^(\d+) x (\d+) resolution$", r"\1 x \2", value)
    value = re.sub(r"^(\d+ x \d+) @ (\d+)Hz$", r"\1, \2 Hz", value)
    value = re.sub(r"^(\d+) x (\d+) \(DL/UL MU-MIMO\)$", r"\1 x \2 MU-MIMO", value)
    value = re.sub(r"^Capacitive, (\d+) points multi-touch$", r"Capacitive, \1 x multi-touch points", value)
    value = re.sub(r"^Intel UHD Graphics (\d+)$", r"Intel UHD Graphics, model \1", value)
    ports = re.fullmatch(r"(\d+) \((\d+) PoE\+\) \((.+)\)", value)
    if ports:
        return name, f"{ports.group(1)} x RJ45 ({ports.group(2)} x PoE+), {ports.group(3)}"
    sfp = re.fullmatch(r"(\d+) \((\d+G)\)", value)
    if sfp:
        return name, f"{sfp.group(1)} x SFP ({sfp.group(2)})"
    humid = re.fullmatch(r"(\d+ - \d+%) (noncondensing)", value)
    if humid:
        return f"{name} ({humid.group(2)})", humid.group(1)
    per_radio = re.fullmatch(r"(\d+) per Radio", value)
    if per_radio:
        return f"{name} per radio", per_radio.group(1)
    unit = re.fullmatch(r"([\d.,]+)\s*(Mpps|dBi|dBm|nits|IOPS|MT/s|m²)", value)
    if unit:
        return f"{name} ({unit.group(2)})", unit.group(1)
    return name, value


def gate_specs(groups: list, reviewed: set, gates, dropped: dict) -> tuple[list[dict], list[dict]]:
    flat, out = [], []
    for group in groups or []:
        rows = []
        for row in group.get("specs") or []:
            name, value = str(row.get("name", "")).strip(), str(row.get("value", "")).strip()
            if not name or not value:
                continue
            if not gates.spec_name_allowed(name) and name.lower() not in reviewed:
                dropped["spec_names"].append(name)
            elif not gates.is_clean(value):
                dropped["spec_values"].append(f"{name}: {value}"[:120])
            else:
                shown_name, shown_value = tidy_spec(name, value)
                rows.append({"name": shown_name, "value": shown_value})
        if rows:
            out.append({"group": str(group.get("group") or "Specifications"), "specs": rows})
            flat += rows
    return out, flat


def gate(item: dict, source: dict, reviewed: set) -> tuple[dict, dict]:
    """Every page string through the certified gates. Returns the payload and what each gate removed."""
    import build_pdp_v2 as gates  # noqa: PLC0415 - heavy module, only the build step needs it

    dropped: dict[str, list] = {"bullets": [], "spec_names": [], "spec_values": [], "faq": [], "box": [], "reasons": []}
    bullets = gate_texts(source.get("bullets"), gates.scrub_text, dropped["bullets"])
    spec_groups, flat = gate_specs(source.get("specs"), reviewed, gates, dropped)
    faq = []
    fixes = item.get("faq_fix") or {}
    for row in source.get("faq") or []:
        question = str(row.get("q", "")).strip()
        answer = gates.scrub_text(strip_marks(str(fixes.get(question, row.get("a", ""))))).strip()
        if question and answer and gates.is_clean(question):
            faq.append({"q": question, "a": answer})
        else:
            dropped["faq"].append(question[:120])
    skip_docs = tuple(item.get("skip_documents") or ())
    documents = [d for d in source.get("documents") or [] if str(d.get("href", "")).startswith("https://")
                 and not any(h in d["href"] for h in BANNED_HOSTS) and not str(d.get("label", "")).startswith(skip_docs or ("\0",))]
    videos = [{"src": v["src"], "title": v.get("title", ""), "lang": v.get("lang", "")} for v in source.get("videos") or []
              if re.match(r"https://.*\.mp4(\?|$)", str(v.get("src", "")), re.I) and not any(h in v["src"] for h in BANNED_HOSTS)]
    facts = fact_picks(flat, item.get("facts", []))
    payload = {
        "ean": item["ean"], "asin": item["sku"], "title": item["title"], "brand": item["brand"], "bullets": bullets,
        "description": gates.scrub_text(strip_marks(str(item.get("description") or source.get("description") or ""))).strip(),
        "specs": without_facts(spec_groups, facts), "documents": documents,
        "box": gate_texts(source.get("box"), gates.scrub_text, dropped["box"]),
        "reasons": gate_texts(source.get("reasons"), gates.scrub_text, dropped["reasons"]), "faq": faq,
        "videos": videos[:int(item.get("max_videos", 3))],
        "similar": [{"ean": e} for e in item.get("similar", [])], "facts": facts,
        "category_ids": item["category_ids"], "seo": item.get("seo") or {}, "enquiry_only": bool(item.get("create")),
    }
    return payload, dropped


# Founder 2026-11-26: "use Amazon photos for the remaining 280, I never stopped you from using Amazon data". A batch that
# carries allow_amazon_images.json may take product photos from Amazon's image CDN (they are downloaded, resized and
# uploaded to the store's own media library, never hot-linked). Documents, videos and other batches keep the full ban.
AMAZON_IMAGE_HOSTS = ("https://m.media-amazon.com/images/I/", "https://images-na.ssl-images-amazon.com/images/I/")
ALLOW_AMAZON_IMAGES = {"on": False}
STANDING_AMAZON_IMAGES = HERE / "standing_permissions" / "allow_amazon_images.json"


def amazon_images_allowed(batch: pathlib.Path | None = None) -> bool:
    """Founder 2026-12-02 made the Amazon-photo permission standing: the standing file (with the founder's words) allows it
    for every build; the per-batch marker of 2026-11-26 still works. A missing or empty standing file is not a permission."""
    try:
        standing = json.loads(STANDING_AMAZON_IMAGES.read_text(encoding="utf-8"))
        if isinstance(standing, dict) and standing.get("permission") == "standing" and standing.get("founder_words_2026-12-02"):
            return True
    except (OSError, ValueError):
        pass
    return bool(batch is not None and (batch / "allow_amazon_images.json").exists())


def fetch_image(url: str, dest_dir: pathlib.Path, index: int) -> dict:
    from PIL import Image, ImageOps  # noqa: PLC0415

    amazon_ok = ALLOW_AMAZON_IMAGES["on"] and url.startswith(AMAZON_IMAGE_HOSTS)
    if any(h in url for h in BANNED_HOSTS) and not amazon_ok:
        return {"url": url, "ok": False, "why": "banned host"}
    # Founder 2026-11-26 "no data already downloaded gets downloaded again": a photo is downloaded and resized once; a rebuild
    # (or another batch with the same photo) reuses the processed file from the shared cache instead of fetching it again.
    key = hashlib.sha1(url.encode("utf-8")).hexdigest()
    cached, meta = IMAGE_CACHE / f"{key}.jpg", IMAGE_CACHE / f"{key}.json"
    try:
        if cached.exists() and meta.exists():
            info = json.loads(meta.read_text(encoding="utf-8"))
            data = cached.read_bytes()
            if isinstance(info, dict) and info.get("url") == url and hashlib.sha256(data).hexdigest() == info.get("sha256"):
                name = f"img-{index:02d}-1600.jpg"
                (dest_dir / name).write_bytes(data)
                return {"url": url, "ok": True, "file": name, "size": info["size"], "bytes": len(data),
                        "sha256": info["sha256"], "cached": True}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass   # a damaged cache entry is ignored: the photo is fetched fresh below and the entry rewritten
    try:
        # Without an Accept header the Micron asset host answers with a format Pillow cannot read
        raw = b""
        # cherry.de answers 403 to the full Chrome user agent and 200 to a plain one (2026-11-14), so a 403 retries once
        for agent in (UA, "Mozilla/5.0"):
            req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": "image/jpeg,image/png,*/*"})
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    raw = resp.read()
                break
            except urllib.error.HTTPError as exc:
                if exc.code != 403 or agent != UA:
                    raise
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
        if max(img.size) < MIN_EDGE:
            return {"url": url, "ok": False, "why": f"too small {img.size}"}
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            canvas = Image.new("RGB", rgba.size, (255, 255, 255))
            canvas.paste(rgba, mask=rgba.split()[-1])
            img = canvas
        else:
            img = img.convert("RGB")
        img.thumbnail((MAX_EDGE, MAX_EDGE), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=86, optimize=True, progressive=True)
        data = buf.getvalue()
    except Exception as exc:  # noqa: BLE001 - one bad image must not stop the batch; it is recorded
        return {"url": url, "ok": False, "why": f"{type(exc).__name__}: {exc}"[:160]}
    name = f"img-{index:02d}-1600.jpg"
    (dest_dir / name).write_bytes(data)
    try:   # atomic: write beside, then replace, so a reader never sees a half-written photo under a valid entry
        IMAGE_CACHE.mkdir(parents=True, exist_ok=True)
        tmp = cached.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, cached)
        tmpm = meta.with_suffix(f".{os.getpid()}.tmp")
        tmpm.write_text(json.dumps({"url": url, "size": list(img.size), "sha256": hashlib.sha256(data).hexdigest()}), encoding="utf-8")
        os.replace(tmpm, meta)
    except OSError:   # a full cache disk must not stop a build; leave no half-written temp files behind
        for leftover in IMAGE_CACHE.glob(f"{key}.*.tmp"):
            try:
                leftover.unlink()
            except OSError:
                pass
    return {"url": url, "ok": True, "file": name, "size": list(img.size), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def build_images(item: dict, source: dict, batch: pathlib.Path) -> tuple[list, dict, list]:
    media = batch / "media" / item["ean"]
    media.mkdir(parents=True, exist_ok=True)
    for old in media.glob("img-*.jpg"):
        old.unlink()
    wanted = (source.get("images") or []) if not item.get("images") else item["images"]
    skip = set(item.get("skip_images") or [])
    images, alts, seen, log = [], {}, set(), []
    for image in wanted:
        if len(images) >= MAX_IMAGES:
            break
        if image["url"] in skip:
            continue
        res = fetch_image(image["url"], media, len(images) + 1)
        log.append(res)
        if res.get("ok") and res["sha256"] not in seen:
            seen.add(res["sha256"])
            images.append(res["file"])
            alts[res["file"]] = image.get("alt") or ""
    return images, alts, log


def research_path(batch: pathlib.Path, sub: str, item: dict, required: bool = False) -> pathlib.Path:
    """<batch>/<sub>/<product_key>.json for a UPI-B3 batch (batch.json carries product_key), else the pre-B3 <ean>.json.
    A B3 item never falls back to an EAN-named file; a required B3 file that is missing stops the build."""
    key = item.get("product_key")
    path = batch / sub / f"{key if key else item['ean']}.json"
    if key and required and not path.exists():
        raise SystemExit(f"ABORT: {sub}/{key}.json (product_key of {item['ean']}) is missing; nothing built")
    return path


def build(batch: pathlib.Path) -> int:
    ALLOW_AMAZON_IMAGES["on"] = amazon_images_allowed(batch)
    spec = json.loads((batch / "batch.json").read_text(encoding="utf-8"))
    reviewed = {n.lower() for n in spec.get("reviewed_spec_names", [])}
    out_dir = batch / "payloads"
    out_dir.mkdir(exist_ok=True)
    report = []
    for item in spec["products"]:
        ean = item["ean"]
        maker_path = research_path(batch, "manufacturer", item, required=True)
        maker = json.loads(maker_path.read_text(encoding="utf-8")) if maker_path.exists() else {}
        source = merge_sources(maker, icecat_source(research_path(batch, "icecat", item)))
        for key in ("bullets", "description", "box", "faq"):
            if item.get(key):
                source[key] = item[key]
        payload, dropped = gate(item, source, reviewed)
        images, alts, log = build_images(item, source, batch)
        payload["images"], payload["image_alts"], payload["replace_images"] = images, alts, bool(images)
        (out_dir / f"{ean}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        report.append({"ean": ean, "title": item["title"], "sources": source.get("source_urls"), "bullets": len(payload["bullets"]),
                       "spec_rows": sum(len(g["specs"]) for g in payload["specs"]), "facts": payload["facts"], "images": len(images),
                       "documents": len(payload["documents"]), "videos": len(payload["videos"]), "box": len(payload["box"]),
                       "faq": len(payload["faq"]), "reasons": len(payload["reasons"]), "desc_chars": len(payload["description"]),
                       "dropped": dropped, "image_log": log})
        print(f"{ean} specs {report[-1]['spec_rows']} namedrop {len(dropped['spec_names'])} valdrop {len(dropped['spec_values'])} "
              f"imgs {len(images)} docs {len(payload['documents'])} vid {len(payload['videos'])} bul {len(payload['bullets'])} "
              f"faq {len(payload['faq'])} box {len(payload['box'])} desc {len(payload['description'])} facts {len(payload['facts'])}")
    (batch / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def run(client, cmd: str, timeout: int = 1800) -> str:
    _, out, err = client.exec_command(cmd, timeout=timeout)
    text = out.read().decode("utf-8", "replace")
    tail = err.read().decode("utf-8", "replace")
    return text + (("\n[stderr] " + tail[-800:]) if tail.strip() and not text.strip() else "")


def put_tar(client, remote: str, entries: list[tuple[pathlib.Path, str]]) -> str:
    """Tar stream over the exec channel: SFTP drops connections on this host."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for path, arcname in entries:
            tar.add(path, arcname=arcname)
    stdin, out, _ = client.exec_command(f"mkdir -p {shlex.quote(remote)} && tar xzf - -C {shlex.quote(remote)} && echo staged", timeout=900)
    stdin.channel.sendall(buf.getvalue())
    stdin.channel.shutdown_write()
    if "staged" not in out.read().decode("utf-8", "replace"):
        raise SystemExit("ABORT: staging failed; nothing was written")
    return remote


def stage(client, batch: pathlib.Path, name: str) -> str:
    home = run(client, "echo $HOME").strip()
    return put_tar(client, f"{home}/staging/{name}", [(HERE / "exsel_pick_worker.php", "exsel_pick_worker.php"),
                                                     (batch / "payloads", "payloads"), (batch / "media", "media")])


def census(client, batch: pathlib.Path, name: str) -> str:
    """M10b: the read-only store census of every annotated payload (upi_listing_census.php); returns its raw output."""
    home = run(client, "echo $HOME").strip()
    remote = put_tar(client, f"{home}/staging/{name}_census", [(HERE / "upi_listing_census.php", "upi_listing_census.php"),
                                                              (batch / "payloads", "payloads")])
    return run(client, f"cd {SITE_DIR} && {WP} eval-file {shlex.quote(remote + '/upi_listing_census.php')} {shlex.quote(remote)} 2>&1")


def verify(receipts: list[dict]) -> list[dict]:
    checks = []
    for rec in receipts:
        url = rec.get("permalink")
        if not url:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                body, status = resp.read().decode("utf-8", "replace"), resp.status
        except Exception as exc:  # noqa: BLE001 - recorded per URL
            checks.append({"ean": rec.get("ean"), "url": url, "status": getattr(exc, "code", 0), "error": str(exc)[:120]})
            continue
        checks.append({"ean": rec.get("ean"), "url": url, "status": status,
                       "sections": sorted(set(re.findall(r'id="(frommaker|description|videos|specs|docs|box|faq|similar)"', body))),
                       "amazon_cdn": bool(re.search(r"media-amazon|ssl-images-amazon", body))})
        time.sleep(0.3)
    return checks


def claim_run_folder(batch: pathlib.Path, *, clock=None, sleep=None, attempts: int = 10) -> pathlib.Path:
    """Exclusively claim a UTC-second run name, waiting across collisions."""
    clock = clock if clock is not None else lambda: dt.datetime.now(dt.timezone.utc)
    sleep = sleep if sleep is not None else time.sleep
    for attempt in range(attempts):
        now = clock()
        out_dir = batch / "publish" / ("envision_" + now.strftime("%Y%m%dT%H%M%SZ"))
        try:
            out_dir.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            if attempt + 1 < attempts:
                sleep(1 - now.microsecond / 1_000_000)
        else:
            return out_dir
    raise SystemExit("ABORT: could not claim a new publish run folder; nothing published")


def publish(batch: pathlib.Path, dry: bool, hold: bool = False) -> int:
    out_dir = claim_run_folder(batch)
    name = out_dir.name
    import live_ops  # noqa: PLC0415
    import live_theme_sync  # noqa: PLC0415

    import upi_publish  # noqa: PLC0415

    # written first, so a live run that dies before its receipts is still the newest live run (m360_t0t2/batch_runs.py)
    (out_dir / "mode.json").write_text(json.dumps({"dry_run": dry, "hold": hold}), encoding="utf-8")
    client = live_theme_sync.client()
    decisions = upi_publish.prepare(batch / "payloads", lambda: census(client, batch, name), STORE, "full", not dry, out_dir)
    remote = stage(client, batch, name)
    summary: dict = {"batch": name, "dry_run": dry, "hold": hold, "upi": upi_publish.summary(decisions)}
    if not dry:
        summary["backup"] = live_ops.take_backup(client)
        if summary["backup"].get("verdict") != "PASS":
            client.close()
            raise SystemExit(f"ABORT: backup did not verify; nothing was written: {summary['backup']}")
    raw = run(client, f"cd {SITE_DIR} && {WP} eval-file {shlex.quote(remote + '/exsel_pick_worker.php')} {shlex.quote(remote)}"
                      + (" dry-run" if dry else "") + (" hold" if hold else "") + " 2>&1", timeout=3000)
    (out_dir / "worker_output.txt").write_text(raw, encoding="utf-8")
    receipts = []
    for line in raw.splitlines():
        if line.strip().startswith("{"):
            try:
                receipts.append(json.loads(line))
            except ValueError:
                pass
    (out_dir / "receipts.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in receipts), encoding="utf-8")
    summary.update(receipts=len(receipts), created=sum(r.get("action") == "create" for r in receipts),
                   updated=sum(r.get("action") == "update" for r in receipts),
                   errors=[{"ean": r.get("ean"), "product_key": r.get("product_key"), "error": r.get("error")}
                           for r in receipts if r.get("ok") is False])
    if not dry:
        summary["cache_purge"] = run(client, f"cd {SITE_DIR} && {WP} litespeed-purge all 2>&1 | tail -1").strip()[:120]
        # a held page is private: a guest fetch is a 404 by design, so record the URLs for the post-release guest scan
        checks = ([{"ean": r.get("ean"), "url": r.get("permalink"), "status": "held_private"} for r in receipts
                   if r.get("permalink")] if hold else verify(receipts))
        (out_dir / "verify.json").write_text(json.dumps(checks, indent=1), encoding="utf-8")
        summary["verified_200"] = sum(c.get("status") == 200 for c in checks)
    client.close()
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "backup"}, ensure_ascii=False)[:900], out_dir)
    return 1 if summary["errors"] else 0


def main() -> int:
    mode, batch = sys.argv[1], pathlib.Path(sys.argv[2])
    if mode == "build":
        return build(batch)
    if mode in ("dry", "live"):
        extra = set(sys.argv[3:]) - {"--hold"}
        if extra:
            raise SystemExit(f"ABORT: unknown option(s) {sorted(extra)}; nothing done")
        return publish(batch, mode == "dry", hold=mode == "live")
    raise SystemExit(__doc__)


if __name__ == "__main__":
    sys.exit(main())
