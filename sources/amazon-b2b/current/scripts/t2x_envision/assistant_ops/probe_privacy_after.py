"""Read-only: the public privacy page after the update."""
import json
import re

import requests

r = requests.get("https://envision-connect.com/privacy-policy/", headers={"User-Agent": "Mozilla/5.0 (envision-widget-probe)"}, timeout=60)
t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
i = t.find("14. Our Website Assistant")
print(json.dumps({
    "status": r.status_code,
    "section_14": i >= 0,
    "providers_named": all(x in t for x in ("Groq", "Voyage AI", "Langfuse", "LangSmith", "Railway")),
    "last_updated": (re.search(r"Last updated: ([0-9]+ [A-Za-z]+ [0-9]{4})", t) or [None, None])[1],
    "old_no_transfer_sentence_gone": "We do not transfer your personal data outside the European Economic Area (EEA)." not in t,
    "new_transfer_sentence": "Apart from the website assistant described in section 14, we do not transfer your personal data outside the EEA." in t,
    "retention_pointer": "Website assistant conversations: see section 14." in t,
    "headings": len(re.findall(r"<h2", r.text)),
    "section_14_start": t[i:i + 220] if i >= 0 else "",
}, indent=1))
