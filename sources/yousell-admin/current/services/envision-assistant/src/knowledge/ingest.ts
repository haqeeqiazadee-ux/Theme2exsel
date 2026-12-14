// Ingestion for POST /internal/ingest (the nightly job, P1-4/P1-6): catalogue export pages and
// policy pages into Qdrant through the reused product-evidence-store. Embeddings come from the
// pinned Voyage embedder; yousell's embedBatch() uses Voyage's native batching.
//
// Generation-based reconciliation (Codex R1 finding 9): every run tags its points with a fresh
// `ingest_generation`. Only after a SUCCESSFUL FULL run (every export page read, at least one point
// written) are the tenant's points of older generations deleted - superseded policy chunks (their
// ids carry a content hash, so an edit makes new points) and products withdrawn from the export.
// A partial run (max_pages cap) or an empty run never deletes anything. A policies run treats the
// pages it is given as the complete policy set; pass reconcile:false for a single-page refresh.
import { randomUUID } from 'node:crypto';
import { embedBatch, type DenseEmbedder } from '@/lib/ai/rag/embeddings';
import type { CatalogueClient } from './catalogue-client';
import { chunkPolicyPage, policySparseText } from './chunker';
import { deleteOtherGenerations, ensureCollection, upsertPoints, type CollectionSpec, type KnowledgePoint, type QdrantContext } from './qdrant';
import type { IngestGuard } from './ingest-lease';
import { withIngestRetry, type IngestAttempts, type IngestRetryOptions } from './ingest-retry';
import type { ImageEmbedder } from './multimodal-embedder';
import { productText } from './search';

const BATCH = 64;

export interface IngestReceipt {
  readonly collection: string;
  readonly points: number;
  readonly pages?: number;
  readonly embed_model: string;
  readonly embed_dim: number;
  readonly started_at: string;
  readonly finished_at: string;
  readonly generation: string;
  /** Older-generation points deleted after this run (0 when reconciliation was skipped). */
  readonly deleted: number;
  readonly reconciled: boolean;
  readonly reconcile_skipped?: 'partial_run' | 'empty_run' | 'disabled';
  /** Number of attempts made across requests in each load stage (including first attempts). */
  readonly attempts: IngestAttempts;
}

export type { IngestRetryOptions } from './ingest-retry';

export function newGeneration(now = Date.now()): string {
  return `g${now.toString(36)}-${randomUUID().slice(0, 8)}`;
}

async function reconcile(
  ctx: QdrantContext,
  spec: CollectionSpec,
  generation: string,
  skip: IngestReceipt['reconcile_skipped'],
  guard?: IngestGuard,
  attempts: IngestAttempts = {},
  retry: IngestRetryOptions = {},
): Promise<Pick<IngestReceipt, 'deleted' | 'reconciled' | 'reconcile_skipped'>> {
  if (skip) return { deleted: 0, reconciled: false, reconcile_skipped: skip };
  // Codex C1 R1 #1: never reconcile (delete other generations) without owning the ingest lease.
  await guard?.assertOwner();
  return {
    deleted: await deleteOtherGenerations(
      ctx,
      spec,
      generation,
      guard ? () => guard.assertOwner() : undefined,
      (operation) => withIngestRetry('reconcile', operation, attempts, retry),
    ),
    reconciled: true,
  };
}

async function embedAndUpsert(
  ctx: QdrantContext,
  spec: CollectionSpec,
  embedder: DenseEmbedder,
  drafts: ReadonlyArray<Omit<KnowledgePoint, 'dense'>>,
  guard?: IngestGuard,
  attempts: IngestAttempts = {},
  retry: IngestRetryOptions = {},
): Promise<number> {
  let total = 0;
  for (let i = 0; i < drafts.length; i += BATCH) {
    const slice = drafts.slice(i, i + BATCH);
    const vectors = await withIngestRetry('embed', () => embedBatch(embedder, slice.map((d) => d.text)), attempts, retry);
    // Point ids are deterministic, so retrying this upsert is idempotent. The owner check is inside
    // the retry callback so a lease lost after the first attempt fences every later attempt.
    total += await withIngestRetry('upsert', async () => {
      await guard?.assertOwner();
      return upsertPoints(ctx, spec, slice.map((d, j) => ({ ...d, dense: vectors[j] })));
    }, attempts, retry);
  }
  return total;
}

export async function ingestCatalogue(opts: {
  ctx: QdrantContext;
  spec: CollectionSpec;
  catalogue: CatalogueClient;
  embedder: DenseEmbedder;
  embedModel: string;
  perPage?: number;
  maxPages?: number;
  reconcile?: boolean;
  generation?: string;
  guard?: IngestGuard;
  retry?: IngestRetryOptions;
}): Promise<IngestReceipt> {
  const started = new Date().toISOString();
  const generation = opts.generation ?? newGeneration();
  const attempts: IngestAttempts = {};
  await withIngestRetry('ensure_collection', () => ensureCollection(opts.ctx, opts.spec), attempts, opts.retry);
  let page = 1;
  let points = 0;
  let complete = false;
  for (;;) {
    const { items, hasMore } = await withIngestRetry(
      'export_page',
      () => opts.catalogue.exportPage(page, opts.perPage ?? 100),
      attempts,
      opts.retry,
      page,
    );
    const drafts = items.map((p) => ({
      key: `product:${p.product_id}`,
      productId: p.product_id,
      kind: 'description' as const,
      source: 'wp-catalogue-export',
      text: productText(p),
      url: p.url,
      observedAt: p.updated_at,
      metadata: {
        title: p.title,
        gtin14: p.gtin14,
        global_unique_id: p.global_unique_id,
        sku: p.sku,
        mpn: p.mpn,
        brand: p.brand,
        category_ids: p.category_ids,
        in_stock: p.in_stock,
        price_band: p.price_band,
        price_currency: p.price_currency,
        category_path: p.category_path,
        updated_at: p.updated_at,
        embed_model: opts.embedModel,
        embed_dim: opts.spec.dim,
        ingest_generation: generation,
      },
    }));
    points += await embedAndUpsert(opts.ctx, opts.spec, opts.embedder, drafts, opts.guard, attempts, opts.retry);
    if (!hasMore) {
      complete = true;
      break;
    }
    if (page >= (opts.maxPages ?? 1000)) break;
    page++;
  }
  const skip = opts.reconcile === false ? 'disabled' : !complete ? 'partial_run' : points === 0 ? 'empty_run' : undefined;
  const rec = await reconcile(opts.ctx, opts.spec, generation, skip, opts.guard, attempts, opts.retry);
  return {
    collection: opts.spec.name,
    points,
    pages: page,
    embed_model: opts.embedModel,
    embed_dim: opts.spec.dim,
    started_at: started,
    finished_at: new Date().toISOString(),
    generation,
    attempts,
    ...rec,
  };
}

export interface PolicyPageInput {
  readonly url: string;
  readonly title: string;
  readonly text: string;
  readonly updated_at: string;
}

export async function ingestPolicies(opts: {
  ctx: QdrantContext;
  spec: CollectionSpec;
  pages: readonly PolicyPageInput[];
  embedder: DenseEmbedder;
  embedModel: string;
  reconcile?: boolean;
  generation?: string;
  guard?: IngestGuard;
  retry?: IngestRetryOptions;
}): Promise<IngestReceipt> {
  const started = new Date().toISOString();
  const generation = opts.generation ?? newGeneration();
  const attempts: IngestAttempts = {};
  await withIngestRetry('ensure_collection', () => ensureCollection(opts.ctx, opts.spec), attempts, opts.retry);
  const drafts = opts.pages.flatMap((page) =>
    chunkPolicyPage({ url: page.url, title: page.title, text: page.text, updatedAt: page.updated_at }).map((c) => ({
      key: `policy:${c.id}`,
      productId: `policy:${new URL(page.url).pathname}`,
      kind: 'other' as const,
      source: 'policy-page',
      text: c.text,
      sparseText: policySparseText(page.title, c.heading, c.text),
      url: c.url,
      observedAt: c.updatedAt,
      metadata: { heading: c.heading, chunk_index: c.index, updated_at: c.updatedAt, embed_model: opts.embedModel, embed_dim: opts.spec.dim, ingest_generation: generation },
    })),
  );
  const points = await embedAndUpsert(opts.ctx, opts.spec, opts.embedder, drafts, opts.guard, attempts, opts.retry);
  const skip = opts.reconcile === false ? 'disabled' : points === 0 ? 'empty_run' : undefined;
  const rec = await reconcile(opts.ctx, opts.spec, generation, skip, opts.guard, attempts, opts.retry);
  return {
    collection: opts.spec.name,
    points,
    embed_model: opts.embedModel,
    embed_dim: opts.spec.dim,
    started_at: started,
    finished_at: new Date().toISOString(),
    generation,
    attempts,
    ...rec,
  };
}

/** Images per product sent to the image index (the export lists the gallery, main image first). */
export const IMAGES_PER_PRODUCT = 1;
const IMAGE_BATCH = 16;

/**
 * P1 image index (card C1 section 4): every product image of the catalogue export into
 * envision_product_images through the same store path as products (upsertPoints over the reused
 * product-evidence-store), embedded by voyage-multimodal-3 from its https URL (Voyage fetches the
 * image; this service never downloads it). Same generation reconciliation as ingestCatalogue.
 */
export async function ingestImages(opts: {
  ctx: QdrantContext;
  spec: CollectionSpec;
  catalogue: CatalogueClient;
  embedder: ImageEmbedder;
  embedModel: string;
  /** Images per product (ENVISION_IMAGES_PER_PRODUCT, default 1: main image). */
  imagesPerProduct?: number;
  perPage?: number;
  maxPages?: number;
  reconcile?: boolean;
  generation?: string;
  guard?: IngestGuard;
  retry?: IngestRetryOptions;
}): Promise<IngestReceipt> {
  const started = new Date().toISOString();
  const generation = opts.generation ?? newGeneration();
  const attempts: IngestAttempts = {};
  await withIngestRetry('ensure_collection', () => ensureCollection(opts.ctx, opts.spec), attempts, opts.retry);
  let page = 1;
  let points = 0;
  let complete = false;
  for (;;) {
    const { items, hasMore } = await withIngestRetry(
      'export_page',
      () => opts.catalogue.exportPage(page, opts.perPage ?? 100),
      attempts,
      opts.retry,
      page,
    );
    const drafts = items.flatMap((p) =>
      [...new Set([p.image, ...(p.images ?? [])].filter((u): u is string => typeof u === 'string' && /^https:\/\//.test(u)))]
        .slice(0, opts.imagesPerProduct ?? IMAGES_PER_PRODUCT)
        .map((url, i) => ({
          key: `image:${p.product_id}:${i}`,
          productId: p.product_id,
          kind: 'other' as const,
          source: 'wp-catalogue-image',
          text: p.title || p.product_id,
          url,
          observedAt: p.updated_at,
          metadata: { gtin14: p.gtin14, title: p.title, image_url: url, image_index: i, embed_model: opts.embedModel, embed_dim: opts.spec.dim, ingest_generation: generation },
        })),
    );
    for (let i = 0; i < drafts.length; i += IMAGE_BATCH) {
      const slice = drafts.slice(i, i + IMAGE_BATCH);
      const vectors = await withIngestRetry('embed', () => opts.embedder.embedImages(slice.map((d) => ({ kind: 'url' as const, url: d.url }))), attempts, opts.retry);
      // Same deterministic-id idempotency and lease fence as the text upsert path.
      points += await withIngestRetry('upsert', async () => {
        await opts.guard?.assertOwner();
        return upsertPoints(opts.ctx, opts.spec, slice.map((d, j) => ({ ...d, dense: vectors[j] })));
      }, attempts, opts.retry);
    }
    if (!hasMore) {
      complete = true;
      break;
    }
    if (page >= (opts.maxPages ?? 1000)) break;
    page++;
  }
  const skip = opts.reconcile === false ? 'disabled' : !complete ? 'partial_run' : points === 0 ? 'empty_run' : undefined;
  const rec = await reconcile(opts.ctx, opts.spec, generation, skip, opts.guard, attempts, opts.retry);
  return {
    collection: opts.spec.name,
    points,
    pages: page,
    embed_model: opts.embedModel,
    embed_dim: opts.spec.dim,
    started_at: started,
    finished_at: new Date().toISOString(),
    generation,
    attempts,
    ...rec,
  };
}
