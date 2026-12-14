// Search pipeline behind POST /search and the graph's search route (P1-5):
// engine candidates (WordPress theme engine) + Qdrant dense + sparse -> fusion -> result contract.
// Search never breaks: each leg degrades independently, and if every semantic leg fails the
// result is the plain engine order (plan section 3, step 4). Degraded legs are reported.
// Paid retrieval (Codex R1 finding 6): the Voyage query embedding and a remote rerank pass are
// reserved and settled through the spend reservation (deps.funding). With no funding (Redis absent),
// a refused reservation (ceiling reached) or a store error, the search is ENGINE-ONLY: no embedding,
// no Qdrant leg, no rerank, so no paid call is made. The deterministic embedder is free (tests).
import { deterministicEmbedder, type DenseEmbedder } from '@/lib/ai/rag/embeddings';
import type { RerankScorer } from '@/lib/ai/rag/reranker';
import type { CatalogueClient, CatalogueProduct } from './catalogue-client';
import { worstCaseForEmbed, worstCaseForRerank } from '../spend';
import { fuseCandidates, type Candidate } from './fusion';
import { fundedCall, type RetrievalFunding } from './funding';
import { QUERY_BACKOFF } from './voyage-pacing';
import { extractIdentifiers } from './identifiers';
import { searchByGtin, searchDense, searchSparse, type CollectionSpec, type QdrantContext } from './qdrant';
import { buildResultSet, type ResultSet, type SearchFilters } from './result-contract';
import type { ScoredEvidencePoint } from '@/lib/composite-ai-ipaas/domain-packs/ecommerce/rag/product-evidence-store';

export interface SearchDeps {
  readonly catalogue?: CatalogueClient;
  readonly qdrant?: QdrantContext;
  readonly products: CollectionSpec;
  readonly queryEmbedder?: DenseEmbedder;
  readonly reranker?: RerankScorer;
  /** Spend reservation for paid retrieval; absent -> engine-only search. */
  readonly funding?: RetrievalFunding;
  /** USD per 1M tokens used to size retrieval reservations (config spend.embedPerM / rerankPerM). */
  readonly prices?: { readonly embedPerM: number; readonly rerankPerM: number };
}

export const DEFAULT_RETRIEVAL_PRICES = { embedPerM: 0.06, rerankPerM: 0.05 } as const;

/**
 * E1 (live eval id-gtin-03, id-gtin-05): the theme engine matches the GTIN as the store holds it
 * (EAN-13 "0632983040478"), so a UPC-12 or GTIN-14 typed by a shopper found nothing. Each GTIN in the
 * query is also searched in its EAN-13 form; results are merged, the query's own first.
 */
export async function engineWithGtinVariants(catalogue: CatalogueClient, query: string): Promise<CatalogueProduct[]> {
  const first = await catalogue.search(query, { limit: 100 });
  const typed = new Set(query.split(/[\s,;|]+/).map((t) => t.replace(/[\s-]/g, '')));
  const variants = extractIdentifiers(query)
    .gtins.map((g) => (g.startsWith('0') ? g.slice(1) : g))
    .filter((v) => !typed.has(v));
  const out = [...first];
  for (const v of variants) {
    for (const p of await catalogue.search(v, { limit: 20 })) if (!out.some((o) => o.product_id === p.product_id)) out.push(p);
  }
  return out;
}

export function productText(p: CatalogueProduct): string {
  const specs = p.specs ? Object.entries(p.specs).map(([k, v]) => `${k}: ${v}`).join('; ') : '';
  return [p.title, p.brand, p.sku && `SKU ${p.sku}`, p.mpn && `MPN ${p.mpn}`, p.category_path, p.short_description, specs]
    .filter(Boolean)
    .join('\n');
}

export function fromCatalogue(p: CatalogueProduct): Candidate {
  return {
    product_id: p.product_id,
    text: productText(p),
    gtin14: p.gtin14,
    sku: p.sku,
    mpn: p.mpn,
    category_ids: p.category_ids,
    in_stock: p.in_stock,
    price_band: p.price_band,
    revision: p.updated_at,
  };
}

export function fromEvidence(h: ScoredEvidencePoint): Candidate & { score: number } {
  const m = (h.payload.metadata ?? {}) as Record<string, unknown>;
  return {
    product_id: h.payload.product_id,
    text: h.payload.summary,
    score: h.score,
    gtin14: typeof m.gtin14 === 'string' ? m.gtin14 : undefined,
    sku: typeof m.sku === 'string' ? m.sku : undefined,
    mpn: typeof m.mpn === 'string' ? m.mpn : undefined,
    category_ids: Array.isArray(m.category_ids) ? (m.category_ids as unknown[]).map(String) : undefined,
    in_stock: typeof m.in_stock === 'boolean' ? m.in_stock : undefined,
    price_band: typeof m.price_band === 'string' ? m.price_band : undefined,
    revision: typeof m.updated_at === 'string' ? m.updated_at : undefined,
  };
}

async function leg<T>(name: string, degraded: string[], fn: () => Promise<T>, empty: T): Promise<T> {
  try {
    return await fn();
  } catch {
    degraded.push(name);
    return empty;
  }
}

export async function runSearch(
  deps: SearchDeps,
  query: string,
  filters: SearchFilters,
  limit = 20,
): Promise<{ resultSet: ResultSet; degraded: readonly string[]; texts: ReadonlyMap<string, string> }> {
  const degraded: string[] = [];
  const gtins = extractIdentifiers(query).gtins;
  const engineP = deps.catalogue
    ? leg('engine', degraded, async () => (await engineWithGtinVariants(deps.catalogue!, query)).map(fromCatalogue), [] as Candidate[])
    : Promise.resolve((degraded.push('engine_unconfigured'), [] as Candidate[]));
  const prices = deps.prices ?? DEFAULT_RETRIEVAL_PRICES;
  let unfunded = false;
  const semanticP = (async () => {
    if (!deps.qdrant || !deps.queryEmbedder) {
      degraded.push('semantic_unconfigured');
      return { dense: [], sparse: [] };
    }
    const embedder = deps.queryEmbedder;
    // Reserved for every attempt the query embedder may make (Codex C1 R1 #5).
    const cost = embedder.name === deterministicEmbedder.name ? 0 : worstCaseForEmbed(prices.embedPerM, query) * QUERY_BACKOFF.maxAttempts;
    let vec: number[] | null = null;
    try {
      const r = await fundedCall(deps.funding, cost, () => embedder.embed(query));
      if (!r.funded) {
        unfunded = true;
        degraded.push('semantic_unfunded'); // engine-only: no paid call, no Qdrant leg
        return { dense: [], sparse: [] };
      }
      vec = r.value;
    } catch {
      degraded.push('embed');
    }
    const v = vec;
    const [dense, sparse] = await Promise.all([
      v ? leg('dense', degraded, () => searchDense(deps.qdrant!, deps.products, v, filters, 50), []) : Promise.resolve([]),
      leg('sparse', degraded, () => searchSparse(deps.qdrant!, deps.products, query, filters, 50), []),
    ]);
    return { dense: dense.map(fromEvidence), sparse: sparse.map(fromEvidence) };
  })();
  // Exact GTIN lookup in the product index (payload filter, no embedding, no cost): an ingested
  // product is found by its envision_gtin14 whatever form the shopper typed (E1 id-gtin-03/05).
  const gtinP = deps.qdrant && gtins.length ? leg('gtin_lookup', degraded, () => searchByGtin(deps.qdrant!, deps.products, gtins), []) : Promise.resolve([]);
  const [engine, semantic, byGtin] = await Promise.all([engineP, semanticP, gtinP]);
  const items = await fuseCandidates({
    query,
    filters,
    engine,
    dense: semantic.dense,
    sparse: [...byGtin.map(fromEvidence), ...semantic.sparse],
    limit,
    // Engine-only (unfunded) search never reranks remotely.
    reranker: unfunded ? undefined : deps.reranker,
    fundRerank: (docs, fn) => fundedCall(deps.funding, worstCaseForRerank(prices.rerankPerM, query, docs), fn),
    onDegraded: (l) => degraded.push(l),
  });
  const texts = new Map<string, string>();
  for (const c of [...semantic.dense, ...semantic.sparse, ...engine]) texts.set(c.product_id, c.text);
  return { resultSet: buildResultSet(query, filters, items), degraded, texts };
}
