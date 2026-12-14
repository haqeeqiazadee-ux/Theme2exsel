"""Host-side probe: probe.py <stg|live> path [path...]. Prints status, redirect target, <title>, hreflang pairs, and a few content markers. Read-only."""
import base64, json, pathlib, re, sys
from ssh_lib2 import HOME, client, put, run
target, paths = sys.argv[1], sys.argv[2:]
base = 'https://envision-connect.com' + ('/stg-nl' if target == 'stg' else '')
auth = json.loads(pathlib.Path('C:/Users/PC/Documents/nl-staging-secrets/envision-staging-auth.json').read_text()) if target == 'stg' else None
tok = base64.b64encode(f"{auth['user']}:{auth['password']}".encode()).decode() if auth else ''
script = r'''
import json, re, sys, urllib.request, urllib.error
base, paths, tok = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3]
class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NoRedir)
out = {}
for p in paths:
    h = {"User-Agent": "Mozilla/5.0 probe"}
    if tok: h["Authorization"] = "Basic " + tok
    try:
        x = op.open(urllib.request.Request(base + p, headers=h), timeout=90); code = x.status; body = x.read().decode("utf-8", "replace"); loc = ""
    except urllib.error.HTTPError as e:
        code = e.code; body = e.read().decode("utf-8", "replace")[:20000]; loc = e.headers.get("Location", "")
    t = re.search(r"<title>([^<]*)", body); d = re.search(r'<meta name="description" content="([^"]*)"', body)
    out[p] = {"code": code, "location": loc.replace(base, "<base>"), "title": (t.group(1) if t else "")[:90], "desc": (d.group(1) if d else "")[:60],
              "hreflang": [(re.search(r'hreflang="([^"]+)"', l, re.I).group(1), (re.search(r'href="([^"]+)"', l) or [0, ""])[1].replace(base, "<base>")) for l in re.findall(r"<link[^>]*hreflang=[^>]*>", body, re.I)][:4], "canonical": (re.search(r'<link rel="canonical" href="([^"]+)"', body) or [0, ""])[1].replace(base, "<base>"), "lang": (re.search(r"<html[^>]*lang=\"([^\"]*)\"", body) or [0, ""])[1],
              "has_5000": "5.000" in body, "has_en_ph": bool(re.search(r"\[(date|your name|your address|order number and items)\]", body)), "has_nl_ph": "[datum]" in body}
print(json.dumps(out))
'''
c = client(); put(c, script.encode(), f'{HOME}/.probe.py', 0o600)
try:
    r = json.loads(run(c, f"python3 {HOME}/.probe.py '{base}' '{json.dumps(paths)}' '{tok}'", 600)[1])
finally:
    run(c, f'rm -f {HOME}/.probe.py', check=False); c.close()
for p, v in r.items(): print(p, json.dumps(v, ensure_ascii=False))
