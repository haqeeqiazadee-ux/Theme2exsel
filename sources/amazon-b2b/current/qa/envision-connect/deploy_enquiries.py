"""Audit or deploy Envision's account-first enquiry pages to its Hostinger install.

Reads the existing .env.local through the repository's credential loader. Never
prints credentials. Use --audit before --apply; --apply backs up every live file.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import os
import shlex
import sys
from pathlib import Path

import paramiko

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "integrations" / "qogita"))
from qogita_common import load_env_local  # noqa: E402

DOCROOT = "~/domains/xtreme-sols.com/public_html"
THEME = "roadmap/phase2/amazon_own/theme2exsel/inc"
MU = "roadmap/phase2/amazon_own/envision-connect/mu-plugins"
FILES = {
    f"{THEME}/{name}": f"wp-content/themes/theme2exsel/inc/{name}"
    for name in ("customizer.php", "home.php", "product.php", "quote.php")
}
FILES.update({
    f"{MU}/{name}": f"wp-content/mu-plugins/{name}"
    for name in ("envision-enquiries.php", "envision-enquiries.js", "envision-pages.css")
})
FILES[f"{MU}/envision-templates/page.php"] = "wp-content/mu-plugins/envision-templates/page.php"


def remote(client: paramiko.SSHClient, command: str, timeout: int = 60) -> str:
    _, stdout, stderr = client.exec_command(command, timeout=timeout)
    output = stdout.read().decode("utf-8", "replace").strip()
    error = stderr.read().decode("utf-8", "replace").strip()
    status = stdout.channel.recv_exit_status()
    if status:
        raise RuntimeError(f"remote command failed ({status}): {error[:300]}")
    return output


def connect(password_key: str) -> paramiko.SSHClient:
    load_env_local()
    required = ("WP_SSH_HOST", "WP_SSH_PORT", "WP_SSH_USER", password_key)
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError("Missing connection settings: " + ", ".join(missing))
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    client.connect(
        os.environ["WP_SSH_HOST"], port=int(os.environ["WP_SSH_PORT"]),
        username=os.environ["WP_SSH_USER"],
        password=os.environ[password_key], timeout=20,
        auth_timeout=20, banner_timeout=20,
    )
    return client


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--password-key", choices=("WP_SSH_PASSWORD_ENVISION", "WP_SSH_PASSWORD_FAIRFIELDS"), default="WP_SSH_PASSWORD_ENVISION")
    args = parser.parse_args()
    if args.audit == args.apply:
        parser.error("choose exactly one of --audit or --apply")
    client = connect(args.password_key)
    try:
        cd = "cd " + DOCROOT + " && "
        active = remote(client, cd + "wp option get stylesheet --skip-plugins=one-click-demo-import")
        site = remote(client, cd + "wp option get home --skip-plugins=one-click-demo-import")
        if active != "theme2exsel" or site.rstrip("/") != "https://envision-connect.com":
            raise RuntimeError(f"wrong WordPress install: theme={active}, home={site}")
        print("verified", site, active, flush=True)
        for local, target in FILES.items():
            source = ROOT / local
            if not source.is_file():
                raise RuntimeError(f"local file missing: {local}")
            wanted = hashlib.sha256(source.read_bytes()).hexdigest()
            current = remote(client, cd + f"if test -f {shlex.quote(target)}; then sha256sum {shlex.quote(target)} | cut -d' ' -f1; else echo MISSING; fi")
            print(target, "live=" + current, "local=" + wanted, flush=True)
        if args.audit:
            return 0
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = f"~/theme-backups/envision-enquiry-{stamp}"
        remote(client, f"mkdir -p {backup} && " + cd + "for p in " + " ".join(shlex.quote(t) for t in FILES.values()) + f"; do if test -f \"$p\"; then mkdir -p {backup}/\"$(dirname \"$p\")\"; cp -p \"$p\" {backup}/\"$p\"; fi; done")
        print("backup", backup, flush=True)
        # Load all candidate files into an inaccessible temp directory and lint
        # before changing the first live file.
        staging = f"~/theme-backups/envision-enquiry-stage-{stamp}"
        remote(client, f"mkdir -p {staging}")
        ordered = sorted(FILES, key=lambda name: name.endswith("envision-enquiries.php"))
        for index, local in enumerate(ordered):
            encoded = base64.b64encode((ROOT / local).read_bytes()).decode("ascii")
            stage = f"{staging}/{index}"
            remote(client, f"printf %s {shlex.quote(encoded)} | base64 -d > {stage}", timeout=120)
            if local.endswith(".php"):
                remote(client, f"php -l {stage}")
            actual = remote(client, f"sha256sum {stage} | cut -d' ' -f1")
            expected = hashlib.sha256((ROOT / local).read_bytes()).hexdigest()
            if actual != expected:
                raise RuntimeError(f"hash mismatch in staging: {local}")
        for index, local in enumerate(ordered):
            stage = f"{staging}/{index}"
            target = FILES[local]
            remote(client, cd + f"mkdir -p {shlex.quote(str(Path(target).parent))} && cp {stage} {shlex.quote(target)}")
            actual = remote(client, cd + f"sha256sum {shlex.quote(target)} | cut -d' ' -f1")
            expected = hashlib.sha256((ROOT / local).read_bytes()).hexdigest()
            if actual != expected:
                raise RuntimeError(f"hash mismatch after upload: {target}")
            print("deployed", target, actual, flush=True)
        for slug, title in (("how-trade-buying-works", "How trade buying works"), ("trade-enquiry", "Trade enquiry")):
            exists = remote(client, cd + f"wp post list --post_type=page --name={shlex.quote(slug)} --field=ID --skip-plugins=one-click-demo-import")
            if not exists:
                new_id = remote(client, cd + f"wp post create --post_type=page --post_status=publish --post_name={shlex.quote(slug)} --post_title={shlex.quote(title)} --porcelain --skip-plugins=one-click-demo-import")
                print("page-created", slug, new_id, flush=True)
            else:
                print("page-exists", slug, exists, flush=True)
        remote(client, cd + "wp cache flush --skip-plugins=one-click-demo-import")
        print("complete", backup, flush=True)
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
