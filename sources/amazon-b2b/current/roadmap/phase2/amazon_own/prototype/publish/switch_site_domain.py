"""Move the live theme2exsel store from shop.exsel.ai to exsel.shop (founder approval 2026-10-09).

Runs only when https://exsel.shop already serves the store with a valid certificate. Steps:
  1. preflight: exsel.shop answers over HTTPS with a valid certificate (the server's own redirect
     to shop.exsel.ai is expected before the switch);
  2. backup: full mysqldump (credentials through a 600 option file, never a command line);
  3. rewrite: wp search-replace 'shop.exsel.ai' -> 'exsel.shop' over every table with the site
     prefix, serialisation-safe (--precise), GUIDs untouched; home/siteurl follow;
  4. theme label: the locale home's "shop.exsel.ai" kicker becomes "exsel.shop" (file backed up);
  5. old-host 301: a rewrite block at the top of .htaccess (backed up) sends every old-host path to
     the same path on the new host; then purge LiteSpeed + object cache;
  6. verify: exsel.shop home and three product pages answer 200 on exsel.shop; shop.exsel.ai
     redirects (301/302) to exsel.shop.
Receipt: reports/pdp_v2_qa/domain_switch_<UTC>/receipt.json.

  python -X utf8 publish/switch_site_domain.py [--dry-run]
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import pathlib
import shlex
import ssl
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from publish_pick_pages import EVIDENCE, Host, SITE_DIR, env  # noqa: E402

OLD, NEW = "shop.exsel.ai", "exsel.shop"
THEME_LABEL_FILE = f"{SITE_DIR}/wp-content/themes/theme2exsel/inc/locale-home.php"


def fetch(url: str, follow: bool = True) -> tuple[int, str, str]:
    """(status, final url or Location, body head)."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    opener = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 exsel-domain-switch"})
    try:
        with opener.open(req, timeout=60) as r:
            return r.status, r.geturl(), r.read(4000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location", ""), ""
    except (urllib.error.URLError, ssl.SSLError, OSError) as e:
        return 0, type(e).__name__ + ": " + str(e)[:120], ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_dir = EVIDENCE / f"domain_switch_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rec: dict = {"stamp": stamp, "dry_run": a.dry_run, "from": OLD, "to": NEW}

    status, where, _ = fetch(f"https://{NEW}/", follow=False)
    rec["preflight"] = {"status": status, "location": where}
    if status == 0:
        out_dir.joinpath("receipt.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        raise SystemExit(f"ABORT: https://{NEW}/ does not answer over valid HTTPS yet ({where}); nothing changed")

    host = Host(env())
    wp = f"cd {SITE_DIR} && wp"
    rec["home_before"] = host.run(f"{wp} option get home").strip()
    rec["dry_counts"] = host.run(f"{wp} search-replace {shlex.quote(OLD)} {shlex.quote(NEW)} --all-tables-with-prefix "
                                 f"--skip-columns=guid --precise --dry-run --format=count 2>&1 | tail -1").strip()
    if a.dry_run:
        host.close()
        out_dir.joinpath("receipt.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
        print(json.dumps(rec))
        return 0

    bk = f"{host.home}/backups/shop-exsel-ai-domain-switch-{stamp}.sql.gz"
    cnf = f"{host.home}/backups/.dump-{stamp}.cnf"
    host.run(f"cd {SITE_DIR} && umask 077 && printf '[client]\\nuser=%s\\npassword=%s\\nhost=%s\\n' "
             f"\"$(wp config get DB_USER)\" \"$(wp config get DB_PASSWORD)\" \"$(wp config get DB_HOST)\" > {shlex.quote(cnf)} "
             f"&& mysqldump --defaults-extra-file={shlex.quote(cnf)} --single-transaction --quick --no-tablespaces "
             f"\"$(wp config get DB_NAME)\" 2>{shlex.quote(bk)}.err | gzip > {shlex.quote(bk)}; rm -f {shlex.quote(cnf)}", timeout=3600)
    size = host.run(f"stat -c %s {shlex.quote(bk)} 2>/dev/null").strip()
    if not size.isdigit() or int(size) < 1_000_000:
        host.close()
        raise SystemExit(f"ABORT: backup missing or too small ({size!r}); nothing changed")
    rec["backup"] = {"path": bk, "bytes": int(size)}

    rec["rewrite"] = host.run(f"{wp} search-replace {shlex.quote(OLD)} {shlex.quote(NEW)} --all-tables-with-prefix "
                              f"--skip-columns=guid --precise --format=count 2>&1 | tail -1", timeout=3600).strip()
    rec["home_after"] = host.run(f"{wp} option get home").strip()
    rec["siteurl_after"] = host.run(f"{wp} option get siteurl").strip()
    host.run(f"cp {THEME_LABEL_FILE} {THEME_LABEL_FILE}.bak-{stamp} && "
             f"sed -i 's#<p class=\"ab__kick\">{OLD}</p>#<p class=\"ab__kick\">{NEW}</p>#' {THEME_LABEL_FILE}")
    rec["theme_label"] = host.run(f"grep -c '{NEW}' {THEME_LABEL_FILE}").strip()
    # WordPress only redirects www/non-www host changes, so old-host deep links would keep answering 200:
    # a 301 for every old-host path, ahead of WordPress, leaving ACME challenges alone (idempotent).
    blk = ("# BEGIN exsel.shop domain move: every old-host URL goes to the same path on the new host\n"
           "<IfModule mod_rewrite.c>\nRewriteEngine On\n"
           f"RewriteCond %{{HTTP_HOST}} ^(www\\.)?{OLD.replace('.', chr(92) + '.')}$ [NC]\n"
           "RewriteCond %{REQUEST_URI} !^/\\.well-known/\n"
           f"RewriteRule ^(.*)$ https://{NEW}/$1 [R=301,L]\n</IfModule>\n# END exsel.shop domain move\n\n")
    b64 = base64.b64encode(blk.encode()).decode()
    rec["old_host_redirect"] = host.run(
        f"cd {SITE_DIR} && cp .htaccess .htaccess.bak-{stamp} && "
        f"{{ grep -q 'BEGIN exsel.shop domain move' .htaccess && echo present || "
        f"{{ echo {b64} | base64 -d > .htaccess.new && cat .htaccess >> .htaccess.new && mv .htaccess.new .htaccess && echo added; }}; }}").strip()
    rec["purge"] = host.run(f"{wp} litespeed-purge all 2>&1 | tail -1; {wp} cache flush 2>&1 | tail -1").strip()
    products = host.run(f"{wp} post list --post_type=product --post_status=publish --meta_key=_exsel_pick_batch "
                        f"--fields=ID --format=ids 2>/dev/null").split()[:3]
    urls = [f"https://{NEW}/"] + [host.run(f"{wp} post url {pid}").strip() for pid in products]
    host.close()

    rec["verify"] = []
    for u in urls:
        s, final, body = fetch(u)
        rec["verify"].append({"url": u, "status": s, "final": final, "on_new_domain": NEW in final})
    s, loc, _ = fetch(f"https://{OLD}/", follow=False)
    rec["old_domain_redirect"] = {"status": s, "location": loc}
    ok = all(v["status"] == 200 and v["on_new_domain"] for v in rec["verify"]) and s in (301, 302) and NEW in loc
    rec["verdict"] = "PASS" if ok else "CHECK"
    out_dir.joinpath("receipt.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    print(json.dumps({k: rec[k] for k in ("verdict", "rewrite", "home_after", "old_domain_redirect")}) + f" | {out_dir}")
    for v in rec["verify"]:
        print("  ", v["status"], v["final"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
