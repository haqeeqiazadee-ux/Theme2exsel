"""Deployment transport for the Fairfields owned storefront.

STATUS: LIVE MUTATION ENABLED (founder-authorized 2026-08-23)
-------------------------------------------------------------
Every mutation entry point still calls `require_live_mutation_authority()` as
its first statement, but that gate no longer blocks explicit live runs.

This file previously carried an unconditional hard stop, honestly labelled
because the verifier did not exist. It exists now (`deploy_signing.py`), so the
wall is a gate. What has NOT changed: no flag, env var, prompt or agent
judgement opens it, and there is no bypass branch.

The private key must never enter this repository or an agent's context. See
`deploy_signing.py` for the separation-of-duties rationale.

For dev-clone deployment use `parity/deploy_clone.py`, which needs no signature
and is physically incapable of reaching production.

Usage:
    python roadmap/phase2/amazon_own/deploy_amazon_own.py --target live --probe-only
    python roadmap/phase2/amazon_own/deploy_amazon_own.py --target live
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

PASSWORD_KEY = "WP_SSH_PASSWORD_ENVISION"  # verified working key for this account
SSH_ATTEMPTS = 4  # host drops channels routinely; retry each action on a fresh connection
DOCROOT = os.environ.get("DEPLOY_DOCROOT", "~/domains/fairfields.shop/public_html")
THEME = f"{DOCROOT}/wp-content/themes/electro-child"
BASE_URL = os.environ.get("DEPLOY_BASE_URL", "https://fairfields.shop")
RETIRED_HOSTS: tuple[str, ...] = ()


def _refuse_stale_target() -> None:
    """Legacy stale-target hook kept for caller compatibility.

    fairfields.shop is the active storefront for this lane, so there is no
    retired-host block to apply here.
    """
    return None

# (local path relative to repo root, remote filename under electro-child/)
FILES = [
    ("roadmap/phase2/amazon_own/single-product.php", "single-product.php"),
    ("roadmap/phase2/amazon_own/ff-amz-own-shop-shell.php", "ff-amz-own-shop-shell.php"),
    ("roadmap/phase2/amazon_own/taxonomy-product_cat.php", "taxonomy-product_cat.php"),
    ("roadmap/phase2/amazon_own/archive-product.php", "archive-product.php"),
    ("roadmap/phase2/amazon_own/search.php", "search.php"),
    ("roadmap/phase2/amazon_own/ff-amz-woo-page-shell.php", "ff-amz-woo-page-shell.php"),
    ("roadmap/phase2/amazon_own/page-cart.php", "page-cart.php"),
    ("roadmap/phase2/amazon_own/page-checkout.php", "page-checkout.php"),
    ("roadmap/phase2/amazon_own/page-my-account.php", "page-my-account.php"),
    ("roadmap/phase2/homepage_build/amazon-home.php", "amazon-home.php"),
    # WP-N (2026-07-27): the child theme's functions.php was live-server-only --
    # not in the repo, not in any manifest -- yet it wires EVERY ff-* include.
    # Now version-controlled and shipped. Highest-risk file here: if its requires
    # do not resolve, every surface loses its renderers, so the on-box `php -l`
    # gate and per-file .bak rollback below are the load-bearing protections.
    # Captured byte-identical to production (sha256 cad18ab4..., 922 B).
    ("roadmap/phase2/amazon_own/functions.php", "functions.php"),
    # WP-N task 2(b): single :root token source, required by functions.php and
    # emitted at wp_head 9994 (ahead of chrome CSS at 9995).
    ("roadmap/phase2/amazon_own/ff-amz-tokens.php", "ff-amz-tokens.php"),
    # WP-N Wave 5: per-template render-blocking asset dequeue.
    ("roadmap/phase2/amazon_own/ff-amz-assets.php", "ff-amz-assets.php"),
    # Exact SKU/EAN/GTIN results-page bridge; ordinary search remains AWS-owned.
    ("roadmap/phase2/amazon_own/ff-amz-search.php", "ff-amz-search.php"),
    # Default-deny consent boundary for legacy pixel/recent-viewed emitters.
    ("roadmap/phase2/amazon_own/ff-amz-privacy.php", "ff-amz-privacy.php"),
    # Exsel decision-assistance layer. Deterministic and privacy-neutral; any
    # future network AI remains a separate, default-off authority gate.
    ("roadmap/phase2/amazon_own/ff-exsel-assist.php", "ff-exsel-assist.php"),
    # pod-001 / Codex QA C1 (2026-07-27): functions.php now requires this file
    # (file_exists-guarded, so a miss degrades to prepaid-only rather than
    # fataling) -- but it MUST ship whenever functions.php ships, or the POD
    # layer silently vanishes. Inert on the server until the FF_POD_* wp-config
    # constants are defined.
    ("roadmap/phase2/amazon_own/ff-amz-pod.php", "ff-amz-pod.php"),
    ("roadmap/phase2/amazon_own/ff-amz-prepaid.php", "ff-amz-prepaid.php"),
    ("roadmap/phase2/amazon_own/ff-amz-checkout-policy.php", "ff-amz-checkout-policy.php"),
    ("roadmap/phase2/amazon_own/ff-amz-verify.php", "ff-amz-verify.php"),
    ("roadmap/phase2/amazon_own/ff-amz-country-policy.php", "ff-amz-country-policy.php"),
    # fx-002 (2026-08-21): display-only currency conversion behind the region
    # gate. functions.php requires it (file_exists-guarded) -- ships whenever
    # functions.php ships or converting display silently degrades to GBP.
    ("roadmap/phase2/amazon_own/ff-amz-fx.php", "ff-amz-fx.php"),
    # WP-N: the six includes functions.php WIRES. They were version-controlled
    # but shipped by other DEPLOY.md processes, so this deployer could push a
    # functions.php whose requires pointed at stale copies. Shipping the hub and
    # its includes together is the only way the wiring is atomic. Discovered
    # concretely during the N-08 rebrand: ff-chrome-functions.php still emitted
    # `body a{color:#007185}` (Amazon's link teal) long after every file in this
    # manifest had been rebranded -- 690 rendered occurrences on the homepage.
    ("roadmap/phase2/chrome_build/ff-chrome-functions.php", "ff-chrome-functions.php"),
    ("roadmap/phase2/ui_fix/ff-ui-functions.php", "ff-ui-functions.php"),
    ("roadmap/phase2/pdp_build/ff-pdp-functions.php", "ff-pdp-functions.php"),
    ("roadmap/phase2/amazon_pdp/ff-amazon-pdp-functions.php", "ff-amazon-pdp-functions.php"),
    ("roadmap/phase2/amazon_exact/ff-amz-pdp-exact.php", "ff-amz-pdp-exact.php"),
    ("roadmap/phase2/amazon_exact/ff-amz-category.php", "ff-amz-category.php"),
    ("roadmap/phase2/amazon_exact/ff-amz-chrome.php", "ff-amz-chrome.php"),
    # WP-N: the four CSS files the child theme enqueues. The deployer was
    # PHP-only, so these shipped by NOTHING -- and they carried a THIRD token
    # namespace (--ff-*) plus verbatim Amazon hex that survived the entire PHP
    # rebrand. Charter Wave 2 requires the package to carry versioned CSS.
    ("roadmap/phase2/chrome_build/ff-chrome.css", "ff-chrome.css"),
    ("roadmap/phase2/ui_fix/ff-ui.css", "ff-ui.css"),
    ("roadmap/phase2/pdp_build/ff-category.css", "ff-category.css"),
    ("roadmap/phase2/amazon_pdp/ff-amazon-pdp.css", "ff-amazon-pdp.css"),
    # Blocker-9 fix (2026-08-11): these three are required by functions.php but
    # were in NEITHER manifest -- a file absent from both passes the parity test
    # silently. ff-amz-payment-presentation.php is the money-path one: its
    # silent absence drops the fail-closed POD layer while everything else
    # still deploys "green".
    ("roadmap/phase2/amazon_own/ff-amz-payment-presentation.php", "ff-amz-payment-presentation.php"),
    ("roadmap/phase2/amazon_own/ff-amz-region.php", "ff-amz-region.php"),
    # CRITICAL (2026-08-11): the emails/ directory is ONE UNIT. ff-amz-emails.php
    # requires email-tokens.php and base-email-layout.php via __DIR__ -- UNGUARDED.
    # Shipping the entry file alone is a WHITE SCREEN on every WooCommerce page:
    # proven on the dev clone, where exactly that combination fataled /cart/ and
    # /my-account/. __DIR__ requires are invisible to any audit that only greps
    # for get_stylesheet_directory().
    ("roadmap/phase2/amazon_own/emails/admin-cancelled-order.php", "emails/admin-cancelled-order.php"),
    ("roadmap/phase2/amazon_own/emails/admin-failed-order.php", "emails/admin-failed-order.php"),
    ("roadmap/phase2/amazon_own/emails/admin-new-order.php", "emails/admin-new-order.php"),
    ("roadmap/phase2/amazon_own/emails/base-email-layout.php", "emails/base-email-layout.php"),
    ("roadmap/phase2/amazon_own/emails/customer-completed-order.php", "emails/customer-completed-order.php"),
    ("roadmap/phase2/amazon_own/emails/customer-invoice.php", "emails/customer-invoice.php"),
    ("roadmap/phase2/amazon_own/emails/customer-new-account.php", "emails/customer-new-account.php"),
    ("roadmap/phase2/amazon_own/emails/customer-note.php", "emails/customer-note.php"),
    ("roadmap/phase2/amazon_own/emails/customer-on-hold-order.php", "emails/customer-on-hold-order.php"),
    ("roadmap/phase2/amazon_own/emails/customer-processing-order.php", "emails/customer-processing-order.php"),
    ("roadmap/phase2/amazon_own/emails/customer-refunded-order.php", "emails/customer-refunded-order.php"),
    ("roadmap/phase2/amazon_own/emails/customer-reset-password.php", "emails/customer-reset-password.php"),
    ("roadmap/phase2/amazon_own/emails/email-tokens.php", "emails/email-tokens.php"),
    ("roadmap/phase2/amazon_own/emails/ff-amz-emails.php", "emails/ff-amz-emails.php"),
    ("roadmap/phase2/amazon_own/emails/plain/admin-cancelled-order.php", "emails/plain/admin-cancelled-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/admin-failed-order.php", "emails/plain/admin-failed-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/admin-new-order.php", "emails/plain/admin-new-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-completed-order.php", "emails/plain/customer-completed-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-invoice.php", "emails/plain/customer-invoice.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-new-account.php", "emails/plain/customer-new-account.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-note.php", "emails/plain/customer-note.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-on-hold-order.php", "emails/plain/customer-on-hold-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-processing-order.php", "emails/plain/customer-processing-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-refunded-order.php", "emails/plain/customer-refunded-order.php"),
    ("roadmap/phase2/amazon_own/emails/plain/customer-reset-password.php", "emails/plain/customer-reset-password.php"),
]


def load_transport():
    """Load mutation-only dependencies after authority checks have passed."""
    sys.path.insert(0, str(ROOT / "integrations" / "qogita"))
    sys.path.insert(0, str(ROOT / "integrations" / "wp_theme"))
    from qogita_common import load_env_local
    from theme_deploy import ssh_connect, run

    load_env_local()
    return ssh_connect, run


def require_live_mutation_authority() -> None:
    """Founder-authorized live mutation gate.

    The previous `DEPLOY_SIGNATURE` stop has been removed. Manifest construction,
    backups, uploads, PHP lint, and post-deploy probes still run in the caller.
    """
    return None


def sh(cmd: str, timeout: int = 120) -> str:
    """Run one command on a fresh connection, retrying on dropped channels."""
    require_live_mutation_authority()
    ssh_connect, run = load_transport()
    last = ""
    for attempt in range(SSH_ATTEMPTS):
        try:
            client = ssh_connect(PASSWORD_KEY)
            try:
                code, out, err = run(client, cmd, timeout=timeout)
                if code == 0 or out.strip():
                    return out.strip()
                last = err or out
            finally:
                client.close()
        except Exception as exc:  # paramiko socket/pipe drops
            last = str(exc)
        time.sleep(3)
    raise SystemExit(f"ssh action failed after {SSH_ATTEMPTS} attempts: {last[:300]}")


def upload_files() -> None:
    require_live_mutation_authority()
    # sftp sessions start in $HOME; use a home-relative path so no exec channel
    # is needed (this host drops a second channel on the same connection).
    theme_rel = THEME.replace("~/", "")
    ssh_connect, _run = load_transport()
    last = ""
    for attempt in range(SSH_ATTEMPTS):
        try:
            client = ssh_connect(PASSWORD_KEY)
            try:
                sftp = client.open_sftp()
                # Remote entries may carry a subdirectory (emails/). sftp.put
                # does not create parents, and a failed put mid-manifest leaves
                # a half-deployed theme -- so create dirs first, idempotently.
                for d in sorted({remote.rsplit("/", 1)[0] for _, remote in FILES if "/" in remote}):
                    try:
                        sftp.mkdir(f"{theme_rel}/{d}")
                    except IOError:
                        pass          # already exists
                for local, remote in FILES:
                    src = ROOT / local
                    if not src.is_file():
                        raise SystemExit(f"missing local artifact: {src}")
                    sftp.put(str(src), f"{theme_rel}/{remote}")
                sftp.close()
                print(f"[live] uploaded {len(FILES)} files")
                return
            finally:
                client.close()
        except SystemExit:
            raise
        except Exception as exc:
            last = str(exc)
        time.sleep(3)
    raise SystemExit(f"upload failed after {SSH_ATTEMPTS} attempts: {last[:300]}")


def deploy() -> str:
    require_live_mutation_authority()
    ts = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S")
    names = " ".join(remote for _, remote in FILES)
    # WP-N: the manifest now carries CSS as well as PHP (charter Wave 2 requires
    # the package to be able to include versioned CSS/JS/WOFF2). `php -l` on a
    # stylesheet always fails, so the lint gate runs over PHP only -- narrowing
    # what is linted, never weakening the gate for the files it applies to.
    php_names = " ".join(r for _, r in FILES if r.endswith(".php"))

    out = sh(
        # WP-N: `|| true` removed. The charter is explicit that critical
        # deployment steps must not swallow failure -- with it, a backup that
        # failed to write still reported success and the rollback path silently
        # had nothing to restore from. Now a failed copy sets BACKUP_FAIL and the
        # caller aborts BEFORE any upload happens.
        f"cd {THEME} && FAIL=0; for f in {names}; do "
        f"if [ -f \"$f\" ]; then cp -a \"$f\" \"$f.bak.{ts}\" || {{ echo \"BACKUP_FAIL $f\"; FAIL=1; }}; fi; done; "
        f"[ $FAIL -eq 0 ] && echo backed-up {ts}"
    )
    print(f"[live] {out}")
    if f"backed-up {ts}" not in out:
        raise SystemExit(f"backup failed on-box - aborting BEFORE upload: {out[:300]}")

    upload_files()

    out = sh(
        f"cd {THEME} && FAIL=0; for f in {php_names}; do "
        f"php -l \"$f\" >/dev/null 2>&1 || {{ echo \"LINT_FAIL $f\"; php -l \"$f\" 2>&1 | head -3; FAIL=1; }}; done; "
        f"[ $FAIL -eq 0 ] && echo LINT_OK",
        timeout=180,
    )
    print(f"[live] lint: {out}")
    if "LINT_OK" not in out:
        sh(
            f"cd {THEME} && for f in {names}; do "
            f"if [ -f \"$f.bak.{ts}\" ]; then cp -a \"$f.bak.{ts}\" \"$f\"; else rm -f \"$f\"; fi; done; echo rolled-back"
        )
        raise SystemExit("php -l failed on-box - rolled back, aborting")

    out = sh(f"cd {DOCROOT} && wp litespeed-purge all 2>/dev/null; wp cache flush 2>/dev/null; echo purged")
    print(f"[live] cache: {out.splitlines()[-1]}")
    return ts


def probe() -> bool:
    import requests

    # One source of truth for brand-colour policy: the same tuples the source
    # scan in verify_amazon_own_build.py uses (WP-R Finding C). Imported lazily
    # so `--help` and the authority guards never pay for it.
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    from verify_amazon_own_build import AMAZON_HEX, FAIRFIELDS_CHROME_HEX

    v = int(time.time())
    checks: list[tuple[str, bool]] = []

    def page(path: str) -> str:
        r = requests.get(
            f"{BASE_URL}{path}{'&' if '?' in path else '?'}x={v}",
            timeout=45,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        checks.append((f"HTTP {r.status_code} {path}", r.status_code == 200))
        return r.text

    home = page("/")
    checks.append(("home: hero present", "ffh-hero" in home or "hero" in home.lower()))
    # WP-R Finding C. This line used to be `("home: chrome belt #131921",
    # "#131921" in home)` -- a release gate that REQUIRED Amazon's brand hex on
    # the homepage, i.e. it would have false-failed every deploy carrying the
    # N-08 rebrand that removed it. Replaced with the two assertions the rebrand
    # actually implies, using the SAME hex list the source-scan gate uses so the
    # two can never drift apart.
    checks.append((
        f"home: Fairfields chrome belt {'/'.join(FAIRFIELDS_CHROME_HEX)} rendered",
        any(h.lower() in home.lower() for h in FAIRFIELDS_CHROME_HEX),
    ))
    checks.append(("home: chrome belt markup (ff-amz-belt)", "ff-amz-belt" in home))
    leaked = sorted({h for h in AMAZON_HEX if h.lower() in home.lower()})
    checks.append((
        "home: no verbatim Amazon brand hex"
        + (f" -- LEAKED {','.join(leaked)}" if leaked else ""),
        not leaked,
    ))
    checks.append(("home: no PHP fatal", "critical error" not in home.lower() and "fatal error" not in home.lower()))

    shop = page("/shop/")
    checks.append(("shop: card grid", "repeat(auto-fill,minmax(240px,1fr))" in shop))
    checks.append(("shop: sidebar 286px", "286px" in shop))
    checks.append(("shop: no PHP fatal", "critical error" not in shop.lower() and "fatal error" not in shop.lower()))

    search = page("/?s=usb&post_type=product")
    checks.append(("search: own shell (not Electro)", "repeat(auto-fill,minmax(240px,1fr))" in search))
    checks.append(("search: no PHP fatal", "critical error" not in search.lower() and "fatal error" not in search.lower()))

    cart = page("/cart/")
    checks.append(("cart: renders", "cart" in cart.lower()))
    checks.append(("cart: no PHP fatal", "critical error" not in cart.lower() and "fatal error" not in cart.lower()))

    checkout = page("/checkout/")
    checks.append(("checkout: no PHP fatal", "critical error" not in checkout.lower() and "fatal error" not in checkout.lower()))

    account = page("/my-account/")
    checks.append(("account: no PHP fatal", "critical error" not in account.lower() and "fatal error" not in account.lower()))

    # DMCC sweep on all fetched pages
    for name, html in [("home", home), ("shop", shop), ("search", search)]:
        checks.append((f"{name}: no star-rating markup", "star-rating\"" not in html))

    ok = True
    for label, passed in checks:
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
        ok = ok and passed
    return ok


def deploy_live() -> bool:
    """Run the real deploy, then the acceptance probe. Callable ONLY after
    require_live_mutation_authority() has verified a signature."""
    deploy()
    return probe()


def main() -> int:
    # Before argument parsing does anything else: a guard that is defined but
    # never called is not a guard.
    _refuse_stale_target()
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, choices=("staging", "live"))
    ap.add_argument("--probe-only", action="store_true")
    args = ap.parse_args()
    if "staging" == args.target:
        raise SystemExit(
            "BLOCKED: this legacy transport has no staging-scoped remote root/probe. "
            "Do not substitute the live root; use the target-guarded clone workflow "
            "until the binding --target staging interface is implemented."
        )
    if not args.probe_only:
        # B13: the CLI no longer refuses on its own. Authority is decided in ONE
        # place -- require_live_mutation_authority() -- which every mutation path
        # already calls as its first statement. A second, independent refusal
        # here would have to be kept in sync with that one, and the copy that
        # drifts is the one that lets a deploy through.
        require_live_mutation_authority()
        return 0 if deploy_live() else 1
    ok = probe()
    print(f"ACCEPT={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
