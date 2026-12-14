"""Read-only: which live page kinds carry the theme helper panel, and what theme.js version is live."""
import json
import re
import sys

import requests

H = {"User-Agent": "Mozilla/5.0 (envision-widget-probe)"}
URLS = sys.argv[1:] or [
    "https://envision-connect.com/",
    "https://envision-connect.com/?s=hp+toner&post_type=product",
    "https://envision-connect.com/shop/",
    "https://envision-connect.com/delivery/",
]
out = []
for u in URLS:
    r = requests.get(u, headers=H, timeout=60)
    t = r.text
    m = re.search(r'data-assistant-endpoint="([^"]*)"', t)
    out.append({
        "url": u, "status": r.status_code, "bytes": len(t),
        "slot": "assistant-slot" in t, "panel": 'id="as-panel"' in t, "endpoint": m.group(1) if m else None,
        "slot_page": (re.search(r'id="assistant-slot" data-page="([^"]*)"', t) or [None, None])[1],
        "theme_js": re.findall(r'(theme(?:\.min)?\.js\?ver=[^"\']+)', t)[:1],
        "body_class": (re.search(r'<body[^>]*class="([^"]*)"', t) or [None, ""])[1][:120],
        "cache": r.headers.get("x-litespeed-cache"),
        "product_link": (re.search(r'href="(https://envision-connect\.com/product/[^"]+)"', t) or [None, None])[1],
        "search_forms": len(re.findall(r'class="hd__search"', t)),
    })
print(json.dumps(out, indent=1))
