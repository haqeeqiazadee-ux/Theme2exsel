"""UPI M14: the GTIN that envision-connect.com's product JSON-LD publishes comes from UPI, through the store link.

  python scripts/seo/envision_upi_gtin/upi_gtin.py plan     --run DIR --export FILE [--link live|mock]
  python scripts/seo/envision_upi_gtin/upi_gtin.py apply    --run DIR --dry-run|--commit
  python scripts/seo/envision_upi_gtin/upi_gtin.py readback --run DIR
  python scripts/seo/envision_upi_gtin/upi_gtin.py rollback --run DIR --journal FILE --dry-run|--commit

WordPress cannot read UPI, so this PC-side step resolves every Woo product of envision-connect.com and writes the answer onto
the product as two post meta keys, which envision-seo.php reads (exsel_upi_gtin14, exsel_upi_gtin_state; see
php/upi_gtin_meta.php). Contract: docs/upi-v5/UPI-CONSUMER-CONTRACT.md sections 2, 4 and 6.

plan (read-only; DM CRM as crm_runtime, read-only transaction; the DSN is never printed):
  1. The store link: --link live calls upi.resolve_store_listing('envision-connect.com', <Woo product id>) (C1e). --link mock stands
     in for it until C1e is live, with the J09 rule that fills the bridge (scripts/upi/storelink/j09_store_listings.py identifiers
     + decide, imported unchanged): the stamp and every valid GTIN on the listing must resolve to ONE product.
  2. Only RESOLVED is accepted (contract 2). The product's GTINs come from upi.v_product_identifier (kind gtin), never from parsing
     the Universal ID (contract 4.8).
  3. One GTIN: publish it. Several: publish the one the listing itself carries when exactly one of them is on the listing (the
     store GTINs, normalised by upi.gtin14), else publish none (contract 4.7: no tie-break). None: publish none.
  The export is StoreLink's read-only export (scripts/storelink/storelink.py export --site envision-connect.com, or the J09 run's
  exports/envision-connect.com/export.json). Writes DIR/plan.json (rows whose meta changes) and DIR/summary.json.

apply / readback / rollback: StoreLink's SSH transport (scripts/storelink/remote.py, unchanged: binding check of domain, database and
  table prefix before every worker run) runs php/upi_gtin_meta.php. A backup of both keys is the journal: every prior value is written
  before its change, and rollback restores it only where the key still holds what this run wrote.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SITE = "envision-connect.com"
STATUSES = ("RESOLVED", "AMBIGUOUS", "CONFLICT", "UNKNOWN", "INVALID")
MOCK_STATUS = {"linked": "RESOLVED", "conflict": "CONFLICT", "ambiguous": "AMBIGUOUS"}  # every other J09 outcome: UNKNOWN
GTIN_FIELDS = ("exsel_gtin14", "envision_gtin14")


class CheckFailed(RuntimeError):
    pass


def need(cond, what: str) -> None:
    if not cond:
        raise CheckFailed(what)


def _write(path: Path, data) -> str:
    raw = json.dumps(data, indent=1, default=str).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _j09():
    sys.path[:0] = [str(ROOT / "scripts" / "upi" / "storelink"), str(ROOT / "scripts" / "upi"), str(ROOT / "scripts" / "upi" / "producers")]
    import j09_store_listings as j  # noqa: PLC0415
    return j


# ------------------------------------------------------------------------------------------------------------------------- export
def read_export(path: Path) -> list[dict]:
    body = _read(path)
    host = str(body.get("site") or "").lower().split("://", 1)[-1].split("/", 1)[0]
    need((host[4:] if host.startswith("www.") else host) == SITE, f"export names site {body.get('site')}, expected {SITE}")
    rows = body["products"]
    need(rows and all("id" in r for r in rows), "export has no products")
    return rows


def store_gtins(row: dict) -> list[str]:
    """The barcodes the listing itself carries (raw; normalised in SQL by upi.gtin14, the one GTIN rule)."""
    meta = row.get("meta") or {}
    raw = [meta.get(k) for k in GTIN_FIELDS] + [row.get("gtin"), row.get("lookup"), row.get("ff_ean")]
    return sorted({str(x).strip() for x in raw if x not in (None, "") and str(x).strip()})


# --------------------------------------------------------------------------------------------------------------------------- link
LINK_BATCH = 1000  # one resolve_store_listing call is ~22 ms; crm_runtime's statement_timeout is 2 min, so batch well under it


def link_live(c, ids: list[str]) -> dict[str, tuple]:
    out = {}
    for k in range(0, len(ids), LINK_BATCH):
        rows = c.execute("select l.id, r.product_key, r.status from unnest(%s::text[]) l(id)"
                         " cross join lateral upi.resolve_store_listing(%s, l.id) r", [ids[k:k + LINK_BATCH], SITE]).fetchall()
        out.update({str(i): (pk, st) for i, pk, st in rows})
    need(len(out) == len(set(ids)), f"store link answered {len(out)} of {len(set(ids))} listings")
    return out


def link_mock(c, rows: list[dict]) -> dict[str, tuple]:
    """Stand-in for upi.resolve_store_listing until C1e: J09's own linking rule over the live resolver."""
    j = _j09()
    uids, gtins = set(), set()
    for r in rows:
        u, gs = j.identifiers(r)
        if u:
            uids.add(u)
        gtins.update(gs)
    ures = j._resolve_many(c, "universal_id", sorted(uids))
    gres = j._resolve_many(c, "gtin", sorted(gtins))
    norm = dict(c.execute("select v, upi.gtin14(v) from unnest(%s::text[]) v", [sorted(gtins)]).fetchall()) if gtins else {}
    out = {}
    for r in rows:
        u, gs = j.identifiers(r)
        gr = {norm.get(g) or g: gres[g] for g in gs if g in gres}
        outcome, pk, _ = j.decide(u, ures.get(u) if u else None, gr)
        out[str(r["id"])] = (pk, MOCK_STATUS.get(outcome, "UNKNOWN"))
    return out


# --------------------------------------------------------------------------------------------------------------------------- plan
def choose(upi_gtins: list[str], own: set[str]) -> tuple[str, str]:
    """(gtin14, reason) for one RESOLVED listing; gtin14 '' means publish none. Pure."""
    if len(upi_gtins) == 1:
        return upi_gtins[0], "one_gtin"
    if not upi_gtins:
        return "", "no_gtin"
    on_listing = sorted(set(upi_gtins) & own)
    if len(on_listing) == 1:
        return on_listing[0], "listing_gtin"
    return "", "multi_gtin"


def decide_rows(rows: list[dict], link: dict[str, tuple], gtins_by_key: dict[int, list[str]], norm: dict[str, str | None], run: str,
                upi_by_key: dict[int, list[str]] | None = None) -> dict:
    """upi_by_key None or empty: the UPI link table gave nothing, so rows carry no "upi" and stored UPIs are left alone."""
    items, tally = [], {}
    for r in rows:
        lid = str(r["id"])
        pk, st = link.get(lid, (None, "UNKNOWN"))
        need(st in STATUSES, f"listing {lid}: unknown status {st!r}")
        if st == "RESOLVED":
            need(pk is not None, f"listing {lid}: RESOLVED without a product")
            own = {norm[g] for g in store_gtins(r) if norm.get(g)}
            g, reason = choose(sorted(gtins_by_key.get(pk, [])), own)
        else:
            g, reason = "", st.lower()
        state = "gtin" if g else f"none|{reason}"
        meta = r.get("meta") or {}
        prev = (meta.get("exsel_upi_gtin14"), meta.get("exsel_upi_gtin_state"))
        own_any = sorted({norm[x] for x in store_gtins(r) if norm.get(x)})
        effect = (("keeps" if g in own_any else "changes") if own_any else "gains") if g else ("drops" if own_any else "none_before_or_after")
        tally[reason] = tally.get(reason, 0) + 1
        tally[f"jsonld_{effect}"] = tally.get(f"jsonld_{effect}", 0) + 1
        item = {"id": int(lid), "gtin14": g, "state": state, "reason": reason, "prev": prev, "status": r.get("st")}
        if upi_by_key:
            found = upi_by_key.get(pk, []) if st == "RESOLVED" else []
            item["upi"] = found[0] if len(found) == 1 else ""  # several UPIs for one product: publish none, no tie-break
            tally["upi" if item["upi"] else "upi_none"] = tally.get("upi" if item["upi"] else "upi_none", 0) + 1
        items.append(item)
    return {"rows": items, "tally": dict(sorted(tally.items()))}


def plan(c, rows: list[dict], mode: str, run: str) -> dict:
    ids = [str(r["id"]) for r in rows]
    link = link_live(c, ids) if mode == "live" else link_mock(c, rows)
    keys = sorted({pk for pk, st in link.values() if st == "RESOLVED" and pk is not None})
    gtins_by_key: dict[int, list[str]] = {}
    if keys:
        for pk, vals in c.execute("select product_key, array_agg(distinct value order by value) from upi.v_product_identifier"
                                  " where kind = 'gtin' and product_key = any(%s) group by product_key", [keys]).fetchall():
            gtins_by_key[pk] = list(vals)
    upi_by_key: dict[int, list[str]] = {}
    if keys:  # the UPI is the key everything downstream joins on; product_key stays inside this job
        for pk, vals in c.execute("select product_key, array_agg(distinct upi order by upi) from upi.product_upi"
                                  " where product_key = any(%s) group by product_key", [keys]).fetchall():
            upi_by_key[pk] = list(vals)
    raw = sorted({g for r in rows for g in store_gtins(r)})
    norm = dict(c.execute("select v, upi.gtin14(v) from unnest(%s::text[]) v", [raw]).fetchall()) if raw else {}
    return decide_rows(rows, link, gtins_by_key, norm, run, upi_by_key)


# ---------------------------------------------------------------------------------------------------------------------- transport
def _remote():
    sys.path.insert(0, str(ROOT / "scripts" / "storelink"))
    import remote  # noqa: PLC0415
    return remote


def run_worker(run_dir: Path, mode: str, extra: dict[str, Path] | None = None) -> dict:
    rm = _remote()
    s = rm.site(SITE)
    p = _read(run_dir / "plan.json")
    live = {"site": SITE, "db": s["db"], "prefix": s["prefix"], "run": p["run"],
            "rows": [{k: r[k] for k in ("id", "gtin14", "state", "upi") if k in r} for r in p["rows"]]}
    stage = run_dir / f"stage_{mode}"
    stage.mkdir(exist_ok=False)
    _write(stage / "plan_live.json", live)
    files = [HERE / "php" / "upi_gtin_meta.php", stage / "plan_live.json"]
    for name, src in (extra or {}).items():
        (stage / name).write_bytes(src.read_bytes())
        files.append(stage / name)
    c = rm.sl_client()
    try:
        remote_dir = rm.stage(c, f"envseo_upi_gtin_{mode}_{p['run']}_{int(time.time())}", files)
        res = rm.sl_eval_file(c, SITE, s, remote_dir, "upi_gtin_meta.php", [mode])
        if res.get("journal"):
            (run_dir / res["journal"]).write_bytes(rm.fetch(c, f"{remote_dir}/{res['journal']}"))
    finally:
        c.close()
    _write(run_dir / f"{mode}_result_{int(time.time())}.json", res)
    return res


def compare_readback(plan_rows: list[dict], live: list[dict]) -> dict:
    """WordPress stores an empty meta value as SQL NULL, so a single NULL row reads back as ''."""
    got = {r["id"]: r for r in live}
    norm = lambda v: ["" if x is None else x for x in v] if v else v  # noqa: E731
    bad = [r["id"] for r in plan_rows
           if norm((got.get(r["id"]) or {}).get("gtin")) != [r["gtin14"]] or (got.get(r["id"]) or {}).get("state") != [r["state"]]
           or ("upi" in r and norm((got.get(r["id"]) or {}).get("upi")) != ([r["upi"]] if r["upi"] else None))]
    return {"rows": len(plan_rows), "match": len(plan_rows) - len(bad), "mismatch_ids": bad[:50], "mismatch": len(bad)}


# --------------------------------------------------------------------------------------------------------------------------- main
def _connect():
    j = _j09()
    return j._connect()


def main(argv: list[str] | None = None, connect=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("plan", "apply", "readback", "rollback"):
        p = sub.add_parser(n)
        p.add_argument("--run", required=True, type=Path)
        if n == "plan":
            p.add_argument("--export", required=True, type=Path)
            p.add_argument("--link", choices=("live", "mock"), default="live")
        if n in ("apply", "rollback"):
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--dry-run", action="store_true")
            g.add_argument("--commit", action="store_true")
        if n == "rollback":
            p.add_argument("--journal", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "plan":
            rows = read_export(a.export)
            run = "M14-" + time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
            conn = (connect or _connect())()
            try:
                c = conn.cursor()
                c.execute("set transaction read only")
                c.execute("set role crm_runtime")  # contract 7: consumers read as crm_runtime (upi_consumer), never as the owner
                out = plan(c, rows, a.link, run)
            finally:
                conn.rollback()
                conn.close()
            body = {"run": run, "site": SITE, "link": a.link, "export_sha256": hashlib.sha256(a.export.read_bytes()).hexdigest(),
                    "listings": len(rows), "tally": out["tally"], "rows": out["rows"]}
            sha = _write(a.run / "plan.json", body)
            _write(a.run / "summary.json", {k: v for k, v in body.items() if k != "rows"} | {"plan_sha256": sha})
            print(json.dumps({"plan": str(a.run / "plan.json"), "listings": len(rows), "tally": out["tally"]}))
            return 0
        if a.cmd == "apply":
            res = run_worker(a.run, "apply" if a.commit else "dry")
        elif a.cmd == "readback":
            res = run_worker(a.run, "readback")
            res = {"readback": compare_readback(_read(a.run / "plan.json")["rows"], res.get("live") or []), "error": res.get("error")}
            _write(a.run / "readback.json", res)
        else:
            need(a.journal.exists(), f"no journal {a.journal}")
            res = run_worker(a.run, "rollback" if a.commit else "readback", {"journal_in.jsonl": a.journal}) if a.commit else \
                {"would_restore_from": str(a.journal), "intents": sum(1 for ln in a.journal.read_text(encoding="utf-8").splitlines() if '"intent"' in ln)}
        print(json.dumps({k: v for k, v in res.items() if k != "live"}))
        failed = (res.get("counts") or {}).get("failed") or (res.get("readback") or {}).get("mismatch")
        return 1 if res.get("error") or failed else 0
    except CheckFailed as e:
        print(json.dumps({"error": str(e)}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
