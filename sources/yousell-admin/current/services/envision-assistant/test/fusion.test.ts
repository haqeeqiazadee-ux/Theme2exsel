import { describe, expect, it } from 'vitest';
import { fuseCandidates, type Candidate } from '../src/knowledge/fusion';
import { extractIdentifiers, extractNumbers, mentionsNumber, toGtin14 } from '../src/knowledge/identifiers';
import { buildResultSet, ResultSet, resultSetId } from '../src/knowledge/result-contract';

const c = (id: string, text: string, extra: Partial<Candidate> = {}): Candidate => ({ product_id: id, text, ...extra });
const s = (id: string, text: string, score: number, extra: Partial<Candidate> = {}) => ({ ...c(id, text, extra), score });

describe('identifier rules (port of AB2B idstamp_gtin14)', () => {
  it('validates GS1 check digits and pads to GTIN-14', () => {
    expect(toGtin14('5012345678900')).toBe('05012345678900');
    expect(toGtin14('96385074')).toBe('00000096385074');
    expect(toGtin14('5012345678901')).toBeNull();
    expect(toGtin14('00000000')).toBeNull();
    expect(toGtin14('abc')).toBeNull();
  });

  it('extracts GTINs and part numbers, not unit numbers', () => {
    expect(extractIdentifiers('WD80EFAX 5012345678900 8TB nas')).toEqual({ gtins: ['05012345678900'], codes: ['wd80efax'] });
    expect(extractIdentifiers('2-bay i7 057H DS224+').codes).toEqual(['057h', 'ds224']);
  });

  it('8TB never matches 18TB or 8.5TB', () => {
    const [n] = extractNumbers('8tb nas drive');
    expect(n).toMatchObject({ value: 8, unit: 'tb' });
    expect(mentionsNumber('WD Red Plus 8TB NAS', n)).toBe(true);
    expect(mentionsNumber('WD Red Pro 18TB NAS', n)).toBe(false);
    expect(mentionsNumber('Seagate 8.5 TB', n)).toBe(false);
    expect(mentionsNumber('8 terabytes', n)).toBe(true);
  });
});

describe('fusion hard constraints (plan section 3)', () => {
  it('pins an exact GTIN match at the top even when the engine ranks it low', async () => {
    const items = await fuseCandidates({
      query: '5012345678900',
      filters: {},
      engine: [c('p1', 'Other product'), c('p2', 'Another'), c('p9', 'Target', { gtin14: '05012345678900' })],
      dense: [s('p1', 'Other product', 0.9)],
      sparse: [],
      limit: 10,
    });
    expect(items[0]).toMatchObject({ product_id: 'p9', match_type: 'identifier' });
  });

  it('pins an exact MPN match found only semantically', async () => {
    const items = await fuseCandidates({
      query: 'need WD80EFAX',
      filters: {},
      engine: [c('p1', 'WD Red 8TB')],
      dense: [s('p7', 'WD Red Plus', 0.5, { mpn: 'WD80-EFAX' })],
      sparse: [],
      limit: 10,
    });
    expect(items[0]).toMatchObject({ product_id: 'p7', match_type: 'identifier' });
  });

  it('drops 18TB candidates for an 8TB query instead of demoting them', async () => {
    const items = await fuseCandidates({
      query: '8TB NAS drive',
      filters: {},
      engine: [c('p18', 'WD Red Pro 18TB NAS'), c('p8', 'WD Red Plus 8TB NAS')],
      dense: [s('p18', 'WD Red Pro 18TB NAS', 0.99), s('p85', 'Seagate 8.5TB', 0.98)],
      sparse: [],
      limit: 10,
    });
    expect(items.map((i) => i.product_id)).toEqual(['p8']);
    expect(items[0].evidence.exact_numbers).toEqual(['8TB']);
  });

  it('applies stock / category / price-band filters after fusion, to engine items too, failing closed on unknowns', async () => {
    const items = await fuseCandidates({
      query: 'poe switch',
      filters: { in_stock: true, category_ids: ['12'], price_bands: ['100-250'] },
      engine: [
        c('a', 'PoE switch A', { in_stock: true, category_ids: ['12'], price_band: '100-250' }),
        c('b', 'PoE switch B', { in_stock: false, category_ids: ['12'], price_band: '100-250' }),
        c('d', 'PoE switch D (unknown stock)', { category_ids: ['12'], price_band: '100-250' }),
      ],
      dense: [s('e', 'PoE switch E', 0.9, { in_stock: true, category_ids: ['99'], price_band: '100-250' })],
      sparse: [s('f', 'PoE switch F', 3, { in_stock: true, category_ids: ['12'], price_band: '250-500' })],
      limit: 10,
    });
    expect(items.map((i) => i.product_id)).toEqual(['a']);
  });

  it('labels engine items keyword and semantic-only items semantic', async () => {
    const items = await fuseCandidates({
      query: 'quiet office printer',
      filters: {},
      engine: [c('k1', 'Office laser printer')],
      dense: [s('s1', 'Compact quiet printer', 0.8)],
      sparse: [],
      limit: 10,
    });
    expect(Object.fromEntries(items.map((i) => [i.product_id, i.match_type]))).toEqual({ k1: 'keyword', s1: 'semantic' });
  });
});

describe('result contract (plan 12.3)', () => {
  it('builds a schema-valid set with a deterministic id and a content version', () => {
    const items = [
      { product_id: 'p9', match_type: 'identifier' as const, evidence: { matched_identifier: 'gtin14' } },
      { product_id: 'p1', match_type: 'keyword' as const, evidence: {} },
    ];
    const a = buildResultSet('  8TB  NAS ', { in_stock: true }, items, new Date('2026-11-14T12:00:00Z'));
    expect(ResultSet.parse(a)).toEqual(a);
    expect(Object.keys(a).sort()).toEqual(['filters', 'generated_at', 'items', 'query', 'result_set_id', 'version']);
    expect(a.items.map((i) => i.rank)).toEqual([1, 2]);
    expect(a.result_set_id).toBe(resultSetId('8tb nas', { in_stock: true }));
    const b = buildResultSet('8tb nas', { in_stock: true }, [...items].reverse());
    expect(b.result_set_id).toBe(a.result_set_id);
    expect(b.version).not.toBe(a.version);
    expect(() => ResultSet.parse({ ...a, items: [{ ...a.items[0], match_type: 'guess' }] })).toThrow();
  });
});
