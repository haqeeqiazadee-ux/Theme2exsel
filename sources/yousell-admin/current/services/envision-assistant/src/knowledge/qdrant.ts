// The three Envision Qdrant collections, served through yousell's EXISTING product-evidence-store
// (src/lib/composite-ai-ipaas/domain-packs/ecommerce/rag/product-evidence-store.ts, unedited).
//
// That store is dense-only with one unnamed vector and filters on tenant/product/kind/source. The
// store exposes `fetchFn` in its config, so this file extends it THROUGH THAT OPTION instead of
// editing it: an augmenting fetch rewrites the store's own requests to
//   - create the collection with a named dense vector ("dense") plus a configured sparse vector
//     ("bm25", IDF modifier) - plan 12.9 "configured, not left at the default";
//   - upsert {dense, bm25} vectors per point (sparse values from yousell embeddings.bm25Sparse);
//   - query the dense vector by name, or the sparse vector, with extra `must` filters
//     (category, stock flag, price band) appended to the store's tenant filter.
// The store keeps doing validation, tenant isolation, ids, timeouts and error mapping.
// Reconciliation (Codex R1 finding 9) also goes through the store: its scroll mode lists the tenant's
// points outside the current ingest generation (a `must_not` added by the same fetch wrapper) and its
// deleteProductEvidencePoints() removes them by id. The store has no filter delete, so the service
// wraps scroll + delete-by-id instead of editing it.
import { createHash } from 'node:crypto';
import {
  deleteProductEvidencePoints,
  ensureProductEvidenceCollection,
  ingestProductEvidence,
  searchProductEvidence,
  type EvidencePoint,
  type ProductEvidenceStoreConfig,
  type ScoredEvidencePoint,
} from '@/lib/composite-ai-ipaas/domain-packs/ecommerce/rag/product-evidence-store';
import { bm25Sparse, type SparseVector } from '@/lib/ai/rag/embeddings';

export const DENSE_NAME = 'dense';
/** Payload field holding the ingest generation a point was last written by. */
export const GENERATION_FIELD = 'metadata.ingest_generation';
export const SPARSE_NAME = 'bm25';

export type CollectionName = 'envision_products' | 'envision_policies' | 'envision_product_images';

export interface CollectionSpec {
  readonly name: CollectionName;
  readonly dim: number;
  readonly sparse: boolean;
  /** Extra payload indexes beyond the store's tenant/client/product/source/kind. */
  readonly indexes: ReadonlyArray<{ field: string; schema: 'keyword' | 'bool' | 'integer' | 'datetime' }>;
}

export function collectionSpecs(textDim: number, imageDim: number): Record<CollectionName, CollectionSpec> {
  return {
    envision_products: {
      name: 'envision_products',
      dim: textDim,
      sparse: true,
      indexes: [
        { field: 'metadata.gtin14', schema: 'keyword' },
        { field: 'metadata.category_ids', schema: 'keyword' },
        { field: 'metadata.in_stock', schema: 'bool' },
        { field: 'metadata.price_band', schema: 'keyword' },
        { field: 'metadata.brand', schema: 'keyword' },
        { field: GENERATION_FIELD, schema: 'keyword' },
      ],
    },
    envision_policies: {
      name: 'envision_policies',
      dim: textDim,
      sparse: true,
      indexes: [
        { field: 'url', schema: 'keyword' },
        { field: GENERATION_FIELD, schema: 'keyword' },
      ],
    },
    // P1 image index (card C1 section 4): one point per product image, voyage-multimodal-3 vectors.
    envision_product_images: {
      name: 'envision_product_images',
      dim: imageDim,
      sparse: false,
      indexes: [
        { field: 'metadata.gtin14', schema: 'keyword' },
        { field: GENERATION_FIELD, schema: 'keyword' },
      ],
    },
  };
}

/** Deterministic point id (UUID-shaped sha256) so re-ingesting the same key upserts in place. */
export function pointId(key: string): string {
  const h = createHash('sha256').update(key).digest('hex');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-5${h.slice(13, 16)}-a${h.slice(17, 20)}-${h.slice(20, 32)}`;
}

/**
 * yousell bm25Sparse() hashes tokens into 2^20 buckets and can emit the SAME index twice when two
 * tokens collide (live finding 2026-11-14: the returns-policy chunk had 134 indices, 133 unique).
 * Qdrant rejects a sparse vector with duplicate indices, failing the whole upsert batch. The
 * collisions are merged here (values summed, indices ascending); upstream defect in BACKLOG.md.
 */
export function mergeSparse(v: SparseVector): SparseVector {
  const acc = new Map<number, number>();
  v.indices.forEach((ix, i) => acc.set(ix, (acc.get(ix) ?? 0) + v.values[i]));
  const indices = [...acc.keys()].sort((a, b) => a - b);
  return { indices, values: indices.map((ix) => acc.get(ix)!) };
}

export function sparseFor(text: string): SparseVector {
  return mergeSparse(bm25Sparse(text));
}

export interface Augmentation {
  readonly sparse: boolean;
  /** point id -> sparse vector, consulted on upsert */
  readonly sparseById?: ReadonlyMap<string, SparseVector>;
  /** When set, a /points/query is sent against the sparse vector instead of the dense one. */
  readonly sparseQuery?: SparseVector;
  /** Extra Qdrant `must` conditions appended to the store's own filter. */
  readonly extraMust?: ReadonlyArray<Record<string, unknown>>;
  /** Extra Qdrant `must_not` conditions (reconciliation scroll). */
  readonly extraMustNot?: ReadonlyArray<Record<string, unknown>>;
}

type Json = Record<string, unknown>;

function rewriteBody(path: string, method: string, body: Json, aug: Augmentation): Json {
  const isCreate = method === 'PUT' && /\/collections\/[^/]+$/.test(path) && 'vectors' in body;
  if (isCreate) {
    return {
      vectors: { [DENSE_NAME]: body.vectors },
      ...(aug.sparse ? { sparse_vectors: { [SPARSE_NAME]: { modifier: 'idf' } } } : {}),
    };
  }
  if (method === 'PUT' && path.endsWith('/points') && Array.isArray(body.points)) {
    return {
      ...body,
      points: (body.points as Json[]).map((p) => {
        const sparse = aug.sparse ? aug.sparseById?.get(String(p.id)) : undefined;
        return { ...p, vector: { [DENSE_NAME]: p.vector, ...(sparse && sparse.indices.length ? { [SPARSE_NAME]: sparse } : {}) } };
      }),
    };
  }
  if (method === 'POST' && (path.endsWith('/points/query') || path.endsWith('/points/scroll'))) {
    const filter = (body.filter ?? { must: [] }) as { must?: Json[]; must_not?: Json[] };
    const mustNot = [...(filter.must_not ?? []), ...(aug.extraMustNot ?? [])];
    const out: Json = {
      ...body,
      filter: { ...filter, must: [...(filter.must ?? []), ...(aug.extraMust ?? [])], ...(mustNot.length ? { must_not: mustNot } : {}) },
    };
    if (path.endsWith('/points/query')) {
      if (aug.sparseQuery) return { ...out, query: aug.sparseQuery, using: SPARSE_NAME };
      return { ...out, using: DENSE_NAME };
    }
    return out;
  }
  return body;
}

/** Wraps a fetch so the store's own Qdrant requests carry the augmentation. */
export function augmentingFetch(base: typeof fetch, aug: Augmentation): typeof fetch {
  return (async (input: Parameters<typeof fetch>[0], init?: RequestInit) => {
    const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url);
    const method = (init?.method ?? 'GET').toUpperCase();
    if (!init?.body || typeof init.body !== 'string') return base(input, init);
    const rewritten = rewriteBody(url.pathname, method, JSON.parse(init.body) as Json, aug);
    return base(input, { ...init, body: JSON.stringify(rewritten) });
  }) as typeof fetch;
}

export interface QdrantContext {
  readonly url: string;
  readonly apiKey: string;
  readonly tenantId: string;
  readonly fetchFn?: typeof fetch;
}

function storeConfig(ctx: QdrantContext, spec: CollectionSpec, aug: Augmentation): ProductEvidenceStoreConfig {
  return {
    qdrantUrl: ctx.url,
    qdrantApiKey: ctx.apiKey,
    collection: spec.name,
    vectorSize: spec.dim,
    distance: 'Cosine',
    fetchFn: augmentingFetch(ctx.fetchFn ?? globalThis.fetch, aug),
  };
}

export async function ensureCollection(ctx: QdrantContext, spec: CollectionSpec): Promise<{ created: boolean }> {
  // The shared store intentionally maps fetch failures to ProductEvidenceStoreError. Retain the
  // original request error here so timeout/network provenance survives the store's stable
  // qdrant_unreachable/payload_index_failed code without changing the shared module.
  let requestCause: unknown;
  const baseFetch = ctx.fetchFn ?? globalThis.fetch;
  const preservingFetch = (async (input: Parameters<typeof fetch>[0], init?: RequestInit) => {
    try {
      return await baseFetch(input, init);
    } catch (err) {
      requestCause = err;
      throw err;
    }
  }) as typeof fetch;
  let r: Awaited<ReturnType<typeof ensureProductEvidenceCollection>>;
  try {
    r = await ensureProductEvidenceCollection(storeConfig({ ...ctx, fetchFn: preservingFetch }, spec, { sparse: spec.sparse }));
  } catch (err) {
    if (requestCause !== undefined && err instanceof Error && (err as Error & { cause?: unknown }).cause === undefined) {
      Object.defineProperty(err, 'cause', { value: requestCause, configurable: true });
    }
    throw err;
  }
  const f = ctx.fetchFn ?? globalThis.fetch;
  const url = `${ctx.url.replace(/\/$/, '')}/collections/${encodeURIComponent(spec.name)}/index?wait=true`;
  for (const idx of spec.indexes) {
    const res = await f(url, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'Api-Key': ctx.apiKey },
      body: JSON.stringify({ field_name: idx.field, field_schema: idx.schema }),
      signal: AbortSignal.timeout(15_000),
    });
    if (!res.ok && res.status !== 409) throw new Error(`qdrant payload index ${spec.name}.${idx.field} -> ${res.status}`);
  }
  return { created: r.created };
}

export interface KnowledgePoint {
  readonly key: string;
  readonly productId: string;
  readonly kind: 'description' | 'other';
  readonly source: string;
  readonly text: string;
  readonly url?: string;
  readonly observedAt?: string;
  readonly dense: readonly number[];
  readonly metadata: Readonly<Record<string, unknown>>;
  /** Text the sparse (BM25) vector is built from, when it differs from the stored text (E1). */
  readonly sparseText?: string;
}

export async function upsertPoints(ctx: QdrantContext, spec: CollectionSpec, points: readonly KnowledgePoint[]): Promise<number> {
  // One point per id within a batch, the LAST one winning (repeated boilerplate can map two drafts
  // to the same key; a batch with duplicate ids must not depend on Qdrant's handling of them).
  const byKey = new Map<string, KnowledgePoint>();
  for (const p of points) {
    byKey.delete(p.key);
    byKey.set(p.key, p);
  }
  const sparseById = new Map<string, SparseVector>();
  const evidence: EvidencePoint[] = [...byKey.values()].map((p) => {
    const id = pointId(`${spec.name}:${p.key}`);
    if (spec.sparse) sparseById.set(id, sparseFor(p.sparseText ?? p.text));
    return {
      id,
      vector: p.dense,
      payload: {
        tenant_id: ctx.tenantId,
        client_id: ctx.tenantId,
        product_id: p.productId,
        source: p.source,
        kind: p.kind,
        summary: p.text,
        ...(p.url ? { url: p.url } : {}),
        ...(p.observedAt ? { observed_at: p.observedAt } : {}),
        metadata: p.metadata,
      },
    };
  });
  const r = await ingestProductEvidence(evidence, storeConfig(ctx, spec, { sparse: spec.sparse, sparseById }));
  return r.count;
}

/** Scroll page size and round cap for reconciliation (256 x 2000 = 512k points, far above the catalogue). */
const RECONCILE_PAGE = 256;
const RECONCILE_MAX_ROUNDS = 2000;

/**
 * Deletes every point of this tenant in the collection that was NOT written by `generation`
 * (superseded policy chunks, withdrawn products, and legacy points without a generation tag).
 * Call only after a successful full ingest run. Deleted points leave the scroll, so each round
 * re-reads the first page until none remain.
 */
export async function deleteOtherGenerations(
  ctx: QdrantContext,
  spec: CollectionSpec,
  generation: string,
  fence?: () => Promise<void>,
  retry: <T>(operation: () => Promise<T>) => Promise<T> = (operation) => operation(),
): Promise<number> {
  if (!generation) throw new Error('reconcile: generation is required');
  const notCurrent = [{ key: GENERATION_FIELD, match: { value: generation } }];
  let deleted = 0;
  for (let round = 0; round < RECONCILE_MAX_ROUNDS; round++) {
    const stale = await retry(() => searchProductEvidence(
      { tenantId: ctx.tenantId, limit: RECONCILE_PAGE },
      storeConfig(ctx, spec, { sparse: spec.sparse, extraMustNot: notCurrent }),
    ));
    if (stale.length === 0) return deleted;
    const r = await retry(async () => {
      await fence?.(); // owner check is inside the retry: a lost lease can never retry a delete
      return deleteProductEvidencePoints(
        stale.map((p) => p.id),
        storeConfig(ctx, spec, { sparse: spec.sparse }),
      );
    });
    deleted += r.count;
  }
  throw new Error('reconcile_incomplete');
}

export interface KnowledgeFilters {
  readonly category_ids?: readonly string[];
  readonly in_stock?: boolean;
  readonly price_bands?: readonly string[];
}

export function filtersToMust(f: KnowledgeFilters): Array<Record<string, unknown>> {
  const must: Array<Record<string, unknown>> = [];
  if (f.category_ids?.length) must.push({ key: 'metadata.category_ids', match: { any: f.category_ids.map(String) } });
  if (f.in_stock !== undefined) must.push({ key: 'metadata.in_stock', match: { value: f.in_stock } });
  if (f.price_bands?.length) must.push({ key: 'metadata.price_band', match: { any: f.price_bands } });
  return must;
}

export async function searchDense(
  ctx: QdrantContext,
  spec: CollectionSpec,
  queryVector: readonly number[],
  filters: KnowledgeFilters,
  limit: number,
): Promise<readonly ScoredEvidencePoint[]> {
  return searchProductEvidence(
    { tenantId: ctx.tenantId, queryVector, limit },
    storeConfig(ctx, spec, { sparse: spec.sparse, extraMust: filtersToMust(filters) }),
  );
}

/** Exact GTIN-14 lookup: the store's scroll mode with a payload filter on metadata.gtin14 (indexed). */
export async function searchByGtin(ctx: QdrantContext, spec: CollectionSpec, gtin14s: readonly string[]): Promise<readonly ScoredEvidencePoint[]> {
  if (gtin14s.length === 0) return [];
  const hits = await searchProductEvidence(
    { tenantId: ctx.tenantId, limit: 20 },
    storeConfig(ctx, spec, { sparse: spec.sparse, extraMust: [{ key: 'metadata.gtin14', match: { any: [...gtin14s] } }] }),
  );
  return hits.map((h) => ({ ...h, score: h.score ?? 1 }));
}

/** Sparse (BM25) query through the same store call: the placeholder dense vector is replaced. */
export async function searchSparse(
  ctx: QdrantContext,
  spec: CollectionSpec,
  queryText: string,
  filters: KnowledgeFilters,
  limit: number,
): Promise<readonly ScoredEvidencePoint[]> {
  if (!spec.sparse) return [];
  const sparseQuery = sparseFor(queryText);
  if (sparseQuery.indices.length === 0) return [];
  const placeholder = new Array<number>(spec.dim).fill(0);
  return searchProductEvidence(
    { tenantId: ctx.tenantId, queryVector: placeholder, limit },
    storeConfig(ctx, spec, { sparse: true, sparseQuery, extraMust: filtersToMust(filters) }),
  );
}

/** What get_product returns: catalogue identity fields from the product point's payload. */
export interface ProductRef {
  readonly product_id: string;
  readonly title?: string;
  readonly gtin14?: string;
  readonly global_unique_id?: string;
  readonly brand?: string;
  readonly mpn?: string;
  readonly sku?: string;
  readonly url?: string;
}

const optStr = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() ? v : undefined);

/**
 * get_product: the product's point in envision_products, read through the store's scroll mode with
 * its own productId filter (tenant filter enforced by the store). Identity fields only; never used
 * for price or stock (plan 12.5: those come only from live facts).
 */
export async function getProduct(ctx: QdrantContext, spec: CollectionSpec, productId: string): Promise<ProductRef | null> {
  const hits = await searchProductEvidence({ tenantId: ctx.tenantId, productId, limit: 1 }, storeConfig(ctx, spec, { sparse: spec.sparse }));
  const h = hits[0];
  if (!h) return null;
  const m = (h.payload.metadata ?? {}) as Record<string, unknown>;
  return {
    product_id: h.payload.product_id,
    title: optStr(m.title),
    gtin14: optStr(m.gtin14),
    global_unique_id: optStr(m.global_unique_id),
    brand: optStr(m.brand),
    mpn: optStr(m.mpn),
    sku: optStr(m.sku),
    url: optStr(h.payload.url),
  };
}
