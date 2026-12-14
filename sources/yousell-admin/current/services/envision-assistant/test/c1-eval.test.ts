// Card C1 section 5: the eval datasets and their checks, run OFFLINE through yousell's runEvalSuite
// with an oracle (expected answers) and with deliberately wrong systems. `npm run eval` runs the same
// cases against a live service; that is not done here.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { checkImage, checkText, runSuites, type EvalActual, type ImageCase, type TextCase, type Thresholds } from '../eval/cases';
import { toGtin14 } from '../src/knowledge/identifiers';

const E = join(__dirname, '..', 'eval');
const text = JSON.parse(readFileSync(join(E, 'text-cases.json'), 'utf8')).cases as TextCase[];
const image = JSON.parse(readFileSync(join(E, 'image-cases.json'), 'utf8')).cases as ImageCase[];
const thresholds = JSON.parse(readFileSync(join(E, 'thresholds.json'), 'utf8')) as Thresholds;

const oracleText = (c: TextCase): EvalActual => {
  const e = c.expect;
  switch (c.category) {
    case 'identifier':
      return { items: [{ product_id: e.rank1!, match_type: 'identifier' }] };
    case 'numeric':
      return { items: [e.rank1_in![0], ...e.all_in!.filter((id) => id !== e.rank1_in![0]).slice(0, 4)].map((id) => ({ product_id: id, match_type: 'keyword' })) };
    case 'policy':
      return { items: [], route: 'policy', citations: [`${e.citation_origin}${e.citation_slugs![0]}/`] };
    case 'category':
      return { items: e.any_of!.slice(0, 5).map((id) => ({ product_id: id, match_type: 'keyword' })) };
  }
};
const oracleImage = (c: ImageCase): EvalActual =>
  c.category === 'visual'
    ? { items: [{ product_id: c.expect.product!, match_type: 'image', evidence: { confidence: 'possible' } }] }
    : { items: [{ product_id: c.expect.rank1!, match_type: 'identifier', evidence: { confidence: 'verified' } }] };

describe('datasets', () => {
  it('50 text cases (identifier, numeric, policy, category) and 20 image cases (barcode, ocr, visual), unique ids', () => {
    expect(text).toHaveLength(50);
    expect(image).toHaveLength(20);
    const count = (xs: Array<{ category: string }>) => xs.reduce<Record<string, number>>((m, x) => ({ ...m, [x.category]: (m[x.category] ?? 0) + 1 }), {});
    expect(count(text)).toEqual({ identifier: 15, numeric: 12, policy: 8, category: 15 });
    expect(count(image)).toEqual({ barcode: 8, ocr: 6, visual: 6 });
    expect(new Set([...text, ...image].map((c) => c.id)).size).toBe(70);
  });
  it('every GTIN query and barcode is a valid GS1 code; numeric rank-1 sets lie inside the constraint sets', () => {
    for (const c of text.filter((t) => t.id.startsWith('id-gtin'))) expect(toGtin14(c.query)).not.toBeNull();
    for (const c of image.filter((i) => i.category === 'barcode')) expect(toGtin14(c.image.barcodes![0])).not.toBeNull();
    for (const c of text.filter((t) => t.category === 'numeric')) {
      expect(c.expect.rank1_in!.length).toBeGreaterThan(0);
      for (const id of c.expect.rank1_in!) expect(c.expect.all_in).toContain(id);
    }
  });
  it('thresholds are the plan 13.3 release gates', () => {
    expect(thresholds).toMatchObject({ text_min_ratio: 0.9, image_min_ratio: 0.85, category_min_ratio: { identifier: 1, policy: 1 } });
  });
});

describe('checks through yousell runEvalSuite', () => {
  it('the oracle passes every case and both gates', async () => {
    const r = await runSuites(text, image, thresholds, { text: async (c) => oracleText(c), image: async (c) => oracleImage(c) });
    expect(r.text.scorecard).toMatchObject({ total: 50, passed: 50 });
    expect(r.image.scorecard).toMatchObject({ total: 20, passed: 20 });
    expect(r.passed).toBe(true);
  });
  it('one wrong identifier fails the gate even at 98% overall (rank 1 is 100%)', async () => {
    const r = await runSuites(text, image, thresholds, {
      text: async (c) => (c.id === 'id-sku-01' ? { items: [{ product_id: '1', match_type: 'keyword' }] } : oracleText(c)),
      image: async (c) => oracleImage(c),
    });
    expect(r.text.scorecard.ratio).toBeCloseTo(0.98);
    expect(r.text.gate).toEqual({ passed: false, reasons: ['identifier 14/15 < 1'] });
  });
  it('a broken numeric constraint, a wrong citation, a "verified" visual guess and a transport error all fail', () => {
    const num = text.find((c) => c.category === 'numeric')!;
    expect(checkText(num, { items: [{ product_id: '999999999', match_type: 'semantic' }] }).passed).toBe(false);
    const pol = text.find((c) => c.category === 'policy')!;
    expect(checkText(pol, { items: [], route: 'policy', citations: ['https://evil.example/returns-policy/'] }).passed).toBe(false);
    expect(checkText(pol, { items: [], route: 'policy', citations: [] }).passed).toBe(false);
    const vis = image.find((c) => c.category === 'visual')!;
    expect(checkImage(vis, { items: [{ product_id: vis.expect.product!, match_type: 'identifier', evidence: { confidence: 'verified' } }] }).passed).toBe(false);
    expect(checkImage(vis, { items: [], error: 'image fixture missing' }).passed).toBe(false);
  });
  it('an image set below 85% fails its gate', async () => {
    const r = await runSuites(text, image, thresholds, {
      text: async (c) => oracleText(c),
      image: async (c) => (c.category === 'visual' ? { items: [] } : oracleImage(c)),
    });
    expect(r.image.scorecard).toMatchObject({ passed: 14, total: 20 });
    expect(r.passed).toBe(false);
  });
});
