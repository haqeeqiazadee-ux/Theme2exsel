"""Check-before-fetch guard (founder 2026-11-26: "check properly so that no data already downloaded gets downloaded again").

Every Icecat / Rainforest / Keepa-weight fetch in this pipeline asks here first. A product already held on this PC is served
from the local copy and never fetched again - but ONLY when the local copy is provably the same product:

  Rainforest (Amazon UK listing), in order:
    1. rainforest_raw/<product_key>.json             (this project's own saved responses; UPI B3. A file saved before B3
                                                      under the EAN is still read when no product_key file exists)
    2. reports/roadmap/phase2/rainforest_qa_cache    (saved product responses; amazon.co.uk only, product.asin must equal
                                                      the key - other markets' text is another language)
    3. reports/roadmap/phase2/rainforest_content     (saved listing content rows, rebuilt into the response shape; the
                                                      listing barcode is taken from the row's own gtin column only, never
                                                      the lookup key; not used for health & beauty, whose pages need the
                                                      safety / ingredient sections that these rows do not hold)
  Icecat, in order (always matched on the EAN or one of its GTINs - never on ASIN alone):
    1. icecat_raw/<product_key>.json                 (own saved responses; a saved miss means Icecat had nothing; the
                                                      pre-B3 <ean>.json is still read when no product_key file exists)
    2. reports/roadmap/phase2/icecat_rich_cache      (rebuilt into the response shape; selected on and GTIN from matched_ean only)
    3. reports/roadmap/phase1/icecat_content         (rebuilt; GTINs from Icecat's own gtin_response only)
    Rebuilt photos carry size 0, so icecat_to_research.py measures each one (cached per URL) before using it.
  Keepa package weight / size (UK, domain 2 only):
    1. keepa_full files on C: and E: (E: is where Set Prices saves its Keepa records)
    2. keepa_full_cache (domain 2)   3. keepa_rich_cache (country UK, package weight only - never item weight)
  media_known(url): True when the Media360 stash already holds that source URL. Available to callers; the publisher does not
  use it (it keeps its own processed-photo cache).

Read-only over every store. Each lookup returns (payload, source) or (None, None). Hits are appended to GUARD_LOG.
"""
import json
import re
import sqlite3
import threading
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).absolute().parent
R = Path("C:/Users/PC/Projects/amazon-dropship-scoring/reports/roadmap")
RF_QA, RF_CONTENT = R / "phase2/rainforest_qa_cache.sqlite", R / "phase2/rainforest_content.sqlite"
IC_RICH, IC_CONTENT = R / "phase2/icecat_rich_cache.sqlite", R / "phase1/icecat_content.sqlite"
MEDIA = R / "phase2/media360_drive_index.sqlite"
KEEPA_DIRS = (Path("E:/t2x-env/moq-run/reports/roadmap/phase2/keepa_full"), R / "phase2/keepa_full")
KEEPA_FULL, KEEPA_RICH = R / "phase2/keepa_full_cache.sqlite", R / "phase2/keepa_rich_cache.sqlite"
GUARD_LOG = HERE / "stash_guard_hits.jsonl"
BEAUTY = re.compile(r"(?i)\b(parfum|perfume|fragrance|eau de (parfum|toilette|cologne)|cologne|cosmetics?|make-?up|shampoo|"
                    r"conditioner|lipstick|lip gloss|nail (polish|varnish)|mascara|foundation|serum|moisturi[sz]er|face cream|"
                    r"body lotion|hand cream|deodorant|antiperspirant|shower gel|hair (dye|colou?r|mask|oil|spray)|skincare|razor|"
                    r"shaving|cleanser|(face|facial|skin) toner|soap|body wash|face wash|sunscreen|sun cream|spf|toothpaste|mouthwash|"
                    r"lotion|bath (oil|salts|bomb)|exfoliat\w*|face mask|eye cream|concealer|(face|makeup|make-up) primer|blush|"
                    r"bronzer|eyeliner|eyeshadow|"
                    r"hair (gel|wax|serum)|beard oil|aftershave|body (spray|mist|butter|scrub))\b")   # widened 2026-11-29 (Codex r1 P2)
_local = threading.local()
_log_lock = threading.Lock()


def _db(path: Path) -> sqlite3.Connection | None:
    cache = getattr(_local, "dbs", None)
    if cache is None:
        cache = _local.dbs = {}
    if path not in cache:
        try:
            cache[path] = sqlite3.connect(f"file:{path}?mode=ro", uri=True) if path.exists() else None
        except sqlite3.Error:
            cache[path] = None
    return cache[path]


def _g13(code) -> str:
    """13-digit form for comparison. A GTIN-14 whose indicator digit is not 0 keeps all 14 digits (Codex r2 P1: cutting it
    made 15012345678900 and 25012345678900 the same key); longer than 14 digits is not a GTIN and gives ''."""
    d = "".join(ch for ch in str(code or "") if ch.isdigit())
    if not d or len(d) > 14:
        return ""
    if len(d) == 14 and d[0] != "0":
        return d
    return d.zfill(13)[-13:]


def uk_listing(link) -> bool:
    """True only when the URL's own host is amazon.co.uk or a subdomain of it (Codex r2 P1: not a substring test)."""
    try:
        host = (urlparse(str(link or "")).hostname or "").lower()
    except ValueError:
        return False
    return host == "amazon.co.uk" or host.endswith(".amazon.co.uk")


def _hit(kind: str, key: str, source: str) -> None:
    try:
        with _log_lock, GUARD_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"kind": kind, "key": key, "source": source}) + "\n")
    except OSError:
        pass   # a full disk must not stop a fetcher


def _j(value, default):
    try:
        return json.loads(value) if isinstance(value, str) and value else (value if value is not None else default)
    except ValueError:
        return default


# ------------------------------------------------------------------------------------------------ Rainforest ---

_index_lock = threading.Lock()
_INDEX: dict = {}


def _layer1_index(kind: str) -> dict:
    """Layer-1 files by identity, built once per process (Codex r5 P1: a listing or Icecat response saved under ANOTHER
    file name must still be found, or it is bought again). rainforest: ASIN -> file, only amazon.co.uk listings whose own
    product.asin is set. icecat: 13-digit GTIN -> file, only saved hits, keyed by Icecat's OWN GTIN list."""
    with _index_lock:
        if kind in _INDEX:
            return _INDEX[kind]
        out: dict = {}
        for path in sorted((HERE / f"{kind}_raw").glob("*.json")):
            try:
                d = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if kind == "rainforest":
                p = d.get("product") or {}
                if p.get("asin") and uk_listing(p.get("link")):
                    out.setdefault(str(p["asin"]), path)
            elif d.get("hit"):
                gi = ((d.get("payload") or {}).get("data") or {}).get("GeneralInfo") or {}
                for g in list(gi.get("GTIN") or []) + [(x or {}).get("GTIN") for x in gi.get("GTINs") or [] if isinstance(x, dict)]:
                    if _g13(g):
                        out.setdefault(_g13(g), path)
        _INDEX[kind] = out
        return out


def _own(kind: str, ean: str, product_key) -> Path:
    """This product's own layer-1 file: <product_key>.json (UPI B3), else the file saved before B3 under the EAN. The
    caller resolved the product through the UPI first; the EAN name is only ever read, never written."""
    if product_key is not None:
        keyed = HERE / f"{kind}_raw" / f"{int(product_key)}.json"
        if keyed.exists():
            return keyed
    return HERE / f"{kind}_raw" / f"{ean}.json"


def rainforest(ean: str, asin: str, product_key=None):
    """(product dict, source) for the Amazon UK listing of this ASIN, or (None, None) when nothing safe is held locally."""
    own = _own("rainforest", ean, product_key)
    if not own.exists() and asin:   # the same listing saved under another EAN's file name (Codex r5 P1)
        other = _layer1_index("rainforest").get(asin)
        if other is not None:
            p = json.loads(other.read_text(encoding="utf-8")).get("product") or {}
            if p.get("asin") == asin and uk_listing(p.get("link")):
                _hit("rainforest", asin, "rainforest_raw_other_file")
                return p, "rainforest_raw"
    if own.exists():
        d = json.loads(own.read_text(encoding="utf-8"))
        p = d.get("product")
        if p:
            # 2026-11-29 (Codex r1 P1): the file name alone proves nothing. Serve it only as the amazon.co.uk listing of the
            # requested ASIN; anything else is a typed miss (the fetchers skip an existing file, so a miss is never re-bought).
            if not uk_listing(p.get("link")):
                return None, "rainforest_raw_other_market"
            if not asin or p.get("asin") != asin:   # Codex r2 P1: no requested ASIN means nothing to prove it against
                return None, "rainforest_raw_other_asin"
            return p, "rainforest_raw"
    if not asin:
        return None, None
    db = _db(RF_QA)
    if db:
        try:
            rows = db.execute("select payload_json from rainforest_qa where asin=? and request_type='product' and domain='amazon.co.uk' "
                              "and http_status=200", (asin,)).fetchall()
        except sqlite3.Error:
            rows = []
        for (payload,) in rows:
            body = _j(payload, {})
            items = body if isinstance(body, list) else [body.get("product")] if isinstance(body, dict) else []
            product = next((x for x in items if isinstance(x, dict) and x.get("asin") == asin
                            and uk_listing(x.get("link"))), None)   # Codex r3 P1: the row's own link must be amazon.co.uk
            if product:
                _hit("rainforest", asin, "rainforest_qa_cache")
                return product, "rainforest_qa_cache"
    db = _db(RF_CONTENT)
    if db:
        try:
            cols = [c[1] for c in db.execute("pragma table_info(rainforest_content)")]
            row = db.execute("select * from rainforest_content where asin=?", (asin,)).fetchone()
        except sqlite3.Error:
            row = None
        if row:
            r = dict(zip(cols, row))
            if not r.get("title") or BEAUTY.search(r.get("title") or ""):
                return None, None   # beauty pages need safety / ingredients the content rows lack: fetch the full listing
            imgs = _j(r.get("images_json"), [])
            specs = _j(r.get("specs_json"), [])
            product = {"asin": asin, "title": r.get("title"), "brand": r.get("brand"),
                       "images": [{"link": i if isinstance(i, str) else (i or {}).get("link")} for i in imgs],
                       "specifications": specs if isinstance(specs, list) else [{"name": k, "value": v} for k, v in (specs or {}).items()],
                       "feature_bullets": _j(r.get("feature_bullets_json"), []), "description": r.get("description"),
                       "gtin": r.get("gtin") or "",          # the listing's own barcode only - never the lookup key
                       "model_number": r.get("model_number"),
                       "link": f"https://www.amazon.co.uk/dp/{asin}", "_rebuilt_from": "rainforest_content"}
            _hit("rainforest", asin, "rainforest_content")
            return product, "rainforest_content"
    return None, None


# ---------------------------------------------------------------------------------------------------- Icecat ---

def _groups(features) -> list[dict]:
    """FeaturesGroups from a cached spec list: whole groups pass through; loose features are grouped by their group id."""
    out, loose = [], {}
    for f in features or []:
        if not isinstance(f, dict):
            continue
        if "Features" in f and "FeatureGroup" in f:
            out.append(f)
        else:
            loose.setdefault(str(f.get("CategoryFeatureGroupID") or f.get("_group") or "Specifications"), []).append(f)
    for i, (k, v) in enumerate(loose.items(), 1):
        out.append({"FeatureGroup": {"Name": {"Value": "Specifications" if len(loose) == 1 else f"Specifications {i}"}}, "Features": v})
    return out


def _icecat_payload(brand, title, gtins, gallery, features, bullets, reasons, multimedia, description, source):
    gal = []
    for g in gallery or []:
        url = g if isinstance(g, str) else (g or {}).get("Pic") or (g or {}).get("url")
        if url and "/img/brand/" not in url:      # brand logos are not product photos
            gal.append({"Pic": url, "PicWidth": 0, "PicHeight": 0})   # sizes unknown: the converter measures each photo
    return {"_rebuilt_from": source, "data": {
        "GeneralInfo": {"Brand": brand or "", "Title": title or "", "ProductName": title or "", "BrandPartCode": "",
                        "GTIN": [g for g in gtins if g], "BulletPoints": {"Values": [b for b in bullets or [] if isinstance(b, str)]},
                        "Description": {"LongDesc": description or "", "LongProductName": ""}, "TitleInfo": {}},
        "Gallery": gal, "FeaturesGroups": _groups(features),
        "ReasonsToBuy": [r for r in reasons or [] if isinstance(r, dict)],
        "Multimedia": [m for m in multimedia or [] if isinstance(m, dict)]}}


def icecat(ean: str, gtins=(), asin: str = "", product_key=None):
    """(response dict, source) for this EAN from Icecat data held locally, (None, 'icecat_raw_miss') when Icecat was already
    asked and had nothing, or (None, None). Matching is on the EAN / its GTINs only; asin is accepted for API compatibility."""
    keys = sorted(({_g13(ean)} | {_g13(g) for g in gtins or ()}) - {""})   # Codex r3 P2: '' never a key
    own = _own("icecat", ean, product_key)
    if own.exists():
        d = json.loads(own.read_text(encoding="utf-8"))
        if d.get("hit"):
            # 2026-11-29 (Codex r1 P1): serve the saved response only when Icecat's own GTIN list names this EAN or one of
            # its GTINs; otherwise it is a typed miss, never a hit that suppresses the fetch for the right product.
            gi = ((d.get("payload") or {}).get("data") or {}).get("GeneralInfo") or {}
            listed = {_g13(x) for x in gi.get("GTIN") or []} | {_g13((x or {}).get("GTIN")) for x in gi.get("GTINs") or []
                                                                  if isinstance(x, dict)}
            if not keys or not (listed & set(keys)):   # Codex r5 P2: no valid requested GTIN proves nothing
                return None, "icecat_raw_other_gtin"
            return d["payload"], d.get("from_cache") or "icecat_raw"
        if d.get("tried"):
            return None, "icecat_raw_miss"
    if not keys:
        return None, None
    index = _layer1_index("icecat")   # the same response saved under another GTIN's file name (Codex r5 P1)
    for k in keys:
        other = index.get(k)
        if other is not None and other != own:
            d = json.loads(other.read_text(encoding="utf-8"))
            _hit("icecat", ean, "icecat_raw_other_file")
            return d["payload"], d.get("from_cache") or "icecat_raw"
    db = _db(IC_RICH)
    if db:
        try:
            cols = [c[1] for c in db.execute("pragma table_info(icecat_rich)")]
            marks = ",".join("?" * len(keys))
            # selected on Icecat's own matched barcode only (Codex r1 P2): the ean column can be the lookup key, so a row
            # chosen by it would carry no GTIN proving the product
            row = db.execute(f"select * from icecat_rich where http_status=200 and matched_ean in ({marks}) "
                             "order by fetched_utc desc", keys).fetchone()
        except sqlite3.Error:
            row = None
        if row:
            r = dict(zip(cols, row))
            payload = _icecat_payload(r.get("brand"), r.get("title"), [_g13(r.get("matched_ean"))],   # Icecat's matched barcode only
                                      _j(r.get("gallery_json"), []), _j(r.get("specs_json"), []), _j(r.get("bullets_json"), []),
                                      _j(r.get("reasons_json"), []), _j(r.get("multimedia_json"), []), r.get("description"),
                                      "icecat_rich_cache")
            _hit("icecat", ean, "icecat_rich_cache")
            return payload, "icecat_rich_cache"
    db = _db(IC_CONTENT)
    if db:
        try:
            cols = [c[1] for c in db.execute("pragma table_info(icecat_products)")]
            for k in keys:
                row = db.execute("select * from icecat_products where ean=? and http_status=200", (k,)).fetchone()
                if not row:
                    continue
                r = dict(zip(cols, row))
                own_gtins = [_g13(x) for x in _j(r.get("gtin_response"), []) if x]   # Icecat's own barcodes only
                if not set(own_gtins) & set(keys):   # Codex r2 P1: the lookup key alone proves nothing
                    continue
                payload = _icecat_payload(r.get("brand"), r.get("title"), own_gtins, _j(r.get("gallery_urls_json"), []),
                                          _j(r.get("specs_json"), []), _j(r.get("bullet_points_json"), []), [], [],
                                          r.get("short_desc"), "icecat_content")
                _hit("icecat", ean, "icecat_content")
                return payload, "icecat_content"
        except sqlite3.Error:
            pass
    return None, None


# ----------------------------------------------------------------------------------------------------- Keepa ---

def keepa_package(asin: str, domain: int = 2):
    """(weight_g, [length_mm, width_mm, height_mm] or None, source) for this ASIN in this Keepa domain (2 = UK) from Keepa data
    already on this PC, or (None, None, None)."""
    if not asin:
        return None, None, None
    held_no_weight = False
    for d in KEEPA_DIRS:
        f = d / f"{asin}_{domain}.json"
        if f.exists():
            data = _j(f.read_text(encoding="utf-8"), {})
            p = (data.get("products") or [data])[0] if isinstance(data, dict) and "products" in data else data
            if isinstance(p, dict) and p.get("packageWeight"):
                dims = [p.get(k) or 0 for k in ("packageLength", "packageWidth", "packageHeight")]
                return p["packageWeight"], dims if all(dims) else None, f"keepa_full files ({d.drive})"
            if isinstance(p, dict) and p.get("asin") == asin:
                held_no_weight = True
    db = _db(KEEPA_FULL)
    if db:
        try:
            row = db.execute("select json from keepa_full where asin=? and domain=?", (asin, domain)).fetchone()
        except sqlite3.Error:
            row = None
        if row:
            p = _j(row[0], {})
            p = (p.get("products") or [p])[0] if isinstance(p, dict) and "products" in p else p
            if isinstance(p, dict) and p.get("packageWeight"):
                dims = [p.get(k) or 0 for k in ("packageLength", "packageWidth", "packageHeight")]
                _hit("keepa", asin, "keepa_full_cache")
                return p["packageWeight"], dims if all(dims) else None, "keepa_full_cache"
    if domain == 2:
        db = _db(KEEPA_RICH)
        if db:
            try:
                row = db.execute("select package_weight_g from keepa_rich where asin=? and country='UK'", (asin,)).fetchone()
            except sqlite3.Error:
                row = None
            try:
                g = float(row[0]) if row and row[0] else 0
            except (TypeError, ValueError):
                g = 0
            if g > 0:
                _hit("keepa", asin, "keepa_rich_cache")
                return g, None, "keepa_rich_cache"
    # Keepa was already asked for this product and has no package weight: asking again returns the same (founder: no re-fetch)
    return None, None, ("held_no_weight" if held_no_weight else None)


# ----------------------------------------------------------------------------------------------------- media ---

def media_known(url: str) -> bool:
    db = _db(MEDIA)
    try:
        return bool(db and url and db.execute("select 1 from known_url where url=?", (url,)).fetchone())
    except sqlite3.Error:
        return False
