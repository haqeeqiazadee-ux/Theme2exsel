import { describe, expect, it, vi } from 'vitest';
import type { DenseEmbedder } from '@/lib/ai/rag/embeddings';
import type { CatalogueClient } from '../src/knowledge/catalogue-client';
import { ingestCatalogue, ingestPolicies } from '../src/knowledge/ingest';
import { ingestLeaseName, withIngestLease } from '../src/knowledge/ingest-lease';
import { collectionSpecs, type QdrantContext } from '../src/knowledge/qdrant';
import { createPacer, pacedDenseEmbedder, PacerRequestTooLarge, QUERY_BACKOFF } from '../src/knowledge/voyage-pacing';
import { createSemaphores } from '../src/redis/semaphore';
import { mockRedis } from './helpers';

describe('BACKLOG item 6: zero rounded pacing shares', () => {
  it('rejects a positive ingest request immediately without sleeping', async () => {
    const sleep = vi.fn(async () => undefined);
    const pacer = createPacer({ tpm: 1, rpm: 3, reservedQueryRpm: 1, sleep });
    await expect(pacer.acquire(1)).rejects.toMatchObject({
      code: 'voyage_request_exceeds_tpm',
      message: 'request of 1 tokens exceeds 0 ingest TPM',
    });
    expect(sleep).not.toHaveBeenCalled();
  });

  it('refuses a query above total TPM and preserves single and bulk sparse-fallback errors without sleeping', async () => {
    const sleep = vi.fn(async () => undefined);
    const pacer = createPacer({ tpm: 1, rpm: 3, reservedQueryRpm: 1, sleep });
    await expect(pacer.admit!(2, 60_000)).resolves.toBe(false);
    const inner: DenseEmbedder = {
      name: 'query', dim: 2, embed: vi.fn(async () => [1, 0]),
      embedBatch: vi.fn(async (texts) => texts.map(() => [1, 0])),
    };
    const refusingPacer = { ...pacer, admit: vi.fn(async () => false) };
    const query = pacedDenseEmbedder(inner, { pacer: refusingPacer, admission: { maxWaitMs: 60_000 }, policy: QUERY_BACKOFF, sleep });
    await expect(query.embed('x')).rejects.toMatchObject({ code: 'voyage_query_budget' });
    await expect(query.embedBatch!(['x', 'y'])).rejects.toMatchObject({ code: 'voyage_query_budget' });
    expect(inner.embed).not.toHaveBeenCalled();
    expect(inner.embedBatch).not.toHaveBeenCalled();
    expect(sleep).not.toHaveBeenCalled();
  });

  it('keeps default pacing shares and a normal acquisition unchanged', async () => {
    const sleep = vi.fn(async () => undefined);
    const pacer = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, sleep });
    expect(pacer).toMatchObject({ tpm: 9000, rpm: 3 });
    await expect(pacer.acquire(1)).resolves.toBeUndefined();
    await expect(pacer.admit!(1, 0)).resolves.toBe(true);
    expect(sleep).not.toHaveBeenCalled();
  });

  it('assigns rounding remainder to queries and admits a query that can burst', async () => {
    const noShare = createPacer({ tpm: 2, rpm: 3, reservedQueryRpm: 1 });
    await expect(noShare.admit!(1, 0)).resolves.toBe(true);
    const burst = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1 });
    await expect(burst.admit!(3001, 0)).resolves.toBe(true);
    await expect(burst.admit!(9001, 60_000)).resolves.toBe(false);
  });
});

describe('BACKLOG item 3: real ingest overlap', () => {
  it('serialises competing catalogue ingests and overlaps real catalogue and policy ingests', async () => {
    const redis = await mockRedis();
    const sem = createSemaphores(redis);
    const points = new Map<string, Map<string, { id: string; payload: Record<string, any> }>>();
    const deletes: Array<{ collection: string; ids: string[] }> = [];
    const fetchFn = vi.fn(async (input: string | URL | Request, init: RequestInit = {}) => {
      const url = new URL(String(input));
      const match = url.pathname.match(/\/collections\/([^/]+)/);
      const collection = decodeURIComponent(match?.[1] ?? '');
      const store = points.get(collection) ?? new Map();
      points.set(collection, store);
      const body = init.body ? JSON.parse(String(init.body)) : {};
      if (url.pathname.endsWith('/points') && init.method === 'PUT') {
        for (const point of body.points ?? []) store.set(String(point.id), point);
        return Response.json({ result: { status: 'completed' } });
      }
      if (url.pathname.endsWith('/points/scroll')) {
        const generation = body.filter?.must_not?.[0]?.match?.value;
        const stale = [...store.values()].filter((p) => p.payload.metadata?.ingest_generation !== generation);
        return Response.json({ result: { points: stale, next_page_offset: null } });
      }
      if (url.pathname.endsWith('/points/delete')) {
        const ids = (body.points ?? []).map(String);
        ids.forEach((id: string) => store.delete(id));
        deletes.push({ collection, ids });
        return Response.json({ result: { status: 'completed' } });
      }
      return Response.json({ result: { status: 'green' } });
    });
    const ctx: QdrantContext = { url: 'https://q.test', apiKey: 'k', tenantId: 'tenant', fetchFn: fetchFn as unknown as typeof fetch };
    const specs = collectionSpecs(2, 2);
    const catalogue = (ids: string[]): CatalogueClient => ({
      search: async () => [],
      exportPage: async () => ({ items: ids.map((id) => ({ product_id: id, title: `Product ${id}`, category_ids: [] })), hasMore: false }),
    });
    let unblock!: () => void;
    let entered!: () => void;
    const gate = new Promise<void>((resolve) => (unblock = resolve));
    const inside = new Promise<void>((resolve) => (entered = resolve));
    const blockingEmbedder: DenseEmbedder = {
      name: 'blocking', dim: 2, embed: async () => [1, 0],
      embedBatch: async (texts) => { entered(); await gate; return texts.map(() => [1, 0]); },
    };
    const fastEmbedder: DenseEmbedder = { name: 'fast', dim: 2, embed: async () => [1, 0], embedBatch: async (texts) => texts.map(() => [1, 0]) };
    const productLock = ingestLeaseName('tenant', specs.envision_products.name);
    const first = withIngestLease(sem, productLock, 60_000, (guard) => ingestCatalogue({
      ctx, spec: specs.envision_products, catalogue: catalogue(['a', 'b']), embedder: blockingEmbedder,
      embedModel: 'test', generation: 'g1', guard,
    }));
    await inside;

    const refused = await withIngestLease(sem, productLock, 60_000, (guard) => ingestCatalogue({
      ctx, spec: specs.envision_products, catalogue: catalogue(['x']), embedder: fastEmbedder,
      embedModel: 'test', generation: 'busy', guard,
    }));
    expect(refused).toEqual({ status: 'busy' });
    expect(deletes).toEqual([]);

    const other = await withIngestLease(sem, ingestLeaseName('tenant', specs.envision_policies.name), 60_000, (guard) => ingestPolicies({
      ctx,
      spec: specs.envision_policies,
      pages: [{ url: 'https://shop.test/returns', title: 'Returns', text: 'Returns are accepted within thirty days for unused items in original packaging.', updated_at: '2026-11-29T00:00:00Z' }],
      embedder: fastEmbedder,
      embedModel: 'test',
      generation: 'policy-g1',
      guard,
    }));
    expect(other.status).toBe('ok');
    expect(points.get(specs.envision_policies.name)?.size).toBeGreaterThan(0);
    expect(points.get(specs.envision_products.name)?.size ?? 0).toBe(0);
    unblock();
    expect((await first).status).toBe('ok');
    expect([...points.get(specs.envision_products.name)!.values()].map((p) => p.payload.metadata.ingest_generation)).toEqual(['g1', 'g1']);

    const after = await withIngestLease(sem, productLock, 60_000, (guard) => ingestCatalogue({
      ctx, spec: specs.envision_products, catalogue: catalogue(['b']), embedder: fastEmbedder,
      embedModel: 'test', generation: 'g2', guard,
    }));
    expect(after.status).toBe('ok');
    expect([...points.get(specs.envision_products.name)!.values()].map((p) => p.payload.metadata.ingest_generation)).toEqual(['g2']);
    expect([...points.get(specs.envision_policies.name)!.values()].every((p) => p.payload.metadata.ingest_generation === 'policy-g1')).toBe(true);
    expect(deletes).toHaveLength(1);
  });
});
