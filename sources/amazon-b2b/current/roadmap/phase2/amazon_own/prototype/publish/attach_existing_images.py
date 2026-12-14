"""Attach Amazon listing photos already on hand to EXISTING envision-connect.com products that have no image.

Founder 2026-12-02 (R27, standing): an IT product with no image may use Amazon photos already held in the Keepa store; no
paid lookup; identity must be certain first. This driver never decides identity: the caller's list carries only products
whose GTIN, brand and model were proven against the store listing (see the receipt of the run that built the list).

  python -X utf8 attach_existing_images.py build <list.json> <work_dir>        # download + resize, no store contact
  python -X utf8 attach_existing_images.py apply <list.json> <work_dir>        # upload, attach, journal (run through via_uk.py)
  python -X utf8 attach_existing_images.py undo  <list.json> <work_dir>        # detach what THIS run attached (media files are kept)

<list.json> = [{"id": 82843, "title": "...", "urls": ["https://m.media-amazon.com/images/I/<id>.jpg", ...]}, ...]
Photos are downloaded and resized with publish_envision_batch.fetch_image (shared cache, never hot-linked), uploaded to the
store's own media library, and set as the product's featured image + gallery. A product that already has an image is skipped.
Pace: one store REST call every 2 seconds (R25); a 429 or 5xx stops the run.
Nothing is deleted: build refuses a work dir that already holds files, undo only detaches, and only for products on the
caller's list whose current images are exactly the ones this run attached (anything changed since is left alone).
"""
from __future__ import annotations

import json
import pathlib
import re
import shlex
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import publish_envision_batch as pe  # noqa: E402

PACE_S = 2.0
REMOTE_TMP = "~/t2x-imgwork"
FILE_RE = re.compile(r"^img-\d{2}-1600\.jpg$")      # what fetch_image writes; nothing else reaches a shell


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def load_list(path: pathlib.Path) -> list[dict]:
    items = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise SystemExit("list must be a JSON array")
    for it in items:
        if not isinstance(it.get("id"), int) or isinstance(it.get("id"), bool) or not it.get("urls"):
            raise SystemExit(f"bad list entry: {it!r}"[:200])
        bad = [u for u in it["urls"] if not str(u).startswith(pe.AMAZON_IMAGE_HOSTS)]
        if bad:
            raise SystemExit(f"{it['id']}: only Amazon image CDN urls are allowed here, got {bad[0][:60]}")
    return items


def build(items: list[dict], work: pathlib.Path) -> dict:
    if not pe.amazon_images_allowed():
        raise SystemExit("no standing Amazon-image permission on disk (standing_permissions/allow_amazon_images.json)")
    pe.ALLOW_AMAZON_IMAGES["on"] = True
    if (work / "build.json").exists() or any(work.glob("*/img-*.jpg")):
        raise SystemExit(f"{work} already holds a build; use a new work directory (nothing is overwritten or deleted)")
    work.mkdir(parents=True, exist_ok=True)
    receipt = {}
    for it in items:
        dest = work / str(it["id"])
        dest.mkdir(exist_ok=True)
        files, seen, log = [], set(), []
        for url in dict.fromkeys(it["urls"]):          # same URL twice counts once
            if len(files) >= pe.MAX_IMAGES:
                break
            res = pe.fetch_image(url, dest, len(files) + 1)
            log.append({k: v for k, v in res.items() if k != "url"} | {"url": url[-40:]})
            if res.get("ok") and res["sha256"] not in seen:
                seen.add(res["sha256"])
                files.append(res["file"])
        receipt[str(it["id"])] = {"files": files, "log": log}
    (work / "build.json").write_text(json.dumps(receipt, indent=1), encoding="utf-8")
    return {"products": len(items), "with_images": sum(1 for v in receipt.values() if v["files"]),
            "images": sum(len(v["files"]) for v in receipt.values())}


def _checked_files(work: pathlib.Path, pid: int, files: list) -> list[str]:
    """Only names this tool generates, inside this product's own folder."""
    folder = (work / str(pid)).resolve()
    out = []
    for f in files:
        if not isinstance(f, str) or not FILE_RE.match(f):
            raise SystemExit(f"{pid}: refusing manifest file name {str(f)[:40]!r}")
        p = (folder / f).resolve()
        if p.parent != folder or not p.is_file():
            raise SystemExit(f"{pid}: {f} is not a file inside {folder.name}")
        out.append(f)
    return out


def _env():
    sys.path.insert(0, str(pe.ROOT / "scripts" / "t2x_envision"))
    import live_theme_sync  # noqa: PLC0415
    import moq_sync  # noqa: PLC0415

    moq_sync.moq_load_env()
    s, api = moq_sync.woo()
    return s, api, live_theme_sync.client()


def _rest(s, method: str, url: str, **kw):
    time.sleep(PACE_S)
    r = s.request(method, url, timeout=90, **kw)
    if r.status_code == 429 or r.status_code >= 500:
        raise SystemExit(f"STOP {r.status_code} on {method} (R25: wait 15 minutes, halve the pace)")
    return r


def _append(journal: pathlib.Path, row: dict) -> None:
    with journal.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")
        fh.flush()


def apply(items: list[dict], work: pathlib.Path, env=None) -> dict:
    s, api, client = env or _env()
    built = json.loads((work / "build.json").read_text(encoding="utf-8"))
    sftp = client.open_sftp()
    journal = work / "journal.jsonl"
    done, skipped, failed = [], [], []

    for it in items:
        pid = it["id"]
        files = _checked_files(work, pid, built.get(str(pid), {}).get("files", []))
        if not files:
            skipped.append([pid, "no built images"])
            continue
        cur = _rest(s, "GET", f"{api}/products/{pid}", params={"_fields": "id,status,images"}).json()
        if cur.get("images"):
            skipped.append([pid, "already has an image"])
            continue
        if cur.get("status") not in ("publish", "private"):
            skipped.append([pid, f"status {cur.get('status')}"])
            continue
        _append(journal, {"id": pid, "before_images": [], "status": cur.get("status"), "files": files, "time": _now()})
        remote = f"{REMOTE_TMP}/{int(pid)}"
        client.exec_command(f"mkdir -p {remote}")[1].channel.recv_exit_status()
        media_ids = []
        for f in files:
            sftp.put(str(work / str(pid) / f), f"{remote.replace('~', '.')}/{f}")
            title = shlex.quote(it.get("title", "")[:120])
            src = shlex.quote(f"{pid}/{f}")
            cmd = (f"cd {pe.SITE_DIR} && {pe.WP} media import \"$HOME/t2x-imgwork\"/{src} "
                   f"--post_id={int(pid)} --title={title} --alt={title} --porcelain")
            _, out, _ = client.exec_command(cmd, timeout=300)
            text = out.read().decode("utf-8", "replace").strip()
            if out.channel.recv_exit_status() == 0 and text.isdigit():
                media_ids.append(int(text))
        if len(media_ids) != len(files):
            failed.append([pid, f"{len(media_ids)}/{len(files)} imported"])
            _append(journal, {"id": pid, "imported": media_ids, "attached": [], "verified": False, "time": _now()})
            continue
        _append(journal, {"id": pid, "attached": media_ids, "verified": None, "stage": "before PUT", "time": _now()})
        r = _rest(s, "PUT", f"{api}/products/{pid}", json={"images": [{"id": m} for m in media_ids]})
        after = _rest(s, "GET", f"{api}/products/{pid}", params={"_fields": "id,images"}).json()
        ok = r.status_code == 200 and [im.get("id") for im in after.get("images", [])] == media_ids
        _append(journal, {"id": pid, "attached": media_ids, "verified": ok, "time": _now()})
        (done if ok else failed).append(pid if ok else [pid, "readback mismatch"])
    client.close()
    return {"attached": len(done), "skipped": skipped, "failed": failed}


def undo(items: list[dict], work: pathlib.Path, env=None) -> dict:
    """Detach only what this run attached, only on products of the caller's list, journal first. Media files stay."""
    s, api = (env or _env())[:2]
    listed = {it["id"] for it in items}
    journal = work / "journal.jsonl"
    attached: dict[int, list[int]] = {}
    for line in journal.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("attached") and row.get("id") in listed:      # ownership is re-proved against the live images below
            attached[row["id"]] = list(row["attached"])
    detached, left_alone = [], []
    for pid, mine in sorted(attached.items()):
        cur = _rest(s, "GET", f"{api}/products/{pid}", params={"_fields": "id,images"}).json()
        current = [im.get("id") for im in cur.get("images", [])]
        if sorted(current) != sorted(mine):
            left_alone.append([pid, "images changed since this run attached them"])
            continue
        _append(journal, {"id": pid, "undo_before_images": current, "time": _now()})
        r = _rest(s, "PUT", f"{api}/products/{pid}", json={"images": []})
        _append(journal, {"id": pid, "undone": r.status_code == 200, "time": _now()})
        (detached if r.status_code == 200 else left_alone).append(pid if r.status_code == 200 else [pid, f"HTTP {r.status_code}"])
    return {"detached": len(detached), "of": len(attached), "left_alone": left_alone,
            "note": "media files stay in the library"}


def main() -> int:
    if len(sys.argv) < 4 or sys.argv[1] not in ("build", "apply", "undo"):
        raise SystemExit(__doc__)
    mode = sys.argv[1]
    items = load_list(pathlib.Path(sys.argv[2]))
    work = pathlib.Path(sys.argv[3])
    fn = {"build": build, "apply": apply, "undo": undo}[mode]
    print(json.dumps(fn(items, work)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
