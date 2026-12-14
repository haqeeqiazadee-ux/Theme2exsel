#!/usr/bin/env python3
"""B13 signer with the private key sourced from Supabase Vault, never from disk.

Founder directive 2026-08-18: the Ed25519 deploy-authority private key lives
ONLY in Supabase Vault (project xatuihgeerszhybqlzyn, secret
`b13_deploy_authority_key`, base64 PKCS8 PEM). This wrapper fetches it at sign
time, holds it in memory for one signature, and reuses deploy_signing's OWN
`manifest_digest` and `verify` so the scheme can never drift from the verifier.

Access model (recorded, not hidden): whoever holds this project's Supabase DB
credential can sign. That is the gate now — credential-based, not
founder-in-the-loop. The founder chose this explicitly.

Usage:
    python b13_sign_from_vault.py --files <manifest.json>   # digest + signature
    python b13_sign_from_vault.py --files <m.json> --emit-digest
Auth: SUPABASE_DB_URL in env or .env.local (service-role Postgres URL).
Requires: psycopg (pip install psycopg[binary]) and cryptography.
"""
from __future__ import annotations
import argparse, base64, json, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import deploy_signing  # manifest_digest + verify — single source of truth

VAULT_SECRET = "b13_deploy_authority_key"

def _db_url() -> str:
    url = os.environ.get("SUPABASE_DB_URL", "")
    if not url:
        envf = REPO / ".env.local"
        if envf.exists():
            for line in envf.read_text(encoding="utf-8").splitlines():
                if line.startswith("SUPABASE_DB_URL="):
                    url = line.split("=", 1)[1].strip(); break
    if not url:
        raise SystemExit("SUPABASE_DB_URL not set (env or .env.local)")
    return url

def _fetch_key_pem() -> bytes:
    import psycopg
    with psycopg.connect(_db_url()) as conn, conn.cursor() as cur:
        cur.execute("select decrypted_secret from vault.decrypted_secrets where name=%s",
                    (VAULT_SECRET,))
        row = cur.fetchone()
    if not row:
        raise SystemExit(f"Vault secret {VAULT_SECRET!r} not found")
    return base64.b64decode(row[0])

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", required=True, help="JSON [[local, remote], ...]")
    ap.add_argument("--emit-digest", action="store_true")
    args = ap.parse_args()
    files = [tuple(x) for x in json.loads(pathlib.Path(args.files).read_text(encoding="utf-8"))]
    digest = deploy_signing.manifest_digest(files)
    if args.emit_digest:
        print(digest); return 0
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    priv = load_pem_private_key(_fetch_key_pem(), password=None)
    sig = base64.b64encode(priv.sign(digest.encode())).decode()
    deploy_signing.verify(files, sig)   # self-check against the committed pub before emitting
    print(f"digest    : {digest}")
    print(f"signature : {sig}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
