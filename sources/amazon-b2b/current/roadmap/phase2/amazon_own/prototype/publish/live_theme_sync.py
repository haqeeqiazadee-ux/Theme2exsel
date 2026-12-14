"""Pull or push the live theme2exsel files over the SSH command channel.

SFTP stalls on this host for some files, so files travel as a tar stream through `exec`:

  python -X utf8 publish/live_theme_sync.py pull <local_dir> [--site shop|envision|envision-mu]
      the whole theme (images and fonts excluded) into <local_dir>
  python -X utf8 publish/live_theme_sync.py push <local_dir> <rel_path> [<rel_path> ...] [--site shop|envision|envision-mu]
      the named files back, after copying each live file to <file>.bak-<UTC> on the server,
      then every pushed file's live SHA-256 is compared with the local bytes (exit 1 on any mismatch)
  python -X utf8 publish/live_theme_sync.py run "<shell command>" [--site shop|envision|envision-mu]
      one command in the theme directory (for quick checks)

--site defaults to shop, which is exsel.shop's docroot. Envision is a different store with different theme
bytes, so a push never crosses over: pass --site envision to reach it, or --site envision-mu for its mu-plugins.

Credentials: .env.local through publish_pick_pages.env(); never printed. The account holding both stores is
WP_SSH_*_TRADE. The older WP_SSH_* + WP_SSH_PASSWORD_ENVISION login is rejected by the host since the 2026-11 move.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import pathlib
import shlex
import sys
import tarfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import paramiko  # noqa: E402
from publish_pick_pages import env  # noqa: E402

THEMES = {
    "shop": "domains/shop.exsel.ai/public_html/wp-content/themes/theme2exsel",
    "envision": "domains/xtreme-sols.com/public_html/wp-content/themes/theme2exsel",
    "envision-mu": "domains/xtreme-sols.com/public_html/wp-content/mu-plugins",
}
THEME = THEMES["shop"]


def client() -> paramiko.SSHClient:
    e = env()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(e["WP_SSH_HOST_TRADE"], port=int(e["WP_SSH_PORT_TRADE"]), username=e["WP_SSH_USER_TRADE"],
              password=e["WP_SSH_PASSWORD_TRADE"], timeout=30, allow_agent=False, look_for_keys=False)
    return c


def pull(local: pathlib.Path, theme: str = THEME) -> None:
    c = client()
    _, o, e = c.exec_command(f"cd ~/{theme} && tar czf - --exclude=assets/img --exclude=assets/fonts .", timeout=600)
    data = o.read()
    c.close()
    local.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        t.extractall(local, filter="data")
    print(f"pulled {len(data) // 1024} KB into {local}")


def live_sha_mismatches(local: pathlib.Path, rels: list[str], remote_listing: str) -> list[str]:
    """Pushed paths whose live SHA-256 differs from the local bytes, or which the live listing does not show."""
    live = {}
    for line in remote_listing.splitlines():
        parts = line.split(None, 1)
        if len(parts) == 2:
            live[parts[1].strip().removeprefix("./")] = parts[0]
    return [rel for rel in rels if live.get(rel) != hashlib.sha256((local / rel).read_bytes()).hexdigest()]


def push(local: pathlib.Path, rels: list[str], theme: str = THEME) -> int:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for rel in rels:
            t.add(str(local / rel), arcname=rel)
    c = client()
    backups = " && ".join(f"( [ -f {shlex.quote(r)} ] && cp {shlex.quote(r)} {shlex.quote(r)}.bak-{stamp} || true )" for r in rels)
    stdin, o, e = c.exec_command(f"cd ~/{theme} && {backups} && tar xzf - && echo PUSHED", timeout=600)
    stdin.write(buf.getvalue())
    stdin.channel.shutdown_write()
    print(o.read().decode().strip(), e.read().decode().strip()[-300:], f"backups *.bak-{stamp}")
    quoted = " ".join(shlex.quote(r) for r in rels)
    _, o, _ = c.exec_command(f"cd ~/{theme} && sha256sum {quoted}", timeout=300)
    bad = live_sha_mismatches(local, rels, o.read().decode("utf-8", "replace"))
    c.close()
    print(f"verified {len(rels) - len(bad)}/{len(rels)} files by SHA-256" + (f"; MISMATCH: {bad}" if bad else ""))
    return 1 if bad else 0


def run(cmd: str, theme: str = THEME) -> None:
    c = client()
    _, o, e = c.exec_command(f"cd ~/{theme} && {cmd}", timeout=600)
    print(o.read().decode("utf-8", "replace"), e.read().decode("utf-8", "replace")[-600:])
    c.close()


def split_site(argv: list[str]) -> tuple[str, list[str]]:
    """The theme path for --site, and the arguments without it. An unknown site stops the run before any connection."""
    if "--site" not in argv:
        return THEME, argv
    i = argv.index("--site")
    name = argv[i + 1] if i + 1 < len(argv) else ""
    if name not in THEMES:
        raise SystemExit(f"--site must be one of {sorted(THEMES)}")
    return THEMES[name], argv[:i] + argv[i + 2:]


if __name__ == "__main__":
    site_theme, args = split_site(sys.argv[1:])
    action = args[0] if args else ""
    if action == "pull":
        pull(pathlib.Path(args[1]), site_theme)
    elif action == "push":
        raise SystemExit(push(pathlib.Path(args[1]), args[2:], site_theme))
    elif action == "run":
        run(args[1], site_theme)
    else:
        raise SystemExit(__doc__)
