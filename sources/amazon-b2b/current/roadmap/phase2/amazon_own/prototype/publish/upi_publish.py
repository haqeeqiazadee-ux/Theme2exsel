"""UPI-first find-or-create for the Media360 publish workers (migration step M10b, 2026-11-30).

The store workers no longer find a product by _global_unique_id, ff_ean or SKU. The PC decides each payload's target
through the UPI before anything is written:

  1. annotate: the payload's product_key comes from upi.resolve_listing(asin, 'GB', [gtin]) when its SKU is an ASIN, else
     upi.resolve_product('gtin', ean). Anything but RESOLVED is refused (contract section 2: AMBIGUOUS, CONFLICT, UNKNOWN and
     INVALID never write; the first three go to the proposal inbox and are never decided here).
  2. census (store side, read only, upi_listing_census.php): every store product that carries one of the payload's
     identifiers (a GTIN spelling, the SKU) or the product's store stamp (exsel_universal_id). It reports candidates; it
     never picks one.
  3. decide: each census listing resolves to its product through upi.resolve_store_listing(store, Woo id) (C1e), plus
     upi.resolve_store_sku(store, sku). Exactly one listing of this product_key -> update it; none -> create (full mode
     only); several -> AMBIGUOUS; a listing that carries the identifier but resolves to another product, or does not
     resolve -> CONFLICT. Refusals write nothing.

The workers then act only on decide()'s post_id (or create), and every payload and receipt carries product_key.

C1e is not live yet (M0c lands it). Until then StampResolver stands in for the two store functions in DRY RUNS ONLY, using
the contract's section-6 route (stamp -> universal_id, else the GTINs; all must name one product, the J09 plan rule). A live
run refuses unless upi.resolve_store_listing and upi.resolve_store_sku exist (store_links_live()). Reads run in one READ ONLY
transaction; nothing is written to upi.*; DSNs are never printed and errors carry the exception type only.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Protocol

ROOT = Path(__file__).resolve().parents[5]
MARKET = "GB"
COMPONENT = "roadmap/phase2/amazon_own/prototype/publish"
STORE_FUNCTIONS = ("resolve_store_listing", "resolve_store_sku")
PROPOSAL_INBOX = Path(os.environ.get("UPI_PROPOSAL_INBOX", "S:/q/upi-proposals/inbox"))
FILED = ("UNKNOWN", "AMBIGUOUS", "CONFLICT")   # go to the proposal inbox; INVALID is fixed at the source
MODES = ("full", "meta-only", "rights-only", "update-only")
ASIN_RE = re.compile(r"^B0[A-Z0-9]{8}$")
GTIN_RE = re.compile(r"^\d{8,14}$")
SKU_PLACEHOLDERS = {"does not apply", "not applicable", "n/a", "none", "null", "unknown"}


@dataclass(frozen=True)
class Ident:
    product_key: int | None
    universal_id: str | None
    status: str
    candidates: tuple[int, ...] = ()
    listings: tuple[str, ...] = ()


@dataclass
class Decision:
    ean: str
    sku: str
    product_key: int | None
    status: str
    action: str                       # update | create | refuse
    post_id: int = 0
    reason: str = ""
    universal_id: str | None = None
    candidates: list[int] = field(default_factory=list)
    listings: dict[str, Any] = field(default_factory=dict)
    fingerprint: dict[str, Any] = field(default_factory=dict)

    def block(self) -> dict[str, Any]:
        """The payload's 'upi' block the workers read."""
        return {"status": self.status, "action": self.action, "post_id": self.post_id, "reason": self.reason,
                "universal_id": self.universal_id, "candidates": self.candidates, "listings": self.listings,
                "fingerprint": self.fingerprint}


class Resolver(Protocol):
    def payload(self, ean: str, asin: str) -> Ident: ...
    def identifiers(self, product_key: int) -> dict[str, list[str]]: ...
    def store_listing(self, store: str, row: dict[str, Any]) -> Ident: ...
    def store_sku(self, store: str, sku: str) -> Ident: ...


def sku_of(payload: dict[str, Any]) -> str:
    return str(payload.get("asin") or payload.get("sku") or "").strip()


def asin_of(payload: dict[str, Any]) -> str:
    s = sku_of(payload).upper()
    return s if ASIN_RE.match(s) else ""


def sku_usable(sku: str) -> bool:
    """A source SKU is often a model number or a placeholder shared by unrelated products; such a SKU identifies nothing."""
    s = sku.strip().lower()
    return len(s) >= 4 and bool(re.search(r"\d", s)) and s not in SKU_PLACEHOLDERS


def _ident(row: Any, listings: bool = False) -> Ident:
    if not row:
        return Ident(None, None, "UNKNOWN")
    if listings:
        k, u, st, li = row
        return Ident(k, u, st, (), tuple(str(x) for x in li or ()))
    return Ident(row[0], row[1], row[2], tuple(row[-1] or ()))


class PgResolver:
    """The live UPI functions over an open read-only cursor."""

    def __init__(self, cur: Any):
        self.cur = cur

    def payload(self, ean: str, asin: str) -> Ident:
        if asin:
            self.cur.execute("select product_key, universal_id, status, bound_by, candidates from upi.resolve_listing(%s, %s, %s)",
                             (asin, MARKET, [ean] if ean else []))
        else:
            self.cur.execute("select product_key, universal_id, status, candidates from upi.resolve_product('gtin', %s, null)", (ean,))
        return _ident(self.cur.fetchone())

    def identifiers(self, product_key: int) -> dict[str, list[str]]:
        """Every identifier UPI holds for the product: the census looks for listings under any of them (Codex M10b r2)."""
        self.cur.execute("select universal_id, former_universal_ids, gtins, asins from upi.v_product where product_key = %s",
                         (product_key,))
        row = self.cur.fetchone()
        if not row:
            return {"universal_ids": [], "gtins": [], "asins": []}
        return {"universal_ids": sorted({row[0], *(row[1] or [])} - {None}), "gtins": sorted({str(g) for g in row[2] or []}),
                "asins": sorted({str(a) for a in row[3] or []})}

    def store_listing(self, store: str, row: dict[str, Any]) -> Ident:
        self.cur.execute("select product_key, universal_id, status, listings from upi.resolve_store_listing(%s, %s)",
                         (store, str(row["id"])))
        return _ident(self.cur.fetchone(), listings=True)

    def store_sku(self, store: str, sku: str) -> Ident:
        self.cur.execute("select product_key, universal_id, status, listings from upi.resolve_store_sku(%s, %s)", (store, sku))
        return _ident(self.cur.fetchone(), listings=True)


class StampResolver(PgResolver):
    """DRY-RUN stand-in for the C1e store functions until M0c lands: a Woo product resolves through its stamp
    (kind universal_id) and every GS1-shaped GTIN it carries (kind gtin); all that resolve must name one product
    (the J09 plan rule). No site SKU is registered yet, so a SKU never resolves (UNKNOWN, no listings)."""

    def _one(self, kind: str, value: str) -> Ident:
        self.cur.execute("select product_key, universal_id, status, candidates from upi.resolve_product(%s, %s, null)", (kind, value))
        return _ident(self.cur.fetchone())

    def store_listing(self, store: str, row: dict[str, Any]) -> Ident:
        seen: list[Ident] = []
        if row.get("stamp"):
            seen.append(self._one("universal_id", str(row["stamp"])))
        for g in sorted({str(v) for v in (row.get("gtins") or {}).values() if re.fullmatch(r"\d{8,14}", str(v or ""))}):
            seen.append(self._one("gtin", g))
        resolved = {i.product_key for i in seen if i.status == "RESOLVED"}
        if len(resolved) > 1:
            return Ident(None, None, "CONFLICT", tuple(sorted(resolved)))
        if any(i.status in ("AMBIGUOUS", "CONFLICT") for i in seen):
            return Ident(None, None, "AMBIGUOUS", tuple(sorted(k for k in resolved if k)))
        if resolved:
            key = next(iter(resolved))
            return Ident(key, next(i.universal_id for i in seen if i.product_key == key), "RESOLVED", (), (str(row["id"]),))
        return Ident(None, None, "UNKNOWN")

    def store_sku(self, store: str, sku: str) -> Ident:
        return Ident(None, None, "UNKNOWN")


def store_links_live(cur: Any) -> bool:
    """True once upi.resolve_store_listing and upi.resolve_store_sku exist (M0c/C1e). Live publishing needs this."""
    cur.execute("select count(distinct p.proname) from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
                "where n.nspname = 'upi' and p.proname = any(%s)", (list(STORE_FUNCTIONS),))
    return cur.fetchone()[0] == len(STORE_FUNCTIONS)


def annotate(payload: dict[str, Any], resolver: Resolver) -> dict[str, Any]:
    """Step 1: a new payload carrying product_key and a provisional upi block (the product's identifiers feed the census)."""
    ident = resolver.payload(str(payload.get("ean") or ""), asin_of(payload))
    ok = ident.status == "RESOLVED" and ident.product_key is not None
    upi = {"status": ident.status, "universal_id": ident.universal_id, "candidates": list(ident.candidates),
           **(resolver.identifiers(ident.product_key) if ok else {"universal_ids": [], "gtins": [], "asins": []}),
           "action": "pending"}
    return {**payload, "product_key": ident.product_key if ok else None, "upi": upi}


def fingerprint(row: dict[str, Any]) -> dict[str, Any]:
    """The listing's identity evidence as the census read it; each worker re-reads it and refuses on any change."""
    return {"sku": str(row.get("sku") or ""), "stamp": str(row.get("stamp") or ""),
            "gtins": {str(k): str(v) for k, v in (row.get("gtins") or {}).items()}}


def _refuse(d: Decision, status: str, reason: str) -> Decision:
    d.status, d.reason = status, reason
    return d


PRIMARY_LANG = "en"


def collapse_translations(mine: set[int], seen: dict[int, dict[str, Any]], d: Decision) -> set[int]:
    """A listing that is the LINKED Polylang translation of another listing of the same product is one product, not two
    (controller 2 Dec 2026): the non-primary-language listing is dropped from the candidates and the primary one is updated.
    The link must be reciprocal and both rows must come from the census, else nothing is collapsed (fails closed)."""
    drop: set[int] = set()
    for i in mine:
        row = seen.get(i) or {}
        tr, lang = row.get("translations"), str(row.get("lang") or "")
        if not isinstance(tr, dict) or not lang or lang == PRIMARY_LANG:
            continue
        main = tr.get(PRIMARY_LANG)
        prow = seen.get(main) if isinstance(main, int) else None
        if not prow or main == i or main not in mine or str(prow.get("lang") or "") != PRIMARY_LANG:
            continue
        ptr = prow.get("translations")
        if isinstance(ptr, dict) and ptr.get(lang) == i:
            drop.add(i)
            d.listings.setdefault(str(i), {})["translation_of"] = main
    return mine - drop


def decide(payload: dict[str, Any], rows: Iterable[dict[str, Any]], resolver: Resolver, store: str, mode: str) -> Decision:
    """Step 3: the one listing to update, create, or refuse - from the annotated payload and its census rows."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    ean, sku = str(payload.get("ean") or ""), sku_of(payload)
    upi = payload.get("upi") or {}
    key, status = payload.get("product_key"), str(upi.get("status") or "UNKNOWN")
    d = Decision(ean, sku, key, status, "refuse", universal_id=upi.get("universal_id"), candidates=list(upi.get("candidates") or []))
    if status != "RESOLVED" or not key:
        return _refuse(d, status, f"product identity {status}")
    mine: set[int] = set()
    seen: dict[int, dict[str, Any]] = {}
    for row in rows:
        li = resolver.store_listing(store, row)
        d.listings[str(row["id"])] = {"status": li.status, "product_key": li.product_key}
        if li.status != "RESOLVED":
            return _refuse(d, "CONFLICT", f"store listing {row['id']} carries this product's identifier but is {li.status} in UPI")
        if li.product_key != key:
            return _refuse(d, "CONFLICT", f"store listing {row['id']} carries this product's identifier but is product {li.product_key}")
        mine.add(int(row["id"]))
        seen[int(row["id"])] = row
    if sku_usable(sku):
        s = resolver.store_sku(store, sku)
        sku_ids = {int(x) for x in s.listings if str(x).isdigit()}
        # a SKU shared by an en post and its linked translation is AMBIGUOUS in UPI by design: it is still ONE product
        translation_only = (s.status == "AMBIGUOUS" and bool(sku_ids) and all(str(x).isdigit() for x in s.listings)
                            and len(sku_ids) > 1 and sku_ids <= set(seen))
        if translation_only:   # an actual collapse must happen: two or more distinct listings reduce to exactly one
            collapsed = collapse_translations(set(sku_ids), seen, d)
            translation_only = len(collapsed) == 1 and collapsed != sku_ids
        if translation_only:
            mine.update(sku_ids)
        elif s.status in ("AMBIGUOUS", "CONFLICT") or (s.status == "RESOLVED" and s.product_key != key):
            return _refuse(d, "CONFLICT", f"store SKU {sku} is {s.status} for product {s.product_key}")
        elif s.status == "RESOLVED":
            mine.update(sku_ids)
    mine = collapse_translations(mine, seen, d)
    if len(mine) > 1:
        return _refuse(d, "AMBIGUOUS", f"product {key} has {len(mine)} listings on {store}: {sorted(mine)}")
    if mine:
        post_id = next(iter(mine))
        if post_id not in seen:
            return _refuse(d, "CONFLICT", f"UPI names listing {post_id} by SKU but the store census did not see it")
        d.action, d.post_id, d.fingerprint = "update", post_id, fingerprint(seen[post_id])
        return d
    if mode != "full":
        d.reason = f"{mode}: product {key} has no listing on {store}; nothing created"
        return d
    if not GTIN_RE.match(ean) or not ean.strip("0"):
        return _refuse(d, "RESOLVED", f"product {key} has no usable GTIN in this payload; nothing created")
    d.action = "create"
    return d


def census_rows(raw: str) -> dict[str, list[dict[str, Any]]]:
    """Parse upi_listing_census.php output: {ean: [rows]}. A failed census line is left out (decide_all then fails closed)."""
    out: dict[str, list[dict[str, Any]]] = {}
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("{"):
            rec = json.loads(line)
            if rec.get("census") is True:
                out[str(rec["ean"])] = rec.get("rows") or []
    return out


def payload_files(payload_dir: Path) -> list[Path]:
    return [p for p in sorted(payload_dir.glob("*.json")) if not p.name.startswith("_")]


def annotate_all(payload_dir: Path, resolver: Resolver) -> int:
    """Step 1 over a payload folder, written back in place."""
    files = payload_files(payload_dir)
    for pf in files:
        p = annotate(json.loads(pf.read_text(encoding="utf-8")), resolver)
        pf.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    return len(files)


def decide_all(payload_dir: Path, raw_census: str, resolver: Resolver, store: str, mode: str) -> list[Decision]:
    """Decide every annotated payload in payload_dir from the census output and write each upi block back."""
    census = census_rows(raw_census)
    out = []
    for pf in payload_files(payload_dir):
        p = json.loads(pf.read_text(encoding="utf-8"))
        if str(p.get("ean")) not in census:
            raise SystemExit(f"ABORT: census has no answer for {p.get('ean')}; nothing written")
        out.append((pf, p, decide(p, census[str(p.get("ean"))], resolver, store, mode)))
    # two payloads of one batch that are the same product (or name the same listing) would write it twice, or create it
    # twice before either worker runs: both are refused (Codex M10b r1)
    keys: dict[Any, int] = {}
    for _, _, d in out:
        if d.action in ("update", "create"):
            for k in {("key", d.product_key), ("post", d.post_id) if d.post_id else ("key", d.product_key)}:
                keys[k] = keys.get(k, 0) + 1
    for pf, p, d in out:
        if d.action in ("update", "create") and (keys[("key", d.product_key)] > 1 or (d.post_id and keys[("post", d.post_id)] > 1)):
            _refuse(d, "AMBIGUOUS", f"product {d.product_key} appears more than once in this batch; nothing written")
            d.action, d.post_id, d.fingerprint = "refuse", 0, {}
        p = {**p, "upi": {**(p.get("upi") or {}), **d.block()}, "product_key": d.product_key if d.status == "RESOLVED" else None}
        pf.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    return [d for _, _, d in out]


def write_proposals(decisions: list[Decision], store: str) -> Path | None:
    """UNKNOWN/AMBIGUOUS/CONFLICT payload identities go to the proposal inbox (contract section 5); the UPI lead decides."""
    items = []
    for d in decisions:
        if d.status not in FILED:
            continue
        asin = d.sku.upper() if ASIN_RE.match(d.sku.upper()) else ""
        items.append({"kind": "asin" if asin else "gtin", "value": asin or d.ean, "scope": MARKET if asin else None,
                      "status_seen": d.status, "candidates": d.candidates,
                      "evidence": {"gtin": d.ean, "store": store, "reason": d.reason, "listings": d.listings}})
    if not items:
        return None
    PROPOSAL_INBOX.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = PROPOSAL_INBOX / f"media360-publish-{stamp}.json"
    path.write_text(json.dumps({"component": COMPONENT, "created_utc": stamp, "items": items}, indent=1), encoding="utf-8")
    return path


def summary(decisions: list[Decision]) -> dict[str, int]:
    by: dict[str, int] = {}
    for d in decisions:
        k = d.action if d.action != "refuse" else f"refuse:{d.status}"
        by[k] = by.get(k, 0) + 1
    return by


def prepare(payload_dir: Path, run_census: Any, store: str, mode: str, live: bool, out_dir: Path) -> list[Decision]:
    """The whole UPI step for a driver: annotate, census (run_census() stages the census worker with the annotated payloads
    and returns its raw output), decide, write upi_decisions.json and the proposal file. Returns the decisions."""
    with UpiSession(live) as resolver:
        annotate_all(payload_dir, resolver)
        raw = run_census()
        (out_dir / "upi_census.txt").write_text(raw, encoding="utf-8")
        decisions = decide_all(payload_dir, raw, resolver, store, mode)
    proposals = write_proposals(decisions, store)
    (out_dir / "upi_decisions.json").write_text(json.dumps({
        "store": store, "mode": mode, "live": live, "resolver": "C1e" if live else "dry-run (stamp stand-in until M0c)",
        "summary": summary(decisions), "proposals": str(proposals) if proposals else None,
        "decisions": [{"ean": d.ean, "sku": d.sku, "product_key": d.product_key, **d.block()} for d in decisions]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    return decisions


def census_over_ssh(client: Any, local_dir: Path, remote: str, wp: str) -> str:
    """Stage upi_listing_census.php and local_dir (as payloads/) at remote over one paramiko exec channel, run the census
    read-only with the wp prefix ("cd <site> && wp ..."), and return its raw output. Raises when staging fails."""
    import io  # noqa: PLC0415
    import shlex  # noqa: PLC0415
    import tarfile  # noqa: PLC0415

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        tar.add(Path(__file__).with_name("upi_listing_census.php"), arcname="upi_listing_census.php")
        tar.add(local_dir, arcname="payloads")
    q = shlex.quote(remote)
    i, o, _ = client.exec_command(f"rm -rf {q} && mkdir -p {q} && tar xzf - -C {q} && echo staged")
    i.write(buf.getvalue())
    i.channel.shutdown_write()
    if o.read().decode("utf-8", "replace").strip() != "staged":
        raise SystemExit("ABORT: census staging failed; nothing written")
    _, o, _ = client.exec_command(f"{wp} eval-file {shlex.quote(remote + '/upi_listing_census.php')} {q} 2>&1", timeout=1800)
    return o.read().decode("utf-8", "replace")


class UpiSession:
    """One read-only DM CRM connection for a publish run. live=True requires the C1e store functions."""

    def __init__(self, live: bool):
        self.live = live
        self.conn = None

    def __enter__(self) -> Resolver:
        sys.path[:0] = [str(ROOT / "scripts" / "upi" / "producers"), str(ROOT / "scripts" / "upi")]
        from resolve_keepa_identity import ENV, _env  # noqa: PLC0415 - loads the project env file

        _env()
        import psycopg  # noqa: PLC0415

        try:
            self.conn = psycopg.connect(os.environ[ENV], connect_timeout=30)
            cur = self.conn.cursor()
            cur.execute("set transaction read only")
            linked = store_links_live(cur)
        except Exception as exc:  # noqa: BLE001 - type only, never the DSN
            raise SystemExit(f"ABORT: UPI connection failed ({type(exc).__name__}); nothing written") from None
        if self.live and not linked:
            raise SystemExit("ABORT: upi.resolve_store_listing / resolve_store_sku are not live (M0c); live publish refused")
        return PgResolver(cur) if linked else StampResolver(cur)

    def __exit__(self, *exc: Any) -> None:
        if self.conn is not None:
            self.conn.rollback()
            self.conn.close()
