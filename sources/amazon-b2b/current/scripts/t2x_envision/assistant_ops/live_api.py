"""Live API check of the widget's /cards route through the store's own session flow (run via via_uk.py). No secrets printed."""
import json
import sys

import requests

BASE = "https://envision-connect.com/wp-json/t2x-assistant/v1"
H = {"Origin": "https://envision-connect.com", "User-Agent": "Mozilla/5.0 (envision-widget-check)", "Content-Type": "application/json"}
out = {}
s = requests.Session()
r = s.post(BASE + "/cards", headers=H, data=json.dumps({"ids": [71886]}), timeout=40)
out["no_session"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/session", headers=H, data="{}", timeout=40)
csrf = (r.json() or {}).get("csrf", "")
out["session"] = r.status_code
HC = {**H, "X-T2X-CSRF": csrf}
r = s.post(BASE + "/cards", headers={**H, "X-T2X-CSRF": "0" * 64}, data=json.dumps({"ids": [71886]}), timeout=40)
out["bad_csrf"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/cards", headers=HC, data=json.dumps({"ids": ["71886"]}), timeout=40)
out["bad_ids"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/cards", headers={**HC, "Origin": "https://evil.example"}, data=json.dumps({"ids": [71886]}), timeout=40)
out["cross_site"] = [r.status_code, (r.json() or {}).get("code")]
ids = [int(x) for x in sys.argv[1:]] or [71886, 71832, 999999999]
r = s.post(BASE + "/cards", headers=HC, data=json.dumps({"ids": ids}), timeout=40)
j = r.json()
out["cards"] = {"status": r.status_code, "cache": r.headers.get("Cache-Control"), "ls": r.headers.get("x-litespeed-cache"), "missing": j.get("missing"), "cards": j.get("cards")}
print(json.dumps(out, indent=1, ensure_ascii=False))
