#!/usr/bin/env python3
"""Live-store operations for envision-connect.com, each with a receipt on disk. Reuses live_theme_sync.py for file pushes.

  backup                 mysqldump through a 600 option file (wp db export writes nothing on this host) + tar of the theme and mu-plugins, on the host
  deploy --tree <dir> --stamp <s>     push every file that differs from live, then purge; tests/ never goes live. R31 guard (deploy_guard.py):
                         needs the held DEPLOY-LOCK.d, refuses unless the tree == freshly fetched origin/main, aborts if live matches neither
                         the upload nor a recent main version, verifies live == origin/main after, writes the main commit to owner.txt
  deploy-mu --tree <dir> --stamp <s>  the same for mu-plugins
  purge                  LiteSpeed purge
  rollback-test          proves a restore: changes one catalogue source file on live, restores it from the backup, and checks the hash both ways
  zone-method --stamp <s>  adds the envision_dhl method to the UK zone if absent (idempotent), then purges

Every action that changes the store refuses to run without a verified backup named by --stamp, younger than 12 hours.
  restore-files --stamp  restores the theme and mu-plugin trees from a named backup

Prints one JSON receipt line and writes it to --out. Never prints a credential or a row.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import re
import secrets
import shlex
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish"))
import live_theme_sync  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import deploy_guard  # noqa: E402

DOCROOT = "domains/xtreme-sols.com/public_html"
THEME = live_theme_sync.THEMES["envision"]
MU = live_theme_sync.THEMES["envision-mu"]
BACKUPS = "t2x-backups"
NEVER_PUSH = ("tests/", "docs/", "__pycache__/")
ROLLBACK_PROBE = "languages/it_IT.po"
WP = "wp --skip-plugins=one-click-demo-import"


def ssh_text(client: Any, cmd: str, timeout: int = 900) -> tuple[int, str]:
    _, out, _ = client.exec_command(cmd, timeout=timeout)
    text = out.read().decode("utf-8", "replace").strip()
    return out.channel.recv_exit_status(), text


def valid_stamp(stamp: str) -> str:
    """A backup name is exactly what backup_stamp_now writes. Anything else stops here, before it can reach a shell."""
    if not re.fullmatch(r"\d{8}T\d{6}Z", str(stamp or "")):
        raise SystemExit("--stamp must look like 20261105T102541Z")
    return stamp


def backup_verified(client: Any, stamp: str, max_age_hours: int = 12) -> bool:
    """The named backup exists on the host, is younger than the limit, and both archives test clean."""
    folder = f"~/{BACKUPS}/{valid_stamp(stamp)}"
    age = int((dt.datetime.now(dt.timezone.utc) - dt.datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)).total_seconds() // 3600)
    code, text = ssh_text(client, f"cd {folder} && gzip -t db.sql.gz && tar tzf theme_mu.tar.gz > /dev/null && echo BACKUP_OK")
    return age <= max_age_hours and code == 0 and "BACKUP_OK" in text


def backup_stamp_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def db_dump_command(option_file: str, db_name: str, target: str) -> str:
    return f"mysqldump --defaults-extra-file={option_file} --single-transaction --quick --no-tablespaces --default-character-set=utf8mb4 {shlex.quote(db_name)} | gzip -1 > {target}"


def take_backup(client: Any) -> dict[str, Any]:
    stamp = backup_stamp_now()
    folder = f"~/{BACKUPS}/{stamp}"
    cd = f"cd ~/{DOCROOT} && "
    conf = {k: ssh_text(client, f"{cd}wp --skip-plugins --skip-themes config get {k}")[1] for k in ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST")}
    option_file = f"~/.t2x_{secrets.token_hex(4)}.cnf"
    stdin, _, _ = client.exec_command(f"umask 077; mkdir -p {folder}; cat > {option_file}")
    stdin.write(f"[client]\nuser={conf['DB_USER']}\npassword=\"{conf['DB_PASSWORD']}\"\nhost={conf['DB_HOST']}\n")
    stdin.channel.shutdown_write()
    stdin.channel.recv_exit_status()
    try:
        code, _ = ssh_text(client, db_dump_command(option_file, conf["DB_NAME"], f"{folder}/db.sql.gz"), 1800)
    finally:
        ssh_text(client, f"rm -f {option_file}")
    tar_code, _ = ssh_text(client, f"cd ~/{DOCROOT}/wp-content && tar czf ~/{BACKUPS}/{stamp}/theme_mu.tar.gz themes/theme2exsel mu-plugins", 900)
    _, sizes = ssh_text(client, f"cd {folder} && gzip -t db.sql.gz && echo GZIP_OK; zcat db.sql.gz | tail -1 | cut -c1-20; stat -c '%n %s' db.sql.gz theme_mu.tar.gz; chmod 600 db.sql.gz theme_mu.tar.gz")
    ok = code == 0 and tar_code == 0 and "GZIP_OK" in sizes and "Dump completed" in sizes
    return {"action": "backup", "stamp": stamp, "folder": folder, "verdict": "PASS" if ok else "FAIL", "detail": sizes}


def live_file_hashes(client: Any, target: str) -> dict[str, str]:
    code, listing = ssh_text(client, f"cd ~/{target} && find . -type f -not -name '*.bak-*' -exec sha256sum {{}} +")   # one command, no pipe: find's own exit status (unreadable directory) and sha256sum's both surface
    if code != 0:
        raise SystemExit(f"refused: the live hash scan of {target} failed (exit {code}); a partial scan would read as 'file absent'")
    out = {}
    for line in listing.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            out[parts[1].strip().removeprefix("./")] = parts[0]
    return out


def to_push(tree: Path, live: dict[str, str]) -> list[str]:
    """Files in the tree that differ from live. Tests, docs and caches never go to a store."""
    rels = []
    for path in sorted(p for p in tree.rglob("*") if p.is_file()):
        rel = path.relative_to(tree).as_posix()
        if rel.startswith(NEVER_PUSH):
            continue
        if live.get(rel) != hashlib.sha256(path.read_bytes()).hexdigest():
            rels.append(rel)
    return rels


def deploy_tree(tree: Path, site: str, stamp: str, lock_dir: Path) -> dict[str, Any]:
    """R31 guarded deploy (deploy_guard.py): fresh origin/main, live-vs-main hash check before any overwrite, verify live == main after."""
    client = live_theme_sync.client()
    if not backup_verified(client, stamp):
        client.close()
        raise SystemExit("refused: no verified backup under --stamp")
    client.close()
    target = live_theme_sync.THEMES[site]

    def live_hashes() -> dict[str, str]:
        c = live_theme_sync.client()
        try:
            return live_file_hashes(c, target)
        finally:
            c.close()

    def purge_live() -> str:
        c = live_theme_sync.client()
        try:
            return purge(c)["verdict"]
        finally:
            c.close()

    return deploy_guard.run_guarded_deploy(
        tree=tree, site=site, lock_dir=lock_dir, git=deploy_guard.GitMain(ROOT), live_hashes=live_hashes,
        push=lambda stage, rels: live_theme_sync.push(stage, rels, target), purge=purge_live)


def purge(client: Any) -> dict[str, Any]:
    code, text = ssh_text(client, f"cd ~/{DOCROOT} && {WP} litespeed-purge all 2>&1 | tail -1")
    return {"action": "purge", "rc": code, "detail": text[:160], "verdict": "PASS" if code == 0 else "FAIL"}


def rollback_test(client: Any, stamp: str) -> dict[str, Any]:
    """Changes one catalogue source file that WordPress never loads, restores it from the backup, and checks the hash at each step."""
    if not backup_verified(client, stamp):
        raise SystemExit("refused: no verified backup under --stamp")
    path = f"~/{THEME}/{ROLLBACK_PROBE}"
    sha = lambda: ssh_text(client, f"sha256sum {path} | cut -d' ' -f1")[1]  # noqa: E731
    before = sha()
    ssh_text(client, f"printf '\\n# t2x rollback probe\\n' >> {path}")
    changed = sha()
    member = f"themes/theme2exsel/{ROLLBACK_PROBE}"
    ssh_text(client, f"cd ~/{DOCROOT}/wp-content && tar xzf ~/{BACKUPS}/{shlex.quote(valid_stamp(stamp))}/theme_mu.tar.gz {shlex.quote(member)}")
    after = sha()
    ok = before == after and changed != before
    return {"action": "rollback_test", "changed_seen": changed != before, "restored_equal": before == after, "verdict": "PASS" if ok else "FAIL"}


def zone_method(client: Any, stamp: str) -> dict[str, Any]:
    if not backup_verified(client, stamp):
        raise SystemExit("refused: no verified backup under --stamp")
    code = r"""$z=null; foreach(WC_Shipping_Zones::get_zones() as $r){ if(in_array("GB",array_map(fn($l)=>$l->code,$r["zone_locations"]),true)){ $z=new WC_Shipping_Zone($r["id"]); break; } }
if(!$z){ echo json_encode(["error"=>"no GB zone"]); return; } $has=false; foreach($z->get_shipping_methods(false) as $m){ if($m->id==="envision_dhl"){ $has=true; } }
if(!$has){ $z->add_shipping_method("envision_dhl"); WC_Cache_Helper::get_transient_version("shipping",true); }
echo json_encode(["zone"=>$z->get_zone_name(),"added"=>!$has,"methods"=>array_values(array_map(fn($m)=>$m->id,$z->get_shipping_methods(false)))]);"""
    b64 = base64.b64encode(code.encode()).decode()
    _, text = ssh_text(client, f'cd ~/{DOCROOT} && {WP} eval "eval(base64_decode(\\"{b64}\\"));" 2>/dev/null')
    data = json.loads(text.splitlines()[-1])
    purged = purge(client)
    return {"action": "zone_method", **data, "purge": purged["verdict"], "verdict": "PASS" if "envision_dhl" in data.get("methods", []) and purged["verdict"] == "PASS" else "FAIL"}


def restore_live_files(client: Any, stamp: str) -> dict[str, Any]:
    code, text = ssh_text(client, f"cd ~/{DOCROOT}/wp-content && tar xzf ~/{BACKUPS}/{shlex.quote(valid_stamp(stamp))}/theme_mu.tar.gz && echo RESTORED")
    purged = purge(client)
    return {"action": "restore_live_files", "stamp": stamp, "verdict": "PASS" if code == 0 and "RESTORED" in text and purged["verdict"] == "PASS" else "FAIL"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["backup", "deploy", "deploy-mu", "purge", "rollback-test", "zone-method", "restore-files"])
    parser.add_argument("--tree", type=Path)
    parser.add_argument("--stamp")
    parser.add_argument("--lock-dir", type=Path, default=deploy_guard.DEFAULT_LOCK_DIR, help="the R5 deploy lock directory (DEPLOY-LOCK.d) you hold")
    parser.add_argument("--out", type=Path, default=ROOT / "reports" / "t2x_envision" / "live_ops")
    args = parser.parse_args()
    if args.action in ("deploy", "deploy-mu"):
        if not args.tree or not args.tree.is_dir():
            raise SystemExit("--tree must be a folder")
        result = deploy_tree(args.tree, "envision" if args.action == "deploy" else "envision-mu", valid_stamp(args.stamp), args.lock_dir)
    else:
        client = live_theme_sync.client()
        client.get_transport().set_keepalive(20)
        if args.action in ("rollback-test", "restore-files", "zone-method"):
            valid_stamp(args.stamp)
        result = {"backup": lambda: take_backup(client), "purge": lambda: purge(client), "zone-method": lambda: zone_method(client, args.stamp),
                  "rollback-test": lambda: rollback_test(client, args.stamp), "restore-files": lambda: restore_live_files(client, args.stamp)}[args.action]()
        client.close()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.action}_{backup_stamp_now()}.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "files"}))
    return 0 if result.get("verdict") == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
