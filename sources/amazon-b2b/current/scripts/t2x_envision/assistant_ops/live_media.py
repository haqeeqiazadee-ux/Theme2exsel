"""Live check of the dictation route: a spoken WAV through the store's /media to the service's speech-to-text.

Run via via_uk.py. Prints statuses and the transcript only (the clip is synthetic speech made on this PC).
"""
import base64
import json
import sys

import requests

BASE = "https://envision-connect.com/wp-json/t2x-assistant/v1"
H = {"Origin": "https://envision-connect.com", "User-Agent": "Mozilla/5.0 (envision-widget-check)", "Content-Type": "application/json"}
wav = open(sys.argv[1], "rb").read()
out = {"clip_bytes": len(wav)}
s = requests.Session()
r = s.post(BASE + "/media", headers=H, data=json.dumps({"kind": "audio", "mime": "audio/wav", "data_b64": "QUJD"}), timeout=40)
out["no_session"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/session", headers=H, data="{}", timeout=40)
csrf = (r.json() or {}).get("csrf", "")
HC = {**H, "X-T2X-CSRF": csrf}
r = s.post(BASE + "/media", headers=HC, data=json.dumps({"kind": "audio", "mime": "video/webm", "data_b64": "QUJD"}), timeout=40)
out["bad_mime"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/media", headers={**HC, "Origin": "https://evil.example"}, data=json.dumps({"kind": "audio", "mime": "audio/wav", "data_b64": "QUJD"}), timeout=40)
out["cross_site"] = [r.status_code, (r.json() or {}).get("code")]
r = s.post(BASE + "/media", headers=HC, data=json.dumps({"kind": "audio", "mime": "audio/wav", "data_b64": base64.b64encode(wav).decode()}), timeout=90)
try:
    j = r.json()
except ValueError:
    j = {"raw": r.text[:200]}
out["voice_note"] = {"status": r.status_code, "cache": r.headers.get("Cache-Control"), "keys": sorted(j.keys()) if isinstance(j, dict) else None, "text": j.get("text") if isinstance(j, dict) else None, "code": j.get("code") if isinstance(j, dict) else None}
print(json.dumps(out, indent=1))
