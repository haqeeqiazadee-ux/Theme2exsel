"""Read-only: does the store's privacy notice mention the assistant or its processors?"""
import json
import re

import requests

H = {"User-Agent": "Mozilla/5.0 (envision-widget-probe)"}
out = {}
for path in ("/privacy-policy/", "/privacy/", "/cookie-policy/", "/cookies/"):
    r = requests.get("https://envision-connect.com" + path, headers=H, timeout=60, allow_redirects=True)
    t = re.sub(r"<[^>]+>", " ", r.text)
    out[path] = {"status": r.status_code, "final": r.url, "chars": len(t)}
    if r.status_code == 200:
        out[path]["mentions"] = {k: len(re.findall(k, t, re.I)) for k in ("assistant", r"\bAI\b", "artificial intelligence", "chat", "Groq", "Voyage", "Railway", "Langfuse", "LangSmith", "Qdrant", "automated")}
print(json.dumps(out, indent=1))
