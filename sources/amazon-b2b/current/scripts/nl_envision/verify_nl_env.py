"""Verify the Dutch envision page set from the host. verify_nl_env.py <stg|live>.  Staging uses basic auth; live is public. Read-only."""
import json
import pathlib
import re
import sys
import time

from ssh_lib2 import HOME, client, put, run

target = sys.argv[1]
base = 'https://envision-connect.com/' + ('stg-nl/' if target == 'stg' else '')
rc = json.loads(pathlib.Path(f'receipts/envision-nlpages-{target}-apply.json').read_text())
pages = {x['slug']: x for x in rc['created']}
routes = [('nl/', 'landing')] + [(f"nl/{x['slug_nl']}/", x['slug']) for x in rc['created'] if x['slug'] != '(landing)'] + [('', 'english-home'), ('shop/', 'english-shop'), ('fr/', 'fr-stays-inactive')]
auth = json.loads(pathlib.Path('C:/Users/PC/Documents/nl-staging-secrets/envision-staging-auth.json').read_text()) if target == 'stg' else None
script = r'''
import base64, json, re, sys, urllib.request, urllib.error
base = sys.argv[1]; routes = json.loads(sys.argv[2]); tok = sys.argv[3]
res = {}
for rt, label in routes:
    h = {"User-Agent": "Mozilla/5.0 nl-verify"}
    if tok: h["Authorization"] = "Basic " + tok
    try:
        x = urllib.request.urlopen(urllib.request.Request(base + rt, headers=h), timeout=90); code = x.status; body = x.read().decode("utf-8", "replace"); final = x.geturl(); hd = dict(x.headers)
    except urllib.error.HTTPError as e:
        code = e.code; body = e.read().decode("utf-8", "replace")[:30000]; final = base + rt; hd = dict(e.headers)
    m = re.search(r"<html[^>]*lang=\"([^\"]*)\"", body); t = re.search(r"<title>([^<]*)", body)
    res[rt or "/"] = {"label": label, "code": code, "final": final.replace(base, "<base>")[:70], "lang": m.group(1) if m else "", "title": (t.group(1) if t else "")[:60],
        "bytes": len(body), "php_errors": len(re.findall(r"(Fatal error|Parse error|Warning:|Notice:)", body)), "hreflang": sorted(set(re.findall(r'hreflang="([^"]+)"', body)))[:6],
        "robots_noindex": "noindex" in hd.get("X-Robots-Tag", "").lower() or bool(re.search(r'name="robots"[^>]*noindex', body)),
        "provenance_visible": "machine draft" in body.lower() or "accepted for publication" in body.lower(),
        "english_legal_leftover": len(re.findall(r"(Data Controller|Terms and Conditions of Sale|Returns & RMA)", body))}
print(json.dumps(res))
'''
c = client()
put(c, script.encode(), f'{HOME}/.nlv2.py', 0o600)
import base64
tok = base64.b64encode(f"{auth['user']}:{auth['password']}".encode()).decode() if auth else ''
try:
    r = json.loads(run(c, f"python3 {HOME}/.nlv2.py '{base}' '{json.dumps(routes)}' '{tok}'", 1200)[1])
finally:
    run(c, f'rm -f {HOME}/.nlv2.py', check=False)
c.close()
nl_pages = {k: v for k, v in r.items() if k.startswith('nl/')}
checks = {
    'all_dutch_pages_200': all(v['code'] == 200 for v in nl_pages.values()),
    'dutch_lang_attr': all(v['lang'].lower().startswith('nl') for v in nl_pages.values()),
    'no_php_errors': all(v['php_errors'] == 0 for v in r.values()),
    'no_visible_provenance': not any(v['provenance_visible'] for v in r.values()),
    'dutch_content_pages_not_english': all(v['english_legal_leftover'] <= 2 for v in nl_pages.values()),   # footer menu labels stay English (menus belong to their owning session)
    'english_home_and_shop_ok': r['/']['code'] == 200 and r['shop/']['code'] == 200,
    'french_still_inactive': r['fr/']['code'] == 404,
    'landing_has_hreflang_nl': any('nl' in h.lower() for h in r['nl/']['hreflang']),
    'complete_page_set': len(nl_pages) == 13 and len(pages) == 13,
    'staging_noindex': (target != 'stg') or all(v['robots_noindex'] for v in r.values()),
}
out = {'ts': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'target': target, 'checks': checks, 'pages': r}
pathlib.Path(f'receipts/envision-nlpages-{target}-verify.json').write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding='utf-8')
print(json.dumps(checks))
for k, v in r.items():
    print(k, v['code'], v['lang'], v['title'][:36], 'hreflang', v['hreflang'][:4])
failed = [k for k, ok in checks.items() if not ok]
if failed:
    print('VERIFY FAILED:', failed)
    sys.exit(1)
