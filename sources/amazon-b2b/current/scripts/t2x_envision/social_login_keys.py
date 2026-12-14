#!/usr/bin/env python3
"""Send the envision-connect.com social sign-in keys from .env.local to the store, never printing them.

Reads ENVISION_{GOOGLE,FACEBOOK,AMAZON}_CLIENT_ID and _CLIENT_SECRET from .env.local (publish_pick_pages.env()).
A provider is written only when both values are present; providers already stored and absent from .env.local are kept.
The JSON goes to `wp option update envision_social_login --format=json --autoload=no` on stdin over SSH, the same
pattern as security/exsel-shield/deploy.py, so no value reaches a command line, a log or this script's output.

  python C:/q/envision-hourly-stock/via_uk.py scripts/t2x_envision/social_login_keys.py [--clear google,facebook]

Prints one JSON receipt line: which providers are configured on the store afterwards (names only).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "roadmap" / "phase2" / "amazon_own" / "prototype" / "publish"))
import live_theme_sync  # noqa: E402
import publish_pick_pages  # noqa: E402

DOCROOT = "domains/xtreme-sols.com/public_html"
WP = f"cd {DOCROOT} && wp --skip-plugins --skip-themes --quiet option"
PROVIDERS = ("google", "facebook", "amazon")


def run(client, cmd: str, data: bytes | None = None, timeout: int = 120) -> tuple[int, str]:
    stdin, out, _ = client.exec_command(cmd, timeout=timeout)
    if data is not None:
        stdin.write(data)
    stdin.channel.shutdown_write()
    text = out.read().decode("utf-8", "replace")
    return out.channel.recv_exit_status(), text


def read_current(client) -> dict:
    """The stored providers. Starts from {} only when the option is confirmed absent; an unreadable or malformed value
    stops the run, so a failed read can never be written back as an empty map (Codex full-QA KEY-01)."""
    code, text = run(client, f"{WP} get envision_social_login --format=json 2>/dev/null")
    if code == 0:
        try:
            value = json.loads(text) if text.strip() else None
        except json.JSONDecodeError:
            value = None
        if isinstance(value, list) and not value:
            return {}  # an empty PHP array reads back as []
        if not isinstance(value, dict):
            raise SystemExit('{"verdict": "FAIL", "detail": "stored option is not a readable map; nothing written"}')
        return value
    code, names = run(client, f"{WP} list --search=envision_social_login --field=option_name 2>/dev/null")
    if code == 0 and not names.strip():
        return {}  # confirmed absent: a first run starts from an empty map
    raise SystemExit('{"verdict": "FAIL", "detail": "could not read the stored option; nothing written"}')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clear", default="", help="comma-separated providers to remove from the store")
    args = ap.parse_args()
    clear = {p.strip() for p in args.clear.split(",") if p.strip()}
    if clear - set(PROVIDERS):
        raise SystemExit(f"--clear takes only {', '.join(PROVIDERS)}")
    env = publish_pick_pages.env()
    c = live_theme_sync.client()
    try:
        current = read_current(c)
        before = dict(current)
        written = []
        for p in PROVIDERS:
            cid = env.get(f"ENVISION_{p.upper()}_CLIENT_ID", "").strip()
            sec = env.get(f"ENVISION_{p.upper()}_CLIENT_SECRET", "").strip()
            if p in clear:
                current.pop(f"{p}_id", None)
                current.pop(f"{p}_secret", None)
            elif cid and sec:
                current[f"{p}_id"], current[f"{p}_secret"] = cid, sec
                written.append(p)
        # update_option() refuses an unchanged value and WP-CLI reports that as an error, so only a change is written.
        code = 0 if current == before else run(c, f"{WP} update envision_social_login --format=json --autoload=no", json.dumps(current).encode())[0]
        if code != 0:
            raise SystemExit('{"verdict": "FAIL", "detail": "wp option update failed"}')
        code, text = run(c, f"{WP} get envision_social_login --format=json")
        try:
            stored = json.loads(text) if code == 0 and text.strip() else None
        except json.JSONDecodeError:
            stored = None
        if stored is None:
            raise SystemExit('{"verdict": "FAIL", "detail": "could not read the option back"}')
        if isinstance(stored, list) and not stored:
            stored = {}  # an empty PHP array comes back as []
        if not isinstance(stored, dict):  # any other shape is a broken store, never an empty map (Codex KEY-02)
            raise SystemExit('{"verdict": "FAIL", "detail": "stored option read back in an unexpected shape"}')
        if stored != current:  # compared in memory; no value is printed
            raise SystemExit('{"verdict": "FAIL", "detail": "stored option differs from what was written"}')
        configured = [p for p in PROVIDERS if stored.get(f"{p}_id") and stored.get(f"{p}_secret")]
        purge = run(c, f"cd {DOCROOT} && wp --skip-plugins=one-click-demo-import litespeed-purge all --quiet")[0]
        if purge != 0:
            raise SystemExit('{"verdict": "FAIL", "detail": "stored, but the LiteSpeed purge failed"}')
    finally:
        c.close()
    print(json.dumps({"verdict": "PASS", "written": written, "cleared": sorted(clear), "configured": configured}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
