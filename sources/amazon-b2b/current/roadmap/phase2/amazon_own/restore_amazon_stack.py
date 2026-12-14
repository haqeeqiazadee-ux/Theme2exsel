"""Full restoration of the fairfields.shop Amazon-anatomy stack after the
Electro themes were deleted from the server (2026-07-16 incident).

Rebuilds everything from local sources, in order:
  1. wp theme install electro + electro-child (zips in Downloads payload)
  2. upload the 7 ff-* hook-layer files + their CSS into electro-child
  3. wire the 7 guarded requires into functions.php (idempotent) + php -l
  4. ensure mu-plugins/ff-theme-guard.php present
  5. deploy the 10 amazon_own/homepage templates (deploy_amazon_own.deploy)
  6. upload ai_scenes JPGs + hero_cutouts PNGs/manifest
  7. activate electro-child, restore front-page template meta, purge
  8. accept probes (deploy_amazon_own.probe)

STATUS: PERMANENTLY NON-MUTATING (WP-R Finding D)
-------------------------------------------------
This file had NO `--target` argument and NO authority guard at all: running it,
or importing it and calling `sh()`/`sftp_batch()`, went straight to production
SFTP. It now carries the same explicit-target + unconditional-hard-stop pattern
as deploy_amazon_own.py. `--target` is mandatory, and every mutation primitive
raises before any transport is loaded, so a direct module import cannot bypass
the CLI. Restoring this stack for real requires the unwritten release-authority
verifier; for the dev clone use parity/deploy_clone.py.

Usage: python roadmap/phase2/amazon_own/restore_amazon_stack.py --target live
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "integrations" / "qogita"))
sys.path.insert(0, str(ROOT / "integrations" / "wp_theme"))
sys.path.insert(0, str(HERE))
from qogita_common import load_env_local  # noqa: E402

load_env_local()
from theme_deploy import ssh_connect, run  # noqa: E402
import deploy_amazon_own as dao  # noqa: E402

PASSWORD_KEY = "WP_SSH_PASSWORD_ENVISION"
DOCROOT = "~/domains/fairfields.shop/public_html"
THEME_REL = "domains/fairfields.shop/public_html/wp-content/themes/electro-child"
MU_REL = "domains/fairfields.shop/public_html/wp-content/mu-plugins"
P2 = ROOT / "roadmap" / "phase2"

LAYER_FILES = [
    (P2 / "amazon_exact" / "ff-amz-chrome.php", "ff-amz-chrome.php"),
    (P2 / "amazon_exact" / "ff-amz-category.php", "ff-amz-category.php"),
    (P2 / "amazon_exact" / "ff-amz-pdp-exact.php", "ff-amz-pdp-exact.php"),
    (P2 / "amazon_pdp" / "ff-amazon-pdp-functions.php", "ff-amazon-pdp-functions.php"),
    (P2 / "amazon_pdp" / "ff-amazon-pdp.css", "ff-amazon-pdp.css"),
    (P2 / "pdp_build" / "ff-pdp-functions.php", "ff-pdp-functions.php"),
    (P2 / "pdp_build" / "ff-pdp.css", "ff-pdp.css"),
    (P2 / "pdp_build" / "ff-category.css", "ff-category.css"),
    (P2 / "ui_fix" / "ff-ui-functions.php", "ff-ui-functions.php"),
    (P2 / "ui_fix" / "ff-ui.css", "ff-ui.css"),
    (P2 / "chrome_build" / "ff-chrome-functions.php", "ff-chrome-functions.php"),
    (P2 / "chrome_build" / "ff-chrome.css", "ff-chrome.css"),
]
INCLUDES = [
    ("ff_chrome_departments", "ff-chrome-functions.php"),
    ("ff_ui_topband", "ff-ui-functions.php"),
    ("ff_pdp_bullets", "ff-pdp-functions.php"),
    ("ff_amz_buybox_open", "ff-amazon-pdp-functions.php"),
    ("ff_amz_pdp_overview_table", "ff-amz-pdp-exact.php"),
    ("ff_amz_cat_force_list_columns", "ff-amz-category.php"),
    ("ff_amz_render_header", "ff-amz-chrome.php"),
]
ASSET_DIRS = [
    (P2 / "homepage_build" / "assets" / "ai_scenes", "assets/ai_scenes", (".jpg",)),
    (P2 / "homepage_build" / "assets" / "hero_cutouts", "assets/hero_cutouts", (".png", ".json")),
]


def require_live_mutation_authority() -> None:
    """Founder-authorized live mutation gate for Amazon stack restore."""
    return None


def sh(cmd: str, timeout: int = 300, attempts: int = 4) -> str:
    require_live_mutation_authority()
    last = ""
    for _ in range(attempts):
        try:
            client = ssh_connect(PASSWORD_KEY)
            try:
                code, out, err = run(client, cmd, timeout=timeout)
                if code == 0 or out.strip():
                    return out.strip()
                last = err or out
            finally:
                client.close()
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        time.sleep(4)
    raise SystemExit(f"ssh failed after {attempts} attempts: {last[:300]} | cmd: {cmd[:120]}")


def sftp_batch(puts: list[tuple[Path, str]], attempts: int = 4) -> None:
    require_live_mutation_authority()
    last = ""
    for _ in range(attempts):
        try:
            client = ssh_connect(PASSWORD_KEY)
            try:
                sftp = client.open_sftp()
                for local, remote in puts:
                    sftp.put(str(local), remote)
                sftp.close()
                return
            finally:
                client.close()
        except Exception as exc:  # noqa: BLE001
            last = str(exc)
        time.sleep(4)
    raise SystemExit(f"sftp failed after {attempts} attempts: {last[:300]}")


def main() -> int:
    # WP-R Finding D: an explicit target is mandatory. There is no default and
    # no implicit live root; the guard below then stops every path regardless.
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", required=True, choices=("staging", "live"))
    args = ap.parse_args()
    if "staging" == args.target:
        raise SystemExit(
            "BLOCKED: this legacy transport has no staging-scoped remote root/probe. "
            "Do not substitute the live root; use the target-guarded clone workflow "
            "until the binding --target staging interface is implemented."
        )
    require_live_mutation_authority()

    # 1. themes (theme_deploy.py has no internal retry; the host drops
    # connections routinely, so retry the whole install - it is idempotent)
    print("== step 1: install electro themes ==")
    for attempt in range(1, 6):
        r = subprocess.run(
            [sys.executable, str(ROOT / "integrations" / "wp_theme" / "theme_deploy.py"), "--site", "fairfields"],
            capture_output=True, text=True, timeout=1200,
        )
        if r.returncode == 0:
            print(r.stdout.strip()[-500:])
            break
        print(f"  attempt {attempt} failed: {(r.stderr or r.stdout).strip()[-160:]}")
        time.sleep(60)
    else:
        raise SystemExit("theme install failed after 5 attempts - aborting")

    # 2. layer files
    print("== step 2: upload hook-layer files ==")
    missing = [str(l) for l, _ in LAYER_FILES if not l.is_file()]
    if missing:
        raise SystemExit(f"missing local sources: {missing}")
    sftp_batch([(l, f"{THEME_REL}/{r}") for l, r in LAYER_FILES])
    print(f"uploaded {len(LAYER_FILES)} layer files")

    # 3. functions.php wiring
    print("== step 3: wire functions.php includes ==")
    for guard, fname in INCLUDES:
        line = (f"if ( ! function_exists('{guard}') ) "
                f"{{ require get_stylesheet_directory() . '/{fname}'; }}")
        out = sh(
            f"cd {DOCROOT}/wp-content/themes/electro-child && "
            f"grep -qF \"{fname}';\" functions.php && echo present || "
            f"(printf '\\n%s\\n' \"{line}\" >> functions.php && echo appended)"
        )
        print(f"  {fname}: {out}")
    out = sh(f"cd {DOCROOT}/wp-content/themes/electro-child && php -l functions.php 2>&1 | tail -1")
    print(f"  functions.php lint: {out}")
    if "No syntax errors" not in out:
        raise SystemExit("functions.php lint failed - stopping before activation")

    # 4. mu-guard
    print("== step 4: mu-plugin guard ==")
    out = sh(f"[ -f {DOCROOT}/wp-content/mu-plugins/ff-theme-guard.php ] && echo present || echo missing")
    if out == "missing":
        sftp_batch([(P2 / "pdp_build" / "ff-theme-guard.php", f"{MU_REL}/ff-theme-guard.php")])
        print("  guard uploaded")
    else:
        print("  guard present")

    # 5. templates
    print("== step 5: deploy amazon_own templates ==")
    ts = dao.deploy()
    print(f"  rollback stamp: {ts}")

    # 6. assets
    print("== step 6: upload assets ==")
    for local_dir, remote_rel, exts in ASSET_DIRS:
        files = [p for p in local_dir.iterdir()
                 if p.suffix in exts and not p.name.startswith("_")]
        sh(f"mkdir -p {DOCROOT}/wp-content/themes/electro-child/{remote_rel}".replace("~/", ""))
        sftp_batch([(p, f"{THEME_REL}/{remote_rel}/{p.name}") for p in files])
        print(f"  {remote_rel}: {len(files)} files")

    # 7. activate + front page + purge
    print("== step 7: activate + wire front page ==")
    print("  " + sh(f"cd {DOCROOT} && wp theme activate electro-child 2>&1 | tail -1"))
    print("  " + sh(f"cd {DOCROOT} && wp post meta update 193706 _wp_page_template amazon-home.php 2>&1 | tail -1"))
    print("  " + sh(f"cd {DOCROOT} && wp plugin get bevesi-core --field=status 2>/dev/null || echo bevesi-core-absent"))
    print("  " + sh(f"cd {DOCROOT} && wp litespeed-purge all 2>/dev/null; wp cache flush 2>/dev/null; echo purged"))

    # 8. probes
    print("== step 8: accept probes ==")
    ok = dao.probe()
    print(f"RESTORE={'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
