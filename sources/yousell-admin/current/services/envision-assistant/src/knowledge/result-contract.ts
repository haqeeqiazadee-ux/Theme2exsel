// Search result contract (plan 12.3): one ranked list shared by the results page and the chat.
// { result_set_id, version, query, filters, items[{product_id, rank, match_type, evidence}], generated_at }
//  - result_set_id is deterministic for (normalised query, filters): the page and the chat that
//    submit the same query reference the same id;
//  - version is a content hash of the ranked items INCLUDING their canonical evidence (match
//    reasons, scores and the source revision of each product): it changes when the catalogue answer
//    or the evidence behind it changes, so a reply can name exactly which version it refers to.
import { createHash } from 'node:crypto';
import { z } from 'zod';

export const MatchType = z.enum(['identifier', 'keyword', 'semantic', 'image']);
export type MatchType = z.infer<typeof MatchType>;

export const SearchFilters = z
  .object({
    category_ids: z.array(z.string().min(1)).max(50).optional(),
    in_stock: z.boolean().optional(),
    price_bands: z.array(z.string().min(1)).max(20).optional(),
  })
  .strict();
export type SearchFilters = z.infer<typeof SearchFilters>;

export const ResultItem = z
  .object({
    product_id: z.string().min(1),
    rank: z.number().int().positive(),
    match_type: MatchType,
    evidence: z.record(z.string(), z.unknown()),
  })
  .strict();
export type ResultItem = z.infer<typeof ResultItem>;

export const ResultSet = z
  .object({
    result_set_id: z.string().regex(/^rs_[0-9a-f]{20}$/),
    version: z.string().regex(/^[0-9a-f]{12}$/),
    query: z.string(),
    filters: SearchFilters,
    items: z.array(ResultItem),
    generated_at: z.string().datetime(),
  })
  .strict();
export type ResultSet = z.infer<typeof ResultSet>;

const sha = (s: string) => createHash('sha256').update(s).digest('hex');

export function normaliseQuery(q: string): string {
  return q.trim().replace(/\s+/g, ' ').toLowerCase();
}

function canonicalFilters(f: SearchFilters): string {
  return JSON.stringify({
    c: [...(f.category_ids ?? [])].sort(),
    s: f.in_stock ?? null,
    p: [...(f.price_bands ?? [])].sort(),
  });
}

/** Key-sorted JSON (recursively), so the same evidence always hashes the same. */
export function canonicalJson(v: unknown): string {
  if (Array.isArray(v)) return `[${v.map(canonicalJson).join(',')}]`;
  if (v && typeof v === 'object') {
    const o = v as Record<string, unknown>;
    return `{${Object.keys(o)
      .filter((k) => o[k] !== undefined)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonicalJson(o[k])}`)
      .join(',')}}`;
  }
  return JSON.stringify(v ?? null);
}

export function resultVersion(items: ReadonlyArray<Pick<ResultItem, 'product_id' | 'match_type' | 'evidence'>>): string {
  return sha(items.map((i) => `${i.product_id}:${i.match_type}:${canonicalJson(i.evidence)}`).join('|')).slice(0, 12);
}

export function resultSetId(query: string, filters: SearchFilters): string {
  return `rs_${sha(`${normaliseQuery(query)}\n${canonicalFilters(filters)}`).slice(0, 20)}`;
}

export function buildResultSet(
  query: string,
  filters: SearchFilters,
  items: ReadonlyArray<Omit<ResultItem, 'rank'>>,
  now: Date = new Date(),
): ResultSet {
  const ranked = items.map((it, i) => ({ ...it, rank: i + 1 }));
  const version = resultVersion(ranked);
  return ResultSet.parse({
    result_set_id: resultSetId(query, filters),
    version,
    query,
    filters,
    items: ranked,
    generated_at: now.toISOString(),
  });
}
