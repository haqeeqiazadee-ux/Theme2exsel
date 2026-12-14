"""Detached-signature authority for live deploys (B13).

WHAT THIS REPLACES
    `require_live_mutation_authority()` was an UNCONDITIONAL hard stop, honestly
    labelled: "no signature, key or flag will open it, because the verifier has
    not been written." This is that verifier.

THE PROPERTY IT GIVES YOU
    A signature authorises ONE EXACT SET OF FILE CONTENTS, not "a deploy". The
    manifest digest covers every (local -> remote) pair AND the sha256 of each
    file's bytes, so changing one character in one file invalidates the
    signature. You cannot sign a review and then ship something else.

WHO HOLDS WHAT -- read this before generating keys
    The PRIVATE key belongs to the deploy authority (founder/Codex) and must
    never enter this repository, this machine's working tree, or an agent's
    context. The PUBLIC key is committed, so the verifier is auditable by
    anyone.

    An agent that both writes this verifier and holds the signing key has not
    implemented a gate, it has removed one. That separation is the entire point:
    the code below can prove a deploy was authorised; it cannot authorise one.

WHY Ed25519
    Small keys, no parameter choices to get wrong, deterministic signatures, and
    `cryptography` is already a dependency. RSA would invite a key-size decision
    nobody wants to relitigate at deploy time.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[3]
PUBKEY = pathlib.Path(__file__).resolve().parent / "deploy_authority.pub"


class SignatureError(RuntimeError):
    """The deploy is not authorised. Never caught to permit a deploy."""


def manifest_digest(files: list[tuple[str, str]]) -> str:
    """SHA-256 over the manifest AND the content of every file in it.

    Canonical by construction: entries are sorted and serialised with separators
    fixed, so two machines computing this from the same tree agree byte for byte.
    A digest over the file LIST alone would let anyone change file contents after
    signing, which is the attack this exists to stop.
    """
    entries = []
    for local, remote in sorted(files):
        p = REPO / local
        if not p.exists():
            raise SignatureError(f"manifest names a missing file: {local}")
        entries.append({
            "remote": remote,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        })
    blob = json.dumps(entries, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def _load_public_key():
    if not PUBKEY.exists():
        raise SignatureError(
            f"no deploy authority public key at {PUBKEY}. Generate a keypair "
            "with `python deploy_signing.py keygen` on the AUTHORITY's machine, "
            "commit the .pub, and keep the private key off this repo.")
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    return load_pem_public_key(PUBKEY.read_bytes())


def verify(files: list[tuple[str, str]], signature_b64: str) -> str:
    """Verify a detached signature over the manifest digest.

    Returns the digest on success. RAISES on every failure path -- there is no
    boolean for a caller to forget to check, and no branch that returns
    "unverified but proceed".
    """
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    digest = manifest_digest(files)
    key = _load_public_key()
    if not isinstance(key, Ed25519PublicKey):
        raise SignatureError("deploy authority key is not Ed25519")
    try:
        sig = base64.b64decode(signature_b64.strip(), validate=True)
    except Exception as exc:
        raise SignatureError(f"signature is not valid base64: {exc}") from None
    try:
        key.verify(sig, digest.encode())
    except InvalidSignature:
        raise SignatureError(
            f"SIGNATURE DOES NOT MATCH this manifest (digest {digest[:16]}...). "
            "Either the files changed after signing, or the signature was made "
            "by a different key. Re-review and re-sign; do not bypass."
        ) from None
    return digest


# ----------------------------------------------------------------- CLI

def _keygen(out_dir: pathlib.Path) -> None:
    """Run this on the AUTHORITY's machine. Never in CI, never by an agent."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    out_dir.mkdir(parents=True, exist_ok=True)
    priv = Ed25519PrivateKey.generate()
    priv_path = out_dir / "deploy_authority.key"
    pub_path = out_dir / "deploy_authority.pub"
    priv_path.write_bytes(priv.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()))
    pub_path.write_bytes(priv.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo))
    print(f"PRIVATE KEY -> {priv_path}")
    print("  Move this OFF this machine. Do not commit it. Do not paste it into")
    print("  a chat, an agent context, or a CI variable that agents can read.")
    print(f"PUBLIC KEY  -> {pub_path}")
    print(f"  Commit this to {PUBKEY.relative_to(REPO)} so the verifier is auditable.")


def _sign(files_json: pathlib.Path, key_path: pathlib.Path) -> None:
    """Sign a manifest digest. Run on the AUTHORITY's machine."""
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    files = [tuple(x) for x in json.loads(files_json.read_text(encoding="utf-8"))]
    digest = manifest_digest(files)
    priv = load_pem_private_key(key_path.read_bytes(), password=None)
    sig = base64.b64encode(priv.sign(digest.encode())).decode()
    print(f"digest    : {digest}")
    print(f"signature : {sig}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    kg = sub.add_parser("keygen", help="generate an authority keypair")
    kg.add_argument("--out", default=".", help="directory for the keypair")
    sg = sub.add_parser("sign", help="sign a manifest (authority only)")
    sg.add_argument("--files", required=True, help="JSON [[local, remote], ...]")
    sg.add_argument("--key", required=True, help="path to the PRIVATE key")
    dg = sub.add_parser("digest", help="print the digest of the live manifest")
    args = ap.parse_args()

    if args.cmd == "keygen":
        _keygen(pathlib.Path(args.out))
    elif args.cmd == "sign":
        _sign(pathlib.Path(args.files), pathlib.Path(args.key))
    elif args.cmd == "digest":
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from deploy_amazon_own import FILES
        print(manifest_digest(list(FILES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
