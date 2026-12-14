"""Read-only: the live search results page's structure where the answer card should go."""
import re

import requests

r = requests.get("https://envision-connect.com/?s=hp+207x+toner&post_type=product", headers={"User-Agent": "Mozilla/5.0 (envision-widget-probe)"}, timeout=60)
t = r.text
print("status", r.status_code, "bytes", len(t), "final", r.url[:120])
print("slot", re.findall(r'<div id="assistant-slot"[^>]*>', t)[:1])
for i in ("results", "rows", "main", "ref"):
    print(i, re.findall(r'<[a-z0-9]+[^>]*\bid="%s"[^>]*>' % i, t)[:1])
m = re.search(r'<main[^>]*>', t)
print("main tag", m.group(0) if m else None)
body = t[t.find("<main"):] if "<main" in t else t
print("ids in main:", sorted(set(re.findall(r'\bid="([a-zA-Z0-9_-]+)"', body)))[:60])
print("section classes:", re.findall(r'<section[^>]*class="([^"]*)"', body)[:12])
print("widget script:", "envision-assistant-widget.js" in t)
