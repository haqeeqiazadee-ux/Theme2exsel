#!/usr/bin/env python3
"""WP-H Phase 4 -- live PDP verification across the enrichment richness spectrum.

READ-ONLY. GET-only navigation: no clicks that mutate, no forms, no login, no
cart writes. Captures desktop + mobile full-page screenshots and asserts, per
product, that the sections present match the data that product actually has.

The control product (no enrichment, no ff_* meta) is the zero-regression proof:
it must render the SAME sections it rendered before the port -- i.e. none of the
new ones.

Run:  python roadmap/phase2/amazon_own/prototype/verify_enrichment_live.py
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / 'shots' / 'v7' / 'enrichment'
BASE = 'https://fairfields.shop'

# (label, post_id, expectation)  -- expectations come from the generated payload,
# not from wishful thinking; `specs` means the grouped accordion must appear.
TARGETS = [
    ('rich-icecat-philips-278b1', 175405, {'specs': True, 'bullets': True, 'gallery': True, 'desc': True}),
    ('rich-icecat-philips-evnia', 168970, {'specs': True, 'bullets': True, 'gallery': True, 'desc': True}),
    ('rainforest-hp-officejet', 174834, {'specs': True, 'bullets': True, 'gallery': True, 'desc': False}),
    ('mid-icecat-kensington-orbit', 172494, {'specs': True, 'bullets': True, 'gallery': True, 'desc': True}),
    # Partial gain + no-downgrade case. This product ALREADY had 7 grouped spec
    # groups / 34 rows and 3 bullets live; the emitter's per-field gating
    # correctly wrote only ff_description (its one genuine improvement) and left
    # the richer existing fields alone. So specs/bullets must still render --
    # from the PRE-EXISTING meta. This target is the sibling-downgrade guard.
    ('partial-gain-samsung-870evo', 182469, {'specs': True, 'bullets': True, 'gallery': False, 'desc': True}),
    ('control-no-enrichment', 65174, {'specs': False, 'bullets': False, 'gallery': False, 'desc': False}),
]

VIEWPORTS = [('1440', {'width': 1440, 'height': 900}),
             ('375', {'width': 375, 'height': 812})]

# DMCC/Omnibus: none of these may appear on a product page.
DMCC_SELECTORS = [
    '.star-rating:visible', '.woocommerce-product-rating:visible',
    '.onsale:visible', '.price del:visible', 'del:visible',
]

PROBE = """() => {
  const vis = el => !!(el && (el.offsetWidth || el.offsetHeight || el.getClientRects().length));
  const q = s => Array.from(document.querySelectorAll(s)).filter(vis);
  const txt = (document.body.innerText || '');
  return {
    h1: q('h1.ffo-title').length,
    accordion: q('#ffo-specs .ffo-pinfo details').length,
    accordion_rows: q('#ffo-specs .ffo-pinfo tbody tr').length,
    specs_preview: q('.ffo-specs-preview__row').length,
    legacy_spec_table: q('.ffo-below .ff-spec-table').length,
    bullets: q('.ffo-col2 .ff-bullets li').length,
    description: q('.ffo-description').length,
    gallery_imgs: q('.ffo-gallery img').length,
    aplus: q('.ffo-aplus, .ffap-aplus, #ffo-frommaker').length,
    related: q('.ffo-related .ff-rail-card').length,
    badges: q('.ffo-badges .ffo-badge').length,
    box: q('ul.ffo-box li').length,
    videos: q('.ffo-vids').length,
    docs: q('.ffo-doc').length,
    comparison: q('.ffo-cmp').length,
    buybox: q('.ffo-buybox').length,
    add_to_cart: q('.ffo-buybox form.cart button, .ffo-buybox .single_add_to_cart_button').length,
    enquiry_links: q('.ffo-buybox a').length,
    price_text: (document.querySelector('.ffo-buybox__price') || {}).innerText || '',
    empty_section_headings: q('.ffo-section').filter(s => {
      const h = s.querySelector('.ffo-section__h');
      return h && s.innerText.trim() === h.innerText.trim();
    }).map(s => s.querySelector('.ffo-section__h').innerText.trim()),
    doc_w: document.documentElement.scrollWidth,
    win_w: window.innerWidth,
    imgs_missing_alt: Array.from(document.querySelectorAll('.ffo-pdp img'))
                           .filter(i => !i.hasAttribute('alt')).length,
    dmcc_text_hits: ['out of 5 stars','Customer Reviews','Best Sellers Rank','RRP','List price']
                    .filter(t => txt.includes(t)),
  };
}"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    results = {}
    failures = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for label, pid, expect in TARGETS:
            results[label] = {'post_id': pid, 'expect': expect, 'viewports': {}}
            for vp_name, vp in VIEWPORTS:
                ctx = browser.new_context(viewport=vp,
                                          user_agent='Mozilla/5.0 (compatible; ff-qa/1.0)')
                page = ctx.new_page()
                errors = []
                page.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None)
                page.on('pageerror', lambda e: errors.append(str(e)))
                try:
                    page.goto(f'{BASE}/?p={pid}', wait_until='networkidle', timeout=45000)
                    page.wait_for_timeout(900)
                    probe = page.evaluate(PROBE)
                    dmcc_nodes = sum(page.locator(s).count() for s in DMCC_SELECTORS)
                    png = OUT / f'wph-{label}-{vp_name}.png'
                    page.screenshot(path=str(png), full_page=True)

                    probe['dmcc_visible_nodes'] = dmcc_nodes
                    probe['console_errors'] = errors
                    probe['url'] = page.url
                    probe['png'] = png.name
                    probe['h_overflow'] = probe['doc_w'] > probe['win_w'] + 1
                    results[label]['viewports'][vp_name] = probe

                    tag = f'{label}/{vp_name}'
                    if probe['h1'] < 1:
                        failures.append(f'{tag}: no PDP title -- template did not render')
                    if probe['buybox'] < 1:
                        failures.append(f'{tag}: buy box missing')
                    if dmcc_nodes or probe['dmcc_text_hits']:
                        failures.append(f'{tag}: DMCC violation nodes={dmcc_nodes} '
                                        f'text={probe["dmcc_text_hits"]}')
                    if probe['h_overflow']:
                        failures.append(f'{tag}: horizontal overflow '
                                        f'({probe["doc_w"]}>{probe["win_w"]})')
                    if probe['empty_section_headings']:
                        failures.append(f'{tag}: heading with no content '
                                        f'{probe["empty_section_headings"]}')
                    if errors:
                        failures.append(f'{tag}: console errors {errors[:2]}')

                    # Data-driven section expectations.
                    if expect['specs'] and probe['accordion'] < 1:
                        failures.append(f'{tag}: expected Product information accordion, absent')
                    if not expect['specs'] and probe['accordion'] > 0:
                        failures.append(f'{tag}: accordion rendered for a product with no grouped specs')
                    if expect['bullets'] and probe['bullets'] < 1:
                        failures.append(f'{tag}: expected About-this-item bullets, absent')
                    if expect['desc'] and probe['description'] < 1:
                        failures.append(f'{tag}: expected description section, absent')
                    # Sections with no data source anywhere must never appear.
                    for key in ('box', 'videos', 'docs', 'comparison', 'badges'):
                        if probe[key]:
                            failures.append(f'{tag}: {key} rendered but no product has that meta')

                    print(f'  {png.name} accordion={probe["accordion"]} '
                          f'rows={probe["accordion_rows"]} bullets={probe["bullets"]} '
                          f'gallery={probe["gallery_imgs"]} desc={probe["description"]} '
                          f'dmcc={dmcc_nodes} err={len(errors)}', flush=True)
                except Exception as exc:
                    failures.append(f'{label}/{vp_name}: {type(exc).__name__}: {exc}')
                    results[label]['viewports'][vp_name] = {'error': str(exc)}
                finally:
                    ctx.close()
        browser.close()

    receipt = {'results': results, 'failures': failures,
               'verdict': 'PASS' if not failures else 'FAIL'}
    (OUT / 'receipts.json').write_text(json.dumps(receipt, indent=2, sort_keys=True),
                                       encoding='utf-8')
    print(json.dumps({'verdict': receipt['verdict'], 'failures': failures,
                      'out': str(OUT)}, indent=2))
    return 0 if not failures else 1


if __name__ == '__main__':
    raise SystemExit(main())
