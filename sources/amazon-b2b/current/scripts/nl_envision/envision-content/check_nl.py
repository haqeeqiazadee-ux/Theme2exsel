"""Structure and fact parity between the English source pages and the Dutch drafts. Prints one line per page and a verdict; exit 1 on any failure.
Checks: same HTML tag sequence, same shortcodes, same numbers (as a multiset: nothing missing, nothing added, same counts), same URLs and email addresses, no added question marks (lost-character guard),
non-empty Dutch title and content. (Semantic fidelity is NOT checked here; that is the Codex content review.)"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).parent
EN, NL = ROOT / 'en', ROOT / 'nl'
PAGES = ['privacy-policy', 'returns-policy', 'terms-and-conditions-of-sale', 'about-us', 'request-quote', 'thank-you',
         'contact-us', 'faqs', 'my-account', 'cart', 'checkout', 'track-your-order', 'blog']
TAG = re.compile(r'</?([a-zA-Z][a-zA-Z0-9]*)')
SC = re.compile(r'\[/?[a-zA-Z_][^\]]*\]')
NUM = re.compile(r'\d[\d.,/+\-() ]*\d|\d')
URL = re.compile(r'https?://[^\s"\'<>)]+')
MAIL = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
bad = 0
PLACEHOLDERS = {'[order number and items]': '[bestelnummer en artikelen]', '[date]': '[datum]', '[your name]': '[jouw naam]', '[your address]': '[jouw adres]'}
for slug in PAGES:
    e = json.loads((EN / f'{slug}.json').read_text(encoding='utf-8'))
    p = NL / f'{slug}.json'
    if not p.exists():
        print(slug, 'MISSING')
        bad += 1
        continue
    n = json.loads(p.read_text(encoding='utf-8'))
    problems = []
    if not n.get('title_nl', '').strip():
        problems.append('empty title')
    if e['content'].strip() and not n.get('content_nl', '').strip():
        problems.append('empty content')
    c_en, c_nl = e['content'], n.get('content_nl', '')
    if TAG.findall(c_en) != TAG.findall(c_nl):
        problems.append('html tag sequence differs')
    c_en_sc = c_en
    for en_ph, nl_ph in PLACEHOLDERS.items():   # form placeholders are translated on purpose; every other bracket token must be identical
        c_en_sc = c_en_sc.replace(en_ph, nl_ph)
    if SC.findall(c_en_sc) != SC.findall(c_nl):
        problems.append('shortcodes differ')
    if sorted(URL.findall(c_en)) != sorted(URL.findall(c_nl)):
        problems.append('urls differ')
    if sorted(MAIL.findall(c_en)) != sorted(MAIL.findall(c_nl)):
        problems.append('emails differ')
    txt_en, txt_nl = re.sub(r'<[^>]+>', ' ', c_en), re.sub(r'<[^>]+>', ' ', c_nl)
    from collections import Counter
    ne, nn = Counter(re.sub(r'\D', '', x) for x in NUM.findall(txt_en)), Counter(re.sub(r'\D', '', x) for x in NUM.findall(txt_nl))
    if ne - nn:
        problems.append('numbers missing: ' + ','.join(sorted((ne - nn).elements()))[:60])
    if nn - ne:
        problems.append('numbers added: ' + ','.join(sorted((nn - ne).elements()))[:60])
    if c_nl.count('?') > c_en.count('?') + 2 or n.get('title_nl', '').count('?') > e['title'].count('?'):
        problems.append('extra question marks (lost characters?)')
    print(slug, 'OK' if not problems else 'FAIL: ' + '; '.join(problems), f'| en {len(c_en)} nl {len(c_nl)} chars')
    bad += bool(problems)
lp = NL / 'landing.json'
if not lp.exists():
    print('landing MISSING')
    bad += 1
else:
    l = json.loads(lp.read_text(encoding='utf-8'))
    ok = l.get('title_nl') and len(l.get('content_nl', '')) > 400 and 'http' not in l['content_nl'].replace('href="/', '')
    print('landing', 'OK' if ok else 'FAIL', f"| {len(l.get('content_nl', ''))} chars")
    bad += not ok
print('VERDICT', 'PASS' if not bad else f'FAIL ({bad})')
sys.exit(1 if bad else 0)
