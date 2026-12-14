// Fusion of theme-engine candidates with Qdrant dense + sparse hits under the plan section 3 rules:
//  1. an exact identifier / GTIN match always stays at the top (match_type 'identifier');
//  2. numbers with units are exact ("8TB" never matches 18TB): a candidate that does not state the
//     queried number is dropped, not demoted. This applies to identifier (pinned) matches too:
//     "WD80EFAX 18TB" never returns the WD80EFAX 8TB product;
//  3. stock, category and price-band filters are applied AFTER fusion, to every candidate (engine
//     ones included), and are never weakened: a candidate with an unknown value is dropped.
// The fusion itself is yousell's rrfFuse() (src/lib/ai/rag/hybrid.ts), applied twice: dense+sparse
// into one semantic list, then semantic+engine. An optional yousell rerank() pass reorders only the
// non-identifier items (onError 'keep': a reranker outage never breaks search). A remote reranker
// is a paid call: it runs only inside a spend reservation (input.fundRerank); unfunded -> no rerank.
import { rrfFuse, type SearchHit } from '@/lib/ai/rag/hybrid';
import { rerank, type RerankScorer } from '@/lib/ai/rag/reranker';
import { alnum, extractIdentifiers, extractNumbers, mentionsNumber } from './identifiers';
import type { Funded } from './funding';
import type { MatchType, ResultItem, SearchFilters } from './result-contract';

export interface Candidate {
  readonly product_id: string;
  readonly text: string;
  readonly gtin14?: string;
  readonly sku?: string;
  readonly mpn?: string;
  readonly category_ids?: readonly string[];
  readonly in_stock?: boolean;
  readonly price_band?: string;
  /** Source revision (catalogue updated_at), carried into evidence so the result version tracks it. */
  readonly revision?: string;
}

export interface FusionInput {
  readonly query: string;
  readonly filters: SearchFilters;
  /** Theme engine order (theme2exsel_search_run), best first. */
  readonly engine: readonly Candidate[];
  /** Qdrant dense hits, best first. */
  readonly dense: readonly (Candidate & { score: number })[];
  /** Qdrant sparse (BM25) hits, best first. */
  readonly sparse: readonly (Candidate & { score: number })[];
  readonly limit: number;
  readonly reranker?: RerankScorer;
  /** Wraps the rerank pass in a spend reservation (docs = the texts the reranker will read). */
  readonly fundRerank?: <T>(docs: readonly string[], fn: () => Promise<T>) => Promise<Funded<T>>;
  /** Told about a degraded leg (e.g. 'rerank_unfunded'). */
  readonly onDegraded?: (leg: string) => void;
}

/** yousell rerank() reads at most this many candidates (reranker.ts maxCandidates default). */
const RERANK_MAX_CANDIDATES = 50;

type Meta = { readonly c: Candidate };

function mergeInfo(a: Candidate | undefined, b: Candidate): Candidate {
  if (!a) return b;
  return {
    product_id: a.product_id,
    text: a.text.length >= b.text.length ? a.text : b.text,
    gtin14: a.gtin14 ?? b.gtin14,
    sku: a.sku ?? b.sku,
    mpn: a.mpn ?? b.mpn,
    category_ids: a.category_ids ?? b.category_ids,
    in_stock: a.in_stock ?? b.in_stock,
    price_band: a.price_band ?? b.price_band,
    revision: a.revision ?? b.revision,
  };
}

function hits(list: readonly (Candidate & { score?: number })[], info: Map<string, Candidate>): SearchHit<Meta>[] {
  return list.map((c, i) => ({ id: c.product_id, text: c.text, score: c.score ?? list.length - i, metadata: { c: info.get(c.product_id) ?? c } }));
}

export function passesFilters(c: Candidate, f: SearchFilters): boolean {
  if (f.in_stock !== undefined && c.in_stock !== f.in_stock) return false;
  if (f.category_ids?.length && !(c.category_ids ?? []).some((id) => f.category_ids!.includes(String(id)))) return false;
  if (f.price_bands?.length && (!c.price_band || !f.price_bands.includes(c.price_band))) return false;
  return true;
}

export interface FusedItem extends Omit<ResultItem, 'rank'> {}

export async function fuseCandidates(input: FusionInput): Promise<FusedItem[]> {
  const ids = extractIdentifiers(input.query);
  const numbers = extractNumbers(input.query);
  const info = new Map<string, Candidate>();
  for (const c of [...input.engine, ...input.dense, ...input.sparse]) info.set(c.product_id, mergeInfo(info.get(c.product_id), c));

  const engineRank = new Map(input.engine.map((c, i) => [c.product_id, i + 1]));
  const isIdentifier = (c: Candidate) =>
    (c.gtin14 !== undefined && ids.gtins.includes(c.gtin14)) ||
    (c.sku !== undefined && ids.codes.includes(alnum(c.sku))) ||
    (c.mpn !== undefined && ids.codes.includes(alnum(c.mpn)));

  const statesNumbers = (id: string) => numbers.every((n) => mentionsNumber(info.get(id)!.text, n));

  // 1. identifier matches first, in engine order, then any semantic-only exact match. An identifier
  //    match that contradicts a queried number is not pinned and not kept anywhere (rule 2).
  const pinned: Candidate[] = [];
  const identifierIds = new Set<string>();
  for (const c of [...input.engine, ...input.dense, ...input.sparse]) {
    const full = info.get(c.product_id)!;
    if (!isIdentifier(full)) continue;
    identifierIds.add(full.product_id);
    if (statesNumbers(full.product_id) && !pinned.some((p) => p.product_id === full.product_id)) pinned.push(full);
  }

  // 2. RRF: dense + sparse -> semantic; semantic + engine -> fused.
  const semantic = rrfFuse<Meta>(hits(input.dense, info), hits(input.sparse, info), { topK: 200 });
  const fused = rrfFuse<Meta>(semantic, hits(input.engine, info), { topK: 200, denseWeight: 0.4, sparseWeight: 0.6 })
    .filter((h) => !identifierIds.has(h.id))
    .filter((h) => statesNumbers(h.id));

  // 3. hard filters after fusion, for every item (pinned ones too).
  const keptPinned = pinned.filter((c) => passesFilters(c, input.filters));
  let rest = fused.filter((h) => passesFilters(info.get(h.id)!, input.filters));

  if (input.reranker && rest.length > 1) {
    const scorer = input.reranker;
    const current = rest;
    const run = async () =>
      (await rerank(input.query, current, scorer, { topK: current.length, maxCandidates: RERANK_MAX_CANDIDATES, onError: 'keep' })) as SearchHit<Meta>[];
    const docs = current.slice(0, RERANK_MAX_CANDIDATES).map((h) => h.text);
    const r: Funded<SearchHit<Meta>[]> = input.fundRerank ? await input.fundRerank(docs, run) : { funded: true, value: await run() };
    if (r.funded) rest = r.value;
    else input.onDegraded?.('rerank_unfunded');
  }

  const out: FusedItem[] = keptPinned.map((c) => ({
    product_id: c.product_id,
    match_type: 'identifier' as MatchType,
    evidence: {
      matched_identifier: c.gtin14 && ids.gtins.includes(c.gtin14) ? 'gtin14' : 'sku_or_mpn',
      engine_rank: engineRank.get(c.product_id) ?? null,
      ...(numbers.length ? { exact_numbers: numbers.map((n) => n.raw) } : {}),
      ...(c.revision ? { source_revision: c.revision } : {}),
    },
  }));
  for (const h of rest) {
    const fromEngine = engineRank.has(h.id);
    out.push({
      product_id: h.id,
      match_type: fromEngine ? 'keyword' : 'semantic',
      evidence: {
        engine_rank: engineRank.get(h.id) ?? null,
        fusion_score: Number((h.components?.fusionScore ?? h.score).toFixed(6)),
        ...(h.components?.rerankScore !== undefined ? { rerank_score: h.components.rerankScore, rerank_model: h.components.rerankModel } : {}),
        ...(numbers.length ? { exact_numbers: numbers.map((n) => n.raw) } : {}),
        ...(info.get(h.id)!.revision ? { source_revision: info.get(h.id)!.revision } : {}),
      },
    });
  }
  return out.slice(0, input.limit);
}
