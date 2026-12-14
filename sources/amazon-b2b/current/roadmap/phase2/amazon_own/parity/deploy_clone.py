"""WP-N Lane-0: deploy theme files to the DEV CLONE only.

This is NOT `deploy_amazon_own.py` and must never become it. That deployer targets
production; this one is physically incapable of doing so because every remote path
goes through DevSSH's dev-docroot guard.

Sequence per file, aborting the whole run on any failure:
  1. hash-diff local vs remote (the WP-I standing caution: the shared manifest can
     carry another session's edits, so never upload blind);
  2. back up the current remote file OUTSIDE the web document root;
  3. verify the backup's SHA-256 equals the pre-upload remote SHA-256;
  4. upload to a temp name, read back, compare hashes, then atomically move;
  5. on-box `php -l` on the deployed file -- restore from backup and abort on failure;
  6. purge the clone's page cache.

Usage:
    python deploy_clone.py --files single-product.php ff-amz-chrome.php
    python deploy_clone.py --files ... --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import posixpath
import shlex
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devssh import DevSSH  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]

# local repo path -> remote filename under wp-content/themes/electro-child/
SOURCES = {
    "single-product.php": "roadmap/phase2/amazon_own/single-product.php",
    "ff-amz-own-shop-shell.php": "roadmap/phase2/amazon_own/ff-amz-own-shop-shell.php",
    "ff-amz-woo-page-shell.php": "roadmap/phase2/amazon_own/ff-amz-woo-page-shell.php",
    "taxonomy-product_cat.php": "roadmap/phase2/amazon_own/taxonomy-product_cat.php",
    "archive-product.php": "roadmap/phase2/amazon_own/archive-product.php",
    "search.php": "roadmap/phase2/amazon_own/search.php",
    "page-cart.php": "roadmap/phase2/amazon_own/page-cart.php",
    "page-checkout.php": "roadmap/phase2/amazon_own/page-checkout.php",
    "page-my-account.php": "roadmap/phase2/amazon_own/page-my-account.php",
    "amazon-home.php": "roadmap/phase2/homepage_build/amazon-home.php",
    "ff-amz-chrome.php": "roadmap/phase2/amazon_exact/ff-amz-chrome.php",
    "functions.php": "roadmap/phase2/amazon_own/functions.php",
    "ff-amz-tokens.php": "roadmap/phase2/amazon_own/ff-amz-tokens.php",
    "ff-amz-assets.php": "roadmap/phase2/amazon_own/ff-amz-assets.php",
    # WP-R: functions.php requires these two UNGUARDED (no file_exists), so a
    # functions.php deploy without them is a runtime fatal. They must be
    # deployable by this clone workflow or the privacy fix can never be proven.
    "ff-amz-privacy.php": "roadmap/phase2/amazon_own/ff-amz-privacy.php",
    # pod-007/blocker-9 (2026-08-11): the payment integration set. Same defect
    # class as the main deployer's manifest gap -- this map predated the files.
    # All are file_exists-guarded in functions.php, so a partial set cannot
    # fatal; the batch still rolls back if any probe fails.
    "ff-amz-pod.php": "roadmap/phase2/amazon_own/ff-amz-pod.php",
    "ff-amz-prepaid.php": "roadmap/phase2/amazon_own/ff-amz-prepaid.php",
    "ff-amz-country-policy.php": "roadmap/phase2/amazon_own/ff-amz-country-policy.php",
    "ff-amz-checkout-policy.php": "roadmap/phase2/amazon_own/ff-amz-checkout-policy.php",
    "ff-amz-verify.php": "roadmap/phase2/amazon_own/ff-amz-verify.php",
    "ff-amz-payment-presentation.php": "roadmap/phase2/amazon_own/ff-amz-payment-presentation.php",
    "ff-amz-region.php": "roadmap/phase2/amazon_own/ff-amz-region.php",
    "ff-exsel-assist.php": "roadmap/phase2/amazon_own/ff-exsel-assist.php",
    "emails/admin-cancelled-order.php": "roadmap/phase2/amazon_own/emails/admin-cancelled-order.php",
    "emails/admin-failed-order.php": "roadmap/phase2/amazon_own/emails/admin-failed-order.php",
    "emails/admin-new-order.php": "roadmap/phase2/amazon_own/emails/admin-new-order.php",
    "emails/base-email-layout.php": "roadmap/phase2/amazon_own/emails/base-email-layout.php",
    "emails/customer-completed-order.php": "roadmap/phase2/amazon_own/emails/customer-completed-order.php",
    "emails/customer-invoice.php": "roadmap/phase2/amazon_own/emails/customer-invoice.php",
    "emails/customer-new-account.php": "roadmap/phase2/amazon_own/emails/customer-new-account.php",
    "emails/customer-note.php": "roadmap/phase2/amazon_own/emails/customer-note.php",
    "emails/customer-on-hold-order.php": "roadmap/phase2/amazon_own/emails/customer-on-hold-order.php",
    "emails/customer-processing-order.php": "roadmap/phase2/amazon_own/emails/customer-processing-order.php",
    "emails/customer-refunded-order.php": "roadmap/phase2/amazon_own/emails/customer-refunded-order.php",
    "emails/customer-reset-password.php": "roadmap/phase2/amazon_own/emails/customer-reset-password.php",
    "emails/email-tokens.php": "roadmap/phase2/amazon_own/emails/email-tokens.php",
    "emails/ff-amz-emails.php": "roadmap/phase2/amazon_own/emails/ff-amz-emails.php",
    "emails/plain/admin-cancelled-order.php": "roadmap/phase2/amazon_own/emails/plain/admin-cancelled-order.php",
    "emails/plain/admin-failed-order.php": "roadmap/phase2/amazon_own/emails/plain/admin-failed-order.php",
    "emails/plain/admin-new-order.php": "roadmap/phase2/amazon_own/emails/plain/admin-new-order.php",
    "emails/plain/customer-completed-order.php": "roadmap/phase2/amazon_own/emails/plain/customer-completed-order.php",
    "emails/plain/customer-invoice.php": "roadmap/phase2/amazon_own/emails/plain/customer-invoice.php",
    "emails/plain/customer-new-account.php": "roadmap/phase2/amazon_own/emails/plain/customer-new-account.php",
    "emails/plain/customer-note.php": "roadmap/phase2/amazon_own/emails/plain/customer-note.php",
    "emails/plain/customer-on-hold-order.php": "roadmap/phase2/amazon_own/emails/plain/customer-on-hold-order.php",
    "emails/plain/customer-processing-order.php": "roadmap/phase2/amazon_own/emails/plain/customer-processing-order.php",
    "emails/plain/customer-refunded-order.php": "roadmap/phase2/amazon_own/emails/plain/customer-refunded-order.php",
    "emails/plain/customer-reset-password.php": "roadmap/phase2/amazon_own/emails/plain/customer-reset-password.php",
    "ff-amz-search.php": "roadmap/phase2/amazon_own/ff-amz-search.php",
    # the seven includes functions.php wires (see deploy_amazon_own.py FILES)
    "ff-chrome-functions.php": "roadmap/phase2/chrome_build/ff-chrome-functions.php",
    "ff-ui-functions.php": "roadmap/phase2/ui_fix/ff-ui-functions.php",
    "ff-pdp-functions.php": "roadmap/phase2/pdp_build/ff-pdp-functions.php",
    "ff-amazon-pdp-functions.php": "roadmap/phase2/amazon_pdp/ff-amazon-pdp-functions.php",
    "ff-amz-pdp-exact.php": "roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php",
    "ff-amz-category.php": "roadmap/phase2/amazon_exact/ff-amz-category.php",
    # the four enqueued stylesheets (deployer was PHP-only before WP-N)
    "ff-chrome.css": "roadmap/phase2/chrome_build/ff-chrome.css",
    "ff-ui.css": "roadmap/phase2/ui_fix/ff-ui.css",
    "ff-category.css": "roadmap/phase2/pdp_build/ff-category.css",
    "ff-amazon-pdp.css": "roadmap/phase2/amazon_pdp/ff-amazon-pdp.css",
}

THEME_REL = "wp-content/themes/electro-child"

# `php -l` proves SYNTAX only. It cannot catch a `require` of a file that is not
# there yet -- that is a runtime fatal, and functions.php is nothing but requires.
# So every run ends with real HTTP probes and rolls the whole batch back if any
# route stops returning a healthy page.
PROBES = [
    ("/", "ff-amz-belt"),
    ("/shop/", "ff-amz-belt"),
    ("/product-category/computers-accessories/", "ffo-card"),
    ("/cart/", "ff-amz-belt"),
    ("/my-account/", "ff-amz-belt"),
]
# Any of these in a response body means PHP broke, even with HTTP 200.
FATAL_MARKERS = ("Fatal error", "Parse error", "Warning: require", "Uncaught Error")


def probe_all(env) -> list[dict]:
    """GET each probe route and assert 200 + expected marker + no PHP fatal."""
    import ffenv

    base = ffenv.dev_base(env)
    out = []
    for path, marker in PROBES:
        status, _hdrs, body, ms = ffenv.get(base + path, env, timeout=60, retries=1)
        text = body.decode("utf-8", "replace")
        fatal = next((f for f in FATAL_MARKERS if f in text), None)
        ok = status == 200 and marker in text and fatal is None
        out.append({
            "path": path, "status": status, "bytes": len(body), "ms": ms,
            "marker": marker, "marker_found": marker in text,
            "fatal": fatal, "ok": ok,
        })
    return out


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", nargs="+", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    unknown = [f for f in args.files if f not in SOURCES]
    if unknown:
        raise SystemExit(f"BLOCKED: unknown file(s): {unknown}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    receipts: list[dict] = []

    with DevSSH() as s:
        # Backups live OUTSIDE the document root (charter section 15).
        backup_dir = f"/home/{s.env['WP_SSH_USER']}/wpn-clone-backups/{stamp}"
        s.sh(f"mkdir -p {shlex.quote(backup_dir)}", write=True)

        for name in args.files:
            local = REPO / SOURCES[name]
            if not local.is_file():
                raise SystemExit(f"BLOCKED: missing local artifact {local}")
            local_bytes = local.read_bytes()
            local_hash = sha256_bytes(local_bytes)
            remote = s.rpath(THEME_REL, name)  # guarded

            rc, out, _ = s.sh(f"sha256sum {shlex.quote(remote)} 2>/dev/null || echo ABSENT")
            remote_hash = out.split()[0] if out.split() and out.split()[0] != "ABSENT" else None

            same = remote_hash == local_hash
            print(f"[{name}] local={local_hash[:12]} remote={(remote_hash or 'ABSENT')[:12]} "
                  f"{'IDENTICAL' if same else 'DIFFERS'}")
            if same:
                receipts.append({"file": name, "action": "skipped-identical", "sha256": local_hash})
                continue
            if args.dry_run:
                receipts.append({"file": name, "action": "dry-run", "local_sha256": local_hash,
                                 "remote_sha256": remote_hash})
                continue

            backup = posixpath.join(backup_dir, name)
            if remote_hash:
                s.sh(f"cp -p {shlex.quote(remote)} {shlex.quote(backup)}", write=True)
                rc, out, _ = s.sh(f"sha256sum {shlex.quote(backup)}")
                backup_hash = out.split()[0] if out.split() else ""
                if backup_hash != remote_hash:
                    raise SystemExit(
                        f"ABORT: backup hash {backup_hash[:12]} != pre-upload remote "
                        f"{remote_hash[:12]} for {name}"
                    )
                print(f"   backup OK -> {backup} ({backup_hash[:12]})")

            info = s.put(local, f"{THEME_REL}/{name}")  # hash-verified read-back inside
            print(f"   uploaded {info['bytes']}B sha={info['sha256'][:12]}")

            # CSS/JS carry no PHP to lint; skip rather than fail them.
            if not name.endswith(".php"):
                receipts.append({"file": name, "action": "deployed", "sha256": info["sha256"],
                                 "bytes": info["bytes"], "backup": backup,
                                 "previous_sha256": remote_hash, "lint": "n/a (not php)"})
                print("   php -l skipped (not php)")
                continue
            rc, out, err = s.sh(f"php -l {shlex.quote(remote)}", timeout=90)
            lint = (out + err).strip()
            if rc != 0 or "No syntax errors" not in lint:
                if remote_hash:
                    s.sh(f"cp -p {shlex.quote(backup)} {shlex.quote(remote)}", write=True)
                    print(f"   LINT FAILED -> restored from backup")
                raise SystemExit(f"ABORT: php -l failed for {name}: {lint[:300]}")
            print(f"   php -l OK")
            receipts.append({
                "file": name, "action": "deployed", "sha256": info["sha256"],
                "bytes": info["bytes"], "backup": backup,
                "previous_sha256": remote_hash, "lint": lint[:80],
            })

        if not args.dry_run:
            s.wp("litespeed-purge all", write=True, timeout=120)
            s.wp("cache flush", write=True, timeout=120)
            print("cache purge attempted (litespeed + object cache)")

            # --- runtime health gate, with whole-batch rollback -------------
            deployed = [r for r in receipts if r["action"] == "deployed"]
            if deployed:
                print("\nPROBES")
                results = probe_all(s.env)
                for p in results:
                    flag = "OK " if p["ok"] else "FAIL"
                    print(f"   {flag} {p['status']} {p['path']:45s} {p['bytes']:>7d}B "
                          f"marker={p['marker_found']} fatal={p['fatal']}")
                if not all(p["ok"] for p in results):
                    print("\nPROBE FAILURE -> rolling the whole batch back")
                    for r in deployed:
                        if r.get("previous_sha256"):
                            s.sh(f"cp -p {shlex.quote(r['backup'])} "
                                 f"{shlex.quote(s.rpath(THEME_REL, r['file']))}", write=True)
                            print(f"   restored {r['file']}")
                        else:
                            s.sh(f"rm -f {shlex.quote(s.rpath(THEME_REL, r['file']))}", write=True)
                            print(f"   removed new file {r['file']}")
                    s.wp("litespeed-purge all", write=True, timeout=120)
                    raise SystemExit("ABORT: post-deploy probes failed; batch rolled back")
                print("   all probes PASS")

    print("\nRECEIPTS")
    for r in receipts:
        print("  ", r)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
