import { describe, expect, it } from 'vitest';
import { augmentingFetch, collectionSpecs, ensureCollection, pointId, searchDense, searchSparse, upsertPoints, type QdrantContext } from '../src/knowledge/qdrant';
import { jsonResponse } from './helpers';

type Call = { method: string; path: string; body: Record<string, unknown> | null; apiKey: string | null };

function fakeQdrant(existing = false) {
  const calls: Call[] = [];
  const fetchFn = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    const method = (init?.method ?? 'GET').toUpperCase();
    const body = typeof init?.body === 'string' ? (JSON.parse(init.body) as Record<string, unknown>) : null;
    calls.push({ method, path: url.pathname, body, apiKey: new Headers(init?.headers).get('api-key') });
    if (method === 'GET') return jsonResponse({}, existing ? 200 : 404);
    if (url.pathname.endsWith('/points/query')) {
      return jsonResponse({ result: { points: [{ id: 'x', score: 0.9, payload: { tenant_id: 't', client_id: 't', product_id: 'p1', source: 's', kind: 'description', summary: 'WD Red 8TB', metadata: { gtin14: '05012345678900', in_stock: true } } }] } });
    }
    return jsonResponse({ result: true });
  }) as typeof fetch;
  return { calls, fetchFn };
}

const ctx = (fetchFn: typeof fetch): QdrantContext => ({ url: 'https://qdrant.test:6333', apiKey: 'k', tenantId: 'envision-connect', fetchFn });
const specs = collectionSpecs(4, 3);

describe('product-evidence-store extended through its fetchFn option', () => {
  it('creates a named dense vector plus a configured BM25 sparse vector and the extra payload indexes', async () => {
    const q = fakeQdrant();
    await ensureCollection(ctx(q.fetchFn), specs.envision_products);
    const create = q.calls.find((c) => c.method === 'PUT' && c.path === '/collections/envision_products')!;
    expect(create.body).toEqual({ vectors: { dense: { size: 4, distance: 'Cosine' } }, sparse_vectors: { bm25: { modifier: 'idf' } } });
    const indexes = q.calls.filter((c) => c.path.endsWith('/index')).map((c) => c.body!.field_name);
    expect(indexes).toEqual(expect.arrayContaining(['tenant_id', 'product_id', 'metadata.gtin14', 'metadata.in_stock', 'metadata.price_band', 'metadata.category_ids']));
    expect(q.calls.every((c) => c.apiKey === 'k')).toBe(true);
  });

  it('image collection stays dense-only', async () => {
    const q = fakeQdrant();
    await ensureCollection(ctx(q.fetchFn), specs.envision_product_images);
    expect(q.calls.find((c) => c.method === 'PUT' && c.path === '/collections/envision_product_images')!.body).toEqual({ vectors: { dense: { size: 3, distance: 'Cosine' } } });
  });

  it('upserts {dense, bm25} per point with deterministic ids and the store-enforced tenant payload', async () => {
    const q = fakeQdrant(true);
    await upsertPoints(ctx(q.fetchFn), specs.envision_products, [
      { key: 'product:p1', productId: 'p1', kind: 'description', source: 'wp', text: 'WD Red Plus 8TB NAS drive', dense: [0.1, 0.2, 0.3, 0.4], metadata: { gtin14: '05012345678900' } },
    ]);
    const up = q.calls.find((c) => c.path.endsWith('/points'))!;
    const point = (up.body!.points as Array<Record<string, any>>)[0];
    expect(point.id).toBe(pointId('envision_products:product:p1'));
    expect(point.vector.dense).toEqual([0.1, 0.2, 0.3, 0.4]);
    expect(point.vector.bm25.indices.length).toBeGreaterThan(0);
    expect(point.payload).toMatchObject({ tenant_id: 'envision-connect', product_id: 'p1', kind: 'description', metadata: { gtin14: '05012345678900' } });
  });

  it('dense query names the vector and adds filters after the tenant filter', async () => {
    const q = fakeQdrant(true);
    const hits = await searchDense(ctx(q.fetchFn), specs.envision_products, [1, 0, 0, 0], { in_stock: true, category_ids: ['12'] }, 5);
    const body = q.calls.find((c) => c.path.endsWith('/points/query'))!.body!;
    expect(body.using).toBe('dense');
    expect((body.filter as any).must).toEqual([
      { key: 'tenant_id', match: { value: 'envision-connect' } },
      { key: 'metadata.category_ids', match: { any: ['12'] } },
      { key: 'metadata.in_stock', match: { value: true } },
    ]);
    expect(hits[0].payload.product_id).toBe('p1');
  });

  it('sparse query replaces the placeholder with the BM25 vector and uses bm25', async () => {
    const q = fakeQdrant(true);
    await searchSparse(ctx(q.fetchFn), specs.envision_products, 'poe switch', { price_bands: ['100-250'] }, 5);
    const body = q.calls.find((c) => c.path.endsWith('/points/query'))!.body!;
    expect(body.using).toBe('bm25');
    expect((body.query as any).indices.length).toBe(2);
    expect((body.filter as any).must[1]).toEqual({ key: 'metadata.price_band', match: { any: ['100-250'] } });
  });

  it('passes untouched requests through', async () => {
    const q = fakeQdrant();
    const f = augmentingFetch(q.fetchFn, { sparse: true });
    await f('https://qdrant.test/collections/x', { method: 'GET' });
    expect(q.calls[0]).toMatchObject({ method: 'GET', body: null });
  });
});
