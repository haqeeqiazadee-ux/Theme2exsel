"""Read-only: what the deploy's second-hostname probe will see (the site's own address under 'host.' as Host)."""
import json

import requests

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
host = "envision-connect.com"
out = []
for label, path, h in (
    ("static, other host", "/wp-includes/css/dist/block-library/style.min.css", host + "."),
    ("page, other host", "/?xs-other-host=1", host + "."),
    ("static, own host", "/wp-includes/css/dist/block-library/style.min.css", host),
    ("page, own host", "/?xs-own-host=1", host),
):
    r = requests.get(f"https://{host}{path}", headers={"User-Agent": UA, "Host": h}, timeout=60, allow_redirects=False)
    out.append({"case": label, "status": r.status_code, "policy": r.headers.get("permissions-policy", ""), "cache": r.headers.get("x-litespeed-cache")})
print(json.dumps(out, indent=1))
