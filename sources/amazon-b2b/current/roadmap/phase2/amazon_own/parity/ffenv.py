"""Lane-0 shared env/probe helper for WP-N parity rebuild.

Loads .env.local WITHOUT ever printing secret values. Provides an authenticated
opener for the dev clone (HTTP basic auth) and a small GET probe.
"""
from __future__ import annotations

import base64
import gzip
import io
import os
import pathlib
import time
import urllib.error
import urllib.request

REPO = pathlib.Path(__file__).resolve().parents[4]
ENV_FILE = REPO / ".env.local"
RUNPOD_ENV_FILE = REPO / ".secrets" / "runpod" / "crm-engine.env"

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
)


def _read_env_file(path: pathlib.Path, env: dict[str, str]) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    _read_env_file(ENV_FILE, env)
    _read_env_file(RUNPOD_ENV_FILE, env)
    if not env:
        raise SystemExit(f"BLOCKED: neither {ENV_FILE} nor {RUNPOD_ENV_FILE} found")
    return env


def require(env: dict[str, str], *keys: str) -> list[str]:
    missing = [k for k in keys if not env.get(k)]
    if missing:
        raise SystemExit(f"BLOCKED: missing env keys: {', '.join(missing)}")
    return [env[k] for k in keys]


def dev_base(env: dict[str, str]) -> str:
    return env["WP_DEV_URL"].rstrip("/")


def basic_header(env: dict[str, str]) -> str:
    user, pwd = require(env, "WP_DEV_HTTP_USER", "WP_DEV_HTTP_PASSWORD")
    token = base64.b64encode(f"{user}:{pwd}".encode()).decode()
    return f"Basic {token}"


def get(url: str, env: dict[str, str], timeout: int = 45, retries: int = 2):
    """Authenticated GET. Returns (status, headers, body_bytes, elapsed_ms)."""
    req = urllib.request.Request(url)
    req.add_header("User-Agent", _UA)
    req.add_header("Accept-Encoding", "gzip")
    req.add_header("Authorization", basic_header(env))
    last: Exception | None = None
    for attempt in range(retries + 1):
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
                return r.status, dict(r.headers), raw, int((time.time() - t0) * 1000)
        except urllib.error.HTTPError as e:
            raw = e.read()
            if e.headers.get("Content-Encoding") == "gzip":
                try:
                    raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
                except OSError:
                    pass
            return e.code, dict(e.headers), raw, int((time.time() - t0) * 1000)
        except Exception as e:  # noqa: BLE001
            last = e
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise SystemExit(f"BLOCKED: GET {url} failed after retries: {last!r}")
