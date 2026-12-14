// E1 (live eval 2026-11-14, text 40/50): chunk boundaries, policy retrieval and quote verification,
// the identifier / numeric code bugs, and the eval CLI's --case filter and data fixes.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { checkText, selectCases, type TextCase } from '../eval/cases';
import { ruleRoute, verifyPolicyAnswer } from '../src/graph';
import type { CatalogueClient } from '../src/knowledge/catalogue-client';
import { chunkId, chunkPolicyPage, policySections, policySparseText, policyQueryText } from '../src/knowledge/chunker';
import { fuseCandidates } from '../src/knowledge/fusion';
import { extractIdentifiers, extractNumbers } from '../src/knowledge/identifiers';
import { searchByGtin, sparseFor, collectionSpecs } from '../src/knowledge/qdrant';
import { engineWithGtinVariants, fromCatalogue } from '../src/knowledge/search';
import { loadConfig } from '../src/config';
import { jsonResponse } from './helpers';

const PAGES = (JSON.parse(readFileSync(join(__dirname, 'fixtures', 'policy-pages.json'), 'utf8')) as { pages: Array<{ url: string; title: string; text: string; updated_at: string }> }).pages;
const chunksOf = (p: (typeof PAGES)[number]) => chunkPolicyPage({ url: p.url, title: p.title, text: p.text, updatedAt: p.updated_at });
const words = (t: string) => new Set(t.toLowerCase().match(/[a-z0-9]+/g) ?? []);

describe('chunker: never mid-word, sections respected', () => {
  it('on all 9 live policy pages, every chunk starts and ends on a whole word of the page', () => {
    for (const p of PAGES) {
      const vocab = words(p.text);
      for (const c of chunksOf(p)) {
        const toks = c.text.toLowerCase().match(/[a-z0-9]+/g) ?? [];
        expect(vocab.has(toks[0] ?? ''), `${p.url} chunk ${c.index} starts "${c.text.slice(0, 20)}"`).toBe(true);
        expect(vocab.has(toks[toks.length - 1] ?? ''), `${p.url} chunk ${c.index} ends "${c.text.slice(-20)}"`).toBe(true);
        expect(c.text.length).toBeLessThanOrEqual(1700);
      }
    }
  });
  it('the old raw 200-char overlap is gone: no chunk begins with a fragment like "ited Kingdom"', () => {
    for (const p of PAGES) for (const c of chunksOf(p)) expect(c.text).not.toMatch(/^[a-z]/);
  });
  it('numbered top-level sections ("1. Scope ...") split the Terms; clauses (6.3) stay inside their section', () => {
    const terms = PAGES.find((p) => p.url.includes('terms-and-conditions-of-sale'))!;
    const sections = policySections(terms.text, terms.title);
    expect(sections.length).toBeGreaterThan(5);
    expect(sections[0].heading).toMatch(/^1\. Scope/);
    for (const c of chunksOf(terms)) {
      const tops = [...c.text.matchAll(/(?:^|\n\n)(\d{1,2})\.\s+[A-Z]/g)].map((m) => m[1]);
      expect(new Set(tops).size).toBeLessThanOrEqual(1); // never two top-level sections in one chunk
    }
  });
});

/** Qdrant's sparse scoring with the IDF modifier, over the 9 pages' chunks (offline). */
function rankPolicy(query: string) {
  const docs = PAGES.flatMap((p) => chunksOf(p).map((c) => ({ url: p.url, v: sparseFor(policySparseText(p.title, c.heading, c.text)) })));
  const df = new Map<number, number>();
  for (const d of docs) for (const i of new Set(d.v.indices)) df.set(i, (df.get(i) ?? 0) + 1);
  const N = docs.length;
  const q = sparseFor(policyQueryText(query)); // the query goes through the same vocabulary as policySearchFor
  return docs
    .map((d) => {
      let s = 0;
      d.v.indices.forEach((ix, k) => {
        const qi = q.indices.indexOf(ix);
        if (qi >= 0) s += q.values[qi] * d.v.values[k] * Math.log((N - (df.get(ix) ?? 0) + 0.5) / ((df.get(ix) ?? 0) + 0.5) + 1);
      });
      return { url: d.url, s };
    })
    .sort((a, b) => b.s - a.s);
}

describe('policy retrieval (sparse, title + heading weighted)', () => {
  it('a returns question retrieves the Returns Policy page first', () => {
    for (const q of ['What is your returns policy?', 'Can I return a faulty item?', 'How many days do I have to return an item?']) {
      expect(rankPolicy(q)[0].url, q).toBe('https://envision-connect.com/returns-policy/');
    }
  });
  it('every eval policy question: the top sparse hit is a page the eval allows (and the must-cite page when set)', () => {
    const cases = (JSON.parse(readFileSync(join(__dirname, '..', 'eval', 'text-cases.json'), 'utf8')).cases as TextCase[]).filter((c) => c.category === 'policy');
    expect(cases).toHaveLength(8);
    for (const c of cases) {
      const top = rankPolicy(c.query)[0].url;
      const slugs = c.expect.must_cite ?? c.expect.citation_slugs ?? [];
      expect(slugs.some((sl) => top.includes(`/${sl}/`)), `${c.id} "${c.query}" -> ${top}`).toBe(true);
    }
  });
  it('trade buying and privacy questions retrieve their own pages', () => {
    expect(rankPolicy('How does trade buying work?')[0].url).toBe('https://envision-connect.com/how-trade-buying-works/');
    expect(rankPolicy('What does your privacy policy say about my data?')[0].url).toBe('https://envision-connect.com/privacy-policy/');
  });
  it('rules route the phrased policy questions (policy-06 went to the answer route)', () => {
    for (const q of ['How does trade buying work?', 'What are your payment terms?', 'Who is the seller, and what are your company details?', 'What is your returns policy?']) {
      expect(ruleRoute(q, false), q).toBe('policy');
    }
    expect(ruleRoute('Which trade printer is best for an office?', false)).toBeNull();
  });
});

describe('quote verification tolerates typography, not wording', () => {
  const hits = [{ url: 'https://envision-connect.com/returns-policy/', heading: 'Returns', text: "Report any visible damage, shortages or incorrect items within 5 business days of delivery. Envision Connect's decision is final." }];
  it('curly quotes, a closing full stop and typographic apostrophes verify', () => {
    const a = 'You must “report any visible damage, shortages or incorrect items within 5 business days of delivery.” [https://envision-connect.com/returns-policy/] and "Envision Connect’s decision is final" [https://envision-connect.com/returns-policy/].';
    expect(verifyPolicyAnswer(a, hits)).toEqual({ ok: true, citations: ['https://envision-connect.com/returns-policy/'] });
  });
  it('a changed word still fails', () => {
    expect(verifyPolicyAnswer('"within 30 business days of delivery" [https://envision-connect.com/returns-policy/]', hits).ok).toBe(false);
  });
});

describe('identifier and numeric code bugs', () => {
  it('num-06: "48-port" is a 48-port constraint; 8-port and unstated switches are dropped', async () => {
    expect(extractNumbers('Ubiquiti 48-port switch')).toEqual([{ value: 48, unit: 'port', raw: '48-port' }]);
    expect(extractIdentifiers('USW-48-POE').codes).toEqual(['usw48poe']);
    const c = (id: string, text: string) => ({ product_id: id, text });
    const out = await fuseCandidates({
      query: 'Ubiquiti 48-port switch',
      filters: {},
      engine: [c('82919', 'Ubiquiti UniFi Switch Pro 8 Port 120W PoE'), c('82910', 'Ubiquiti 48XTP PoE Network Switch'), c('90001', 'Ubiquiti Switch 48-Port PoE')],
      dense: [],
      sparse: [],
      limit: 5,
    });
    expect(out.map((i) => i.product_id)).toEqual(['90001']);
  });
  it('id-sku-01: a part number with a space and a slash is one identifier, pinned at rank 1', async () => {
    expect(extractIdentifiers('S1203 TASTATUR/CH').codes).toContain('s1203tastaturch');
    const out = await fuseCandidates({
      query: 'S1203 TASTATUR/CH',
      filters: {},
      engine: [{ product_id: '74817', text: 'TERRA TYPE COVER PAD 1262 CH', sku: 'S1203 TASTATUR/CH' }],
      dense: [],
      sparse: [],
      limit: 5,
    });
    expect(out[0]).toMatchObject({ product_id: '74817', match_type: 'identifier' });
  });
  it('id-gtin-03 / id-gtin-05: UPC-12 and GTIN-14 queries also search the engine in the EAN-13 form the store holds', async () => {
    const seen: string[] = [];
    const catalogue: CatalogueClient = {
      exportPage: async () => ({ items: [], hasMore: false }),
      search: async (q) => {
        seen.push(q);
        return q === '0632983040478' ? [{ product_id: '71958', title: 'Kyocera TK-1150', gtin14: '00632983040478', category_ids: [] }] : [];
      },
    };
    const r = await engineWithGtinVariants(catalogue, '632983040478');
    expect(seen).toEqual(['632983040478', '0632983040478']);
    expect(r.map((p) => p.product_id)).toEqual(['71958']);
    await engineWithGtinVariants(catalogue, '00010343605527');
    expect(seen.slice(2)).toEqual(['00010343605527', '0010343605527']);
    const pinned = await fuseCandidates({ query: '632983040478', filters: {}, engine: r.map(fromCatalogue), dense: [], sparse: [], limit: 5 });
    expect(pinned[0]).toMatchObject({ product_id: '71958', match_type: 'identifier' });
  });
  it('the product index is also searched by exact gtin14 (payload filter, no embedding)', async () => {
    let body: Record<string, unknown> = {};
    const f = vi.fn(async (_u: string, init: RequestInit) => {
      body = JSON.parse(String(init.body));
      return jsonResponse({ result: { points: [] } });
    });
    await searchByGtin({ url: 'https://q.test', apiKey: 'k', tenantId: 't', fetchFn: f as unknown as typeof fetch }, collectionSpecs(4, 4).envision_products, ['00632983040478']);
    expect(JSON.stringify(body.filter)).toContain('{"key":"metadata.gtin14","match":{"any":["00632983040478"]}}');
  });
});

describe('eval CLI: --case, must_cite, clearer failures, data fixes', () => {
  const text = JSON.parse(readFileSync(join(__dirname, '..', 'eval', 'text-cases.json'), 'utf8')).cases as Array<TextCase & { change?: string }>;
  it('--case selects the named cases only', () => {
    expect(selectCases(text, 'id-sku-01').map((c) => c.id)).toEqual(['id-sku-01']);
    expect(selectCases(text, 'policy-01,num-06').map((c) => c.id)).toEqual(['num-06', 'policy-01']);
    expect(() => selectCases(text, 'nope')).toThrow('unknown case id nope');
    expect(selectCases(text, undefined)).toHaveLength(50);
  });
  it('the identifier failure names the match type ("rank1=74817 expected 74817" was a keyword match)', () => {
    const c = text.find((t) => t.id === 'id-sku-01')!;
    expect(checkText(c, { items: [{ product_id: '74817', match_type: 'keyword' }] }).detail).toBe('rank1=74817 matched as keyword, not identifier');
  });
  it('policy-01 must cite the Returns Policy; the Terms may be cited too', () => {
    const c = text.find((t) => t.id === 'policy-01')!;
    expect(checkText(c, { items: [], route: 'policy', citations: ['https://envision-connect.com/terms-and-conditions-of-sale/'] })).toEqual({ passed: false, detail: 'missing citation: returns-policy' });
    expect(checkText(c, { items: [], route: 'policy', citations: ['https://envision-connect.com/returns-policy/', 'https://envision-connect.com/terms-and-conditions-of-sale/'] }).passed).toBe(true);
  });
  it('each data fix carries its justification', () => {
    const changed = text.filter((c) => c.change);
    expect(changed.map((c) => c.id).sort()).toEqual(expect.arrayContaining(['num-01', 'num-06', 'policy-01', 'policy-08']));
    for (const c of changed) expect(c.change).toMatch(/^E1: /);
    const num06 = text.find((c) => c.id === 'num-06')!;
    for (const id of ['82494', '82910', '81723', '82919']) expect(num06.expect.all_in).not.toContain(id);
    expect(text.find((c) => c.id === 'num-01')!.expect.rank1_in).toContain('82024');
    expect(text.find((c) => c.id === 'policy-08')!.expect.citation_slugs).toContain('privacy-policy');
  });
});

// Codex E1 round 1 (S:/q/envision-build/e1qa/qa-probe.mjs), adapted to assert the fixes.
describe('E1 R1 fixes', () => {
  const url = 'https://envision-connect.com/returns-policy/';
  const hits = [{ url, heading: 'Returns', text: 'Returns allowed within 5 days of delivery for unused goods.' }];
  it('#1 probe: every quotation is verified, short ones too; an altered "9 days" fails', () => {
    expect(verifyPolicyAnswer(`"9 days" [${url}]`, hits).ok).toBe(false);
    expect(verifyPolicyAnswer(`Within "5 days" [${url}] as "Returns allowed within 5 days" [${url}].`, hits)).toEqual({ ok: true, citations: [url] });
    expect(verifyPolicyAnswer(`Within "9 days" [${url}] as "Returns allowed within 5 days" [${url}].`, hits).ok).toBe(false);
    expect(verifyPolicyAnswer(`"15 days" [${url}] and "Returns allowed within 5 days" [${url}]`, hits).ok).toBe(false);
  });
  it('#1: a citation alone, or only a trivial quote, is not support (minimum 3 words, configurable)', () => {
    expect(verifyPolicyAnswer(`You have five days [${url}].`, hits).ok).toBe(false);
    expect(verifyPolicyAnswer(`"5 days" [${url}]`, hits).ok).toBe(false);
    expect(verifyPolicyAnswer(`"5 days" [${url}]`, hits, 2).ok).toBe(true);
    expect(loadConfig({}).policy.minQuoteWords).toBe(3);
    expect(loadConfig({ ENVISION_POLICY_MIN_QUOTE_WORDS: '5' }).policy.minQuoteWords).toBe(5);
  });
  it('#2 probe: a heading right after text starts a new section (no blank line needed)', () => {
    expect(policySections('1. Scope\nScope text.\n\n2. Returns\nReturn text.', 'Policy')).toEqual([
      { heading: '1. Scope', text: '1. Scope\n\nScope text.' },
      { heading: '2. Returns', text: '2. Returns\n\nReturn text.' },
    ]);
    expect(policySections('Intro text.\n3. Prices\nPrices are net.', 'Terms').map((x) => x.heading)).toEqual(['Terms', '3. Prices']);
    expect(policySections('1.1 A clause.\n6.3 Another clause.', 'Terms').map((x) => x.heading)).toEqual(['Terms']);
  });
  it('#3 probe: unchanged text keeps its id when a preamble is inserted; repeated text stays distinct', () => {
    const page = { url, title: 'Policy', updatedAt: '2026-11-14', text: '1. Scope\n\nScope text.\n\n2. Returns\n\nReturn text.' };
    const before = chunkPolicyPage(page);
    const after = chunkPolicyPage({ ...page, text: `Preamble.\n\n${page.text}` });
    expect(before.length).toBe(2);
    for (const c of before) expect(after.find((d) => d.text === c.text)?.id).toBe(c.id);
    const twice = chunkPolicyPage({ ...page, text: '1. Scope\n\nSame text.\n\n2. Returns\n\nSame text.' });
    expect(new Set(twice.map((c) => c.id)).size).toBe(twice.length);
    expect(chunkId(url, 'x', 0)).not.toBe(chunkId(url, 'x', 1));
  });
  it('#4: an unknown id mixed with valid ones is an error, not silently dropped', () => {
    const cases = JSON.parse(readFileSync(join(__dirname, '..', 'eval', 'text-cases.json'), 'utf8')).cases as TextCase[];
    expect(() => selectCases(cases, 'id-sku-01,id-sku-99')).toThrow('unknown case id id-sku-99');
    expect(selectCases(cases, 'id-sku-01,img-ocr-01', new Set([...cases.map((c) => c.id), 'img-ocr-01'])).map((c) => c.id)).toEqual(['id-sku-01']);
  });
});
