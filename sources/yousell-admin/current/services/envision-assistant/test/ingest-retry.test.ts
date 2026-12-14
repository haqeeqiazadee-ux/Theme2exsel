import { describe, expect, it, vi } from 'vitest';
import type { DenseEmbedder } from '@/lib/ai/rag/embeddings';
import { createCatalogueClient, mapCatalogueRow, type CatalogueClient } from '../src/knowledge/catalogue-client';
import { ingestCatalogue, type IngestRetryOptions } from '../src/knowledge/ingest';
import type { IngestGuard } from '../src/knowledge/ingest-lease';
import { collectionSpecs, type QdrantContext } from '../src/knowledge/qdrant';
import { isTransientIngestError, withIngestRetry } from '../src/knowledge/ingest-retry';
import { pacedDenseEmbedder } from '../src/knowledge/voyage-pacing';
import { loadConfig } from '../src/config';
import { jsonResponse } from './helpers';

const PRODUCT = mapCatalogueRow({
  id: 'p1',
  title: 'Safe product',
  category_ids: [],
  updated_at: '2026-11-29T00:00:00Z',
})!;
const SPEC = collectionSpecs(4, 4).envision_products;
const noWait: IngestRetryOptions = { sleep: async () => undefined };

function catalogue(exportPage: CatalogueClient['exportPage']): CatalogueClient {
  return { search: async () => [], exportPage };
}

function embedder(fn: () => Promise<number[]> = async () => [1, 0, 0, 0]): DenseEmbedder {
  return { name: 'fake', dim: 4, embed: fn, embedBatch: async (texts) => Promise.all(texts.map(() => fn())) };
}

function qdrantFetch(over: (path: string, method: string, call: number) => Response | undefined = () => undefined) {
  const counts = new Map<string, number>();
  const deleted: string[][] = [];
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const path = new URL(String(input)).pathname;
    const method = String(init.method ?? 'GET').toUpperCase();
    const key = `${method} ${path}`;
    const call = (counts.get(key) ?? 0) + 1;
    counts.set(key, call);
    const forced = over(path, method, call);
    if (forced) return forced;
    if (path.endsWith('/points/scroll')) return jsonResponse({ result: { points: [] } });
    if (path.endsWith('/points/delete')) {
      deleted.push((JSON.parse(String(init.body)) as { points: string[] }).points);
      return jsonResponse({ result: true });
    }
    return jsonResponse({ result: true });
  }) as unknown as typeof fetch;
  return { ctx: { url: 'https://q.test', apiKey: 'token-secret', tenantId: 'tenant', fetchFn } satisfies QdrantContext, fetchFn, counts, deleted };
}

function guard(owner: () => Promise<void> = async () => undefined): IngestGuard {
  return { signal: new AbortController().signal, assertOwner: vi.fn(owner) };
}

describe('nightly ingest request retries and stage attribution', () => {
  it('retries one timed-out export page, records attempts, completes and reconciles', async () => {
    const exportPage = vi.fn()
      .mockRejectedValueOnce(new DOMException('secret?signature=leak', 'TimeoutError'))
      .mockResolvedValue({ items: [PRODUCT], hasMore: false });
    const q = qdrantFetch();
    const receipt = await ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(exportPage), embedder: embedder(), embedModel: 'fake', retry: noWait });
    expect(receipt).toMatchObject({ points: 1, reconciled: true, attempts: { export_page: 2 } });
    expect(exportPage).toHaveBeenCalledTimes(2);
  });

  it('attributes three export timeouts to the page and never reconciles or deletes', async () => {
    const exportPage = vi.fn(async () => { throw new DOMException('secret?token=leak', 'TimeoutError'); });
    const q = qdrantFetch();
    await expect(ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(exportPage), embedder: embedder(), embedModel: 'fake', retry: noWait }))
      .rejects.toMatchObject({ stage: 'export_page', page: 1, attempts: 3, code: 23 });
    expect(exportPage).toHaveBeenCalledTimes(3);
    expect([...q.counts.keys()].some((k) => k.includes('/points/scroll') || k.includes('/points/delete'))).toBe(false);
  });

  it('retries one embedding failure and one Qdrant upsert failure', async () => {
    const rawEmbed = vi.fn()
      .mockRejectedValueOnce(new DOMException('slow', 'TimeoutError'))
      .mockResolvedValue([1, 0, 0, 0]);
    const productionShapedEmbedder = pacedDenseEmbedder(embedder(rawEmbed), {
      policy: { maxAttempts: 1, baseMs: 1, capMs: 1, maxWaitMs: 1 },
    });
    const q = qdrantFetch((path, method, call) => path.endsWith('/points') && method === 'PUT' && call === 1 ? jsonResponse({}, 503) : undefined);
    const receipt = await ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: productionShapedEmbedder, embedModel: 'fake', retry: noWait, guard: guard() });
    expect(receipt).toMatchObject({ points: 1, reconciled: true, attempts: { embed: 2, upsert: 2 } });
    expect(rawEmbed).toHaveBeenCalledTimes(2);
  });

  it('retries a payload-index timeout in ensureCollection but not a payload-index HTTP 400', async () => {
    let timeoutCalls = 0;
    const timed = qdrantFetch((path) => {
      if (path.endsWith('/index') && ++timeoutCalls === 1) throw new DOMException('slow', 'TimeoutError');
      return undefined;
    });
    const timedReceipt = await ingestCatalogue({ ctx: timed.ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: embedder(), embedModel: 'fake', retry: noWait });
    expect(timedReceipt.attempts.ensure_collection).toBe(2);

    const bad = qdrantFetch((path) => path.endsWith('/index') ? jsonResponse({}, 400) : undefined);
    await expect(ingestCatalogue({ ctx: bad.ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: embedder(), embedModel: 'fake', retry: noWait }))
      .rejects.toMatchObject({ stage: 'ensure_collection', attempts: 1, code: 'payload_index_failed' });
  });

  it('retries a reconcile search once and does not delete twice', async () => {
    let stale = true;
    const q = qdrantFetch((path, method, call) => {
      if (path.endsWith('/points/scroll') && call === 1) return jsonResponse({}, 503);
      if (path.endsWith('/points/scroll') && stale) {
        stale = false;
        return jsonResponse({ result: { points: [{ id: 'old', payload: { tenant_id: 'tenant', product_id: 'old', source: 's', kind: 'description', summary: '' } }] } });
      }
      return undefined;
    });
    const receipt = await ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: embedder(), embedModel: 'fake', retry: noWait, guard: guard() });
    expect(receipt).toMatchObject({ reconciled: true, deleted: 1, attempts: { reconcile: 4 } });
    expect(q.deleted).toEqual([['old']]);
  });

  it('converges after a delete succeeds server-side but its response is lost', async () => {
    let staleExists = true;
    let deleteRequests = 0;
    const fetchFn = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
      const path = new URL(String(input)).pathname;
      if (path.endsWith('/points/scroll')) {
        return jsonResponse({ result: { points: staleExists ? [{ id: 'old', payload: { tenant_id: 'tenant', product_id: 'old', source: 's', kind: 'description', summary: '' } }] : [] } });
      }
      if (path.endsWith('/points/delete')) {
        deleteRequests++;
        staleExists = false;
        if (deleteRequests === 1) throw new TypeError('fetch failed', { cause: Object.assign(new Error('reset'), { code: 'ECONNRESET' }) });
      }
      return jsonResponse({ result: true });
    }) as unknown as typeof fetch;
    const ctx = { url: 'https://q.test', apiKey: 'token-secret', tenantId: 'tenant', fetchFn } satisfies QdrantContext;
    const receipt = await ingestCatalogue({ ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: embedder(), embedModel: 'fake', retry: noWait, guard: guard() });
    expect(receipt).toMatchObject({ reconciled: true, deleted: 1 });
    expect(deleteRequests).toBe(2);
    expect(staleExists).toBe(false);
  });

  it('does not retry a catalogue HTTP 400', async () => {
    const exportPage = vi.fn(async () => { throw Object.assign(new Error('catalogue_http_400'), { code: 'catalogue_http_400' }); });
    const q = qdrantFetch();
    await expect(ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(exportPage), embedder: embedder(), embedModel: 'fake', retry: noWait }))
      .rejects.toMatchObject({ stage: 'export_page', attempts: 1, code: 'catalogue_http_400' });
    expect(exportPage).toHaveBeenCalledTimes(1);
  });

  it('does not retry a permanent TypeError but retries a fetch network TypeError', async () => {
    const permanent = vi.fn(async () => { throw new TypeError('malformed response'); });
    await expect(withIngestRetry('export_page', permanent, {}, noWait)).rejects.toMatchObject({ attempts: 1 });
    expect(permanent).toHaveBeenCalledTimes(1);
    expect(isTransientIngestError(new TypeError('malformed response'))).toBe(false);

    const network = vi.fn()
      .mockRejectedValueOnce(new TypeError('fetch failed', { cause: Object.assign(new Error('reset'), { code: 'ECONNRESET' }) }))
      .mockResolvedValue('ok');
    await expect(withIngestRetry('export_page', network, {}, noWait)).resolves.toBe('ok');
    expect(network).toHaveBeenCalledTimes(2);
  });

  it('rechecks the lease before a retried upsert and writes nothing after ownership is lost', async () => {
    const q = qdrantFetch((path, method, call) => path.endsWith('/points') && method === 'PUT' && call === 1 ? jsonResponse({}, 503) : undefined);
    let ownerChecks = 0;
    const g = guard(async () => {
      ownerChecks++;
      if (ownerChecks >= 2) throw Object.assign(new Error('lost'), { code: 'lease_lost' });
    });
    await expect(ingestCatalogue({ ctx: q.ctx, spec: SPEC, catalogue: catalogue(async () => ({ items: [PRODUCT], hasMore: false })), embedder: embedder(), embedModel: 'fake', retry: noWait, guard: g }))
      .rejects.toMatchObject({ code: 'lease_lost' });
    expect(q.counts.get('PUT /collections/envision_products/points')).toBe(1);
  });
});

describe('catalogue load timeout does not change live search', () => {
  it('uses 20 s for export while a failed live search keeps one configured 4 s attempt', async () => {
    expect(loadConfig({}).catalogue).toMatchObject({ timeoutMs: 4000, ingestTimeoutMs: 20_000 });
    expect(() => loadConfig({ T2X_CATALOGUE_INGEST_TIMEOUT_MS: 'bad' })).toThrow(/T2X_CATALOGUE_INGEST_TIMEOUT_MS/);
    const signals: AbortSignal[] = [];
    const fetchFn = vi.fn(async (_url: RequestInfo | URL, init: RequestInit = {}) => {
      signals.push(init.signal as AbortSignal);
      if (fetchFn.mock.calls.length === 2) throw new TypeError('fetch failed', { cause: Object.assign(new Error('refused'), { code: 'ECONNREFUSED' }) });
      return jsonResponse({ items: [], total_pages: 1 });
    });
    const client = createCatalogueClient({ baseUrl: 'https://catalogue.test', secret: 'signature-secret', timeoutMs: 4000, ingestTimeoutMs: 20_000, fetchFn: fetchFn as unknown as typeof fetch });
    await client.exportPage(1, 100);
    await expect(client.search('one attempt')).rejects.toThrow('fetch failed');
    expect(fetchFn).toHaveBeenCalledTimes(2);
    await new Promise((resolve) => setTimeout(resolve, 4100));
    expect(signals.map((s) => s.aborted)).toEqual([false, true]);
  }, 5000);
});
