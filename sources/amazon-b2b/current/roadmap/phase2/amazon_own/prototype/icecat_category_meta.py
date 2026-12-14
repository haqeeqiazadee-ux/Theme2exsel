"""Icecat category and spec-group names for one product, written to disk for the page builder.

The Icecat rich cache flattened FeaturesGroups away and kept only the numeric
CategoryFeatureGroupID per spec row, and it holds no category name at all. The page builder must
not touch the network, so this pre-step (run by the theme2exsel routine before `build`) asks the
Icecat live API once per product - free under the subscription, the same credentials the cache
fetcher uses - and writes `catalogue/icecat_meta/<ean>.json`:

  {"ean", "category": {"id", "name"}, "groups": {"<CategoryFeatureGroupID>": {"name", "sort"}}, "fetched_utc"}

A product the API cannot serve (403 brand, 404) writes the same file with `category: null` and
no groups, so the builder's behaviour is explicit either way. Credentials come from .env.local
(ICECAT_USERNAME, ICECAT_API_ACCESS_TOKEN, ICECAT_CONTENT_ACCESS_TOKEN) and are never printed.

  python -X utf8 icecat_category_meta.py --ean 4718937630554
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT_DIR = HERE / "catalogue" / "icecat_meta"
ENDPOINT = "https://live.icecat.biz/api"


def load_env() -> None:
    path = ROOT / ".env.local"
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def fetch(ean: str, lang: str = "en") -> tuple[int, dict]:
    url = ENDPOINT + "?" + urllib.parse.urlencode({"UserName": os.environ.get("ICECAT_USERNAME", ""), "lang": lang, "GTIN": ean})
    req = urllib.request.Request(url, headers={"api_token": os.environ.get("ICECAT_API_ACCESS_TOKEN", ""),
                                               "content_token": os.environ.get("ICECAT_CONTENT_ACCESS_TOKEN", "")})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as exc:
        return exc.code, {}
    except (urllib.error.URLError, ValueError, OSError):
        return 0, {}


def meta_from(data: dict) -> dict:
    info = (data.get("GeneralInfo") or {}).get("Category") or {}
    name = ((info.get("Name") or {}).get("Value") or "").strip()
    groups = {}
    for g in data.get("FeaturesGroups") or []:
        gid = str(g.get("ID") or "")
        gname = (((g.get("FeatureGroup") or {}).get("Name") or {}).get("Value") or "").strip()
        if gid and gname:
            try:
                sort = int(g.get("SortNo") or 0)
            except ValueError:
                sort = 0
            groups[gid] = {"name": gname, "sort": sort}
    general = data.get("GeneralInfo") or {}
    ti = general.get("TitleInfo") or {}
    local = ti.get("GeneratedLocalTitle")
    titles = {"product_name": str(general.get("ProductName") or "").strip(),
              "brand_part_code": str(general.get("BrandPartCode") or "").strip(),
              "generated_int": str(ti.get("GeneratedIntTitle") or "").strip(),
              "generated_local": str((local or {}).get("Value") if isinstance(local, dict) else (local or "")).strip()}
    return {"category": {"id": str(info.get("CategoryID") or ""), "name": name} if name else None, "groups": groups,
            "titles": titles}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ean", required=True)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    ean = "".join(ch for ch in a.ean if ch.isdigit())
    if not ean:
        raise SystemExit("ABORT: --ean must be digits")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"{ean}.json"
    if out.exists() and not a.force:
        meta = json.loads(out.read_text(encoding="utf-8"))
        if "titles" in meta or meta.get("http_status") != 200:   # a cache written before titles were kept is refetched
            print(f"meta cached | {ean} | category={meta.get('category') and meta['category']['name']} | groups={len(meta.get('groups') or {})}")
            return 0
    load_env()
    if not os.environ.get("ICECAT_USERNAME"):
        raise SystemExit("ABORT: ICECAT_USERNAME missing")
    status, data = fetch(ean, a.lang)
    meta = {"ean": ean, "http_status": status, "lang": a.lang, "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            **(meta_from(data.get("data") or {}) if status == 200 else {"category": None, "groups": {}})}
    out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"meta {status} | {ean} | category={meta['category'] and meta['category']['name']} | groups={len(meta['groups'])} | {out}")
    return 0 if status == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
