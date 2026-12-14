#!/usr/bin/env python3
"""GTIN-14 coverage recount for envision-connect.com (Envision assistant P1-1). Read-only.

Reuses the identity stamp tooling as-is:
  - readback.php (identity meta + wc_product_meta_lookup GTINs), run over SSH with wp eval-file
  - match.py idstamp_gtin14 (GS1 check digit, 8/12/13/14 padded to 14)
Adds only the reconciliation arithmetic and a receipt. The three identity sources of a published product are
checked independently (Codex PR 294 R1): the envision_gtin14 stamp, the wc_product_meta_lookup global_unique_id and
the _global_unique_id meta. Each is reported missing, invalid or valid on its own, and every pair of valid values is
compared, so one source can never hide another.

Run from the repo root through the UK route (the store blocks this PC's own IP):
  python C:/q/envision-hourly-stock/via_uk.py scripts/t2x_envision/identity_stamp/recount.py --out <dir>
Prints one JSON receipt line; writes recount.json (counts plus up to 50 example ids per problem) to --out.
Exits non-zero, writing nothing, when a remote command fails or the store returns no usable data.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish"))

from match import idstamp_gtin14  # noqa: E402  (reused: GS1 check digit)

DOCROOT = "domains/xtreme-sols.com/public_html"
WP = "wp --skip-plugins=one-click-demo-import"
REMOTE_PHP = "envc_recount_readback.php"
MARKER = "@@JSON@@"
EXAMPLES = 50
PAIRS = (("stamp", "lookup"), ("stamp", "meta"), ("lookup", "meta"))


class RecountError(RuntimeError):
    """The store did not answer completely; no receipt may be written."""


def remote(client, command: str, timeout: int) -> str:
    """stdout of one remote command; RecountError when its exit status is not 0 (stderr's first line, trimmed)."""
    _, out, err = client.exec_command(command, timeout=timeout)
    text = out.read().decode("utf-8", "replace")
    errs = err.read().decode("utf-8", "replace").strip()
    status = out.channel.recv_exit_status()
    if status != 0:
        first = errs.splitlines()[0][:200] if errs else ""
        raise RecountError(f"remote command failed (exit {status}): {first}")
    return text


def run_php(client, php_path: Path) -> str:
    sftp = client.open_sftp()
    sftp.put(str(php_path), REMOTE_PHP)
    sftp.close()
    cleanup = f"rm -f ~/{REMOTE_PHP}"   # its own command: a cleanup can never mask the eval's exit status
    try:
        text = remote(client, f"cd {DOCROOT} && {WP} eval-file ~/{REMOTE_PHP}", 900)
    except RecountError:
        client.exec_command(cleanup, timeout=60)   # best effort; the eval's failure is the one reported
        raise
    remote(client, cleanup, 60)
    return text


def parse_payload(raw: str) -> dict:
    """readback.php's output: {'meta': [...], 'lookup': [...]}, both lists, else RecountError."""
    if MARKER not in raw:
        raise RecountError("readback output has no JSON marker")
    try:
        payload = json.loads(raw.split(MARKER, 1)[1])
    except json.JSONDecodeError as exc:
        raise RecountError(f"readback JSON unreadable: {exc.msg}") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("meta"), list) or not isinstance(payload.get("lookup"), list):
        raise RecountError("readback payload lacks the meta or lookup list")
    if not payload["meta"]:
        raise RecountError("readback returned no identity meta")
    return payload


def parse_published(raw: str) -> set[int]:
    published = {int(x) for x in raw.split() if x.strip().isdigit()}
    if not published:
        raise RecountError("the store listed no published products")
    return published


def published_ids(client) -> set[int]:
    return parse_published(remote(
        client, f"cd {DOCROOT} && {WP} post list --post_type=product --post_status=publish --field=ID --format=csv", 600))


def stamp_gtin14(raw: str) -> str | None:
    """The stamp is valid only as written by the stamp tooling: exactly 14 digits with a GS1 check digit."""
    v = raw.strip()
    return v if re.fullmatch(r"\d{14}", v) and idstamp_gtin14(v) == v else None


def reconcile(published: set[int], meta_rows: list[dict], lookup_rows: list[dict]) -> dict:
    """Counts and example ids for each source on its own and for each pair. Pure: no I/O."""
    sources: dict[str, dict[int, str]] = {"stamp": {}, "meta": {}, "lookup": {}}
    for r in meta_rows:
        key = {"envision_gtin14": "stamp", "_global_unique_id": "meta"}.get(r.get("meta_key"))
        if key and str(r.get("meta_value") or "").strip():
            sources[key][int(r["post_id"])] = str(r["meta_value"])
    for r in lookup_rows:
        if str(r.get("global_unique_id") or "").strip():
            sources["lookup"][int(r["product_id"])] = str(r["global_unique_id"])

    normalise = {"stamp": stamp_gtin14, "lookup": idstamp_gtin14, "meta": idstamp_gtin14}
    valid: dict[str, dict[int, str]] = {s: {} for s in sources}
    problems: dict[str, list[int]] = collections.defaultdict(list)
    for pid in sorted(published):
        for s, values in sources.items():
            if pid not in values:
                problems[f"{s}_missing"].append(pid)
                continue
            g = normalise[s](values[pid])
            if g:
                valid[s][pid] = g
            else:
                problems[f"{s}_invalid"].append(pid)
        for a, b in PAIRS:
            if pid in valid[a] and pid in valid[b] and valid[a][pid] != valid[b][pid]:
                problems[f"{a}_vs_{b}_divergent"].append(pid)
        if pid not in sources["stamp"] and (pid in valid["lookup"] or pid in valid["meta"]):
            problems["unstamped_but_other_source_valid"].append(pid)

    by_gtin = collections.defaultdict(list)
    for pid, g in valid["stamp"].items():
        by_gtin[g].append(pid)
    duplicates = {g: sorted(p) for g, p in by_gtin.items() if len(p) > 1}
    names = [f"{s}_{k}" for s in ("stamp", "lookup", "meta") for k in ("missing", "invalid")]
    names += [f"{a}_vs_{b}_divergent" for a, b in PAIRS] + ["unstamped_but_other_source_valid"]
    return {
        "published": len(published),
        "stamped": len(published) - len(problems["stamp_missing"]),
        "valid_gtin14": len(valid["stamp"]),
        "distinct_gtin14": len(by_gtin),
        "duplicate_gtin14_groups": len(duplicates),
        "products_in_duplicate_groups": sum(len(v) for v in duplicates.values()),
        **{n: len(problems[n]) for n in names},
        "coverage_pct": round(100 * len(valid["stamp"]) / len(published), 2) if published else 0.0,
        "examples": {
            **{n: problems[n][:EXAMPLES] for n in names},
            "duplicates": dict(list(sorted(duplicates.items()))[:EXAMPLES]),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    import live_theme_sync  # noqa: E402  (reused: SSH client for envision; imported here so tests need no SSH stack)

    client = live_theme_sync.client()
    try:
        payload = parse_payload(run_php(client, HERE / "readback.php"))
        published = published_ids(client)
    except RecountError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 2
    result = {"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              **reconcile(published, payload["meta"], payload["lookup"])}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "recount.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, **{k: v for k, v in result.items() if k != "examples"}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
