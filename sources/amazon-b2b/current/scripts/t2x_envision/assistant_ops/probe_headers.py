"""Read-only: the store's response headers that matter for the microphone, workers and wasm."""
import requests

r = requests.get("https://envision-connect.com/", headers={"User-Agent": "Mozilla/5.0 (envision-widget-probe)"}, timeout=60)
for k in ("permissions-policy", "content-security-policy", "content-security-policy-report-only", "cross-origin-opener-policy", "cross-origin-embedder-policy", "x-frame-options"):
    print(k, "=", (r.headers.get(k) or "(none)")[:400])
