// Card C1 sections 4 and 6 plus the 2026-11-14 live findings: image route, image index ingestion,
// Voyage 429 backoff and pacing, sparse collisions, duplicate point ids, ingest lease, ingest CLI,
// and the T2X_CATALOGUE_URL origin rule.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { bm25Sparse } from '@/lib/ai/rag/embeddings';
import { createInMemoryRateStore } from '@/lib/core/guardrails/rate-limiter';
import { createServer, type ServiceDeps } from '../src/app';
import { loadConfig } from '../src/config';
import { runIngestCli } from '../src/ingest-cli';
import type { CatalogueClient } from '../src/knowledge/catalogue-client';
import { chunkPolicyPage } from '../src/knowledge/chunker';
import { imageReply, runImageSearch, type ImageSearchDeps } from '../src/knowledge/image-search';
import { ingestImages } from '../src/knowledge/ingest';
import { ingestLeaseName, withIngestLease } from '../src/knowledge/ingest-lease';
import { createVoyageMultimodalEmbedder } from '../src/knowledge/multimodal-embedder';
import { collectionSpecs, mergeSparse, sparseFor, upsertPoints, type QdrantContext } from '../src/knowledge/qdrant';
import { buildResultSet, type ResultItem } from '../src/knowledge/result-contract';
import {
  classifyVoyageError,
  createPacer,
  noteVoyageRetryAfter,
  pacedDenseEmbedder,
  splitByBudget,
  withVoyageBackoff,
  type BackoffPolicy,
} from '../src/knowledge/voyage-pacing';
import type { RedisClient } from '../src/redis/client';
import { createSemaphores } from '../src/redis/semaphore';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { jsonResponse, mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

// ---------------------------------------------------------------------------------------- image route
type Row = { id: string; gtin14?: string; code?: string; title: string };
const CATALOGUE: Row[] = [
  { id: '11', gtin14: '05012345678900', code: 'wd80efax', title: 'WD Red 8TB WD80EFAX' },
  { id: '12', code: 'st8000vn004', title: 'Seagate IronWolf 8TB ST8000VN004' },
  { id: '13', code: 'abc123x', title: 'Cable ABC123X 1m' },
  { id: '14', code: 'abc123x', title: 'Cable ABC123X 2m' },
];
function fakeSearch(): ImageSearchDeps['search'] {
  return async (q) => {
    const k = q.toLowerCase().replace(/[^a-z0-9]/g, '');
    const items: Array<Omit<ResultItem, 'rank'>> = CATALOGUE.filter((r) => r.gtin14 === k.padStart(14, '0') || r.code === k).map((r) => ({
      product_id: r.id,
      match_type: 'identifier',
      evidence: { matched_identifier: r.gtin14 === k.padStart(14, '0') ? 'gtin14' : 'sku_or_mpn' },
    }));
    return { resultSet: buildResultSet(q, {}, items), degraded: [], texts: new Map(CATALOGUE.map((r) => [r.id, r.title])) };
  };
}

describe('image route (plan 12.4)', () => {
  it('barcode first: GTIN check digit, exact envision_gtin14 match is verified', async () => {
    const r = await runImageSearch({ search: fakeSearch() }, { barcodes: ['5012345678900'] });
    expect(r.confidence).toBe('verified');
    expect(r.resultSet.items[0]).toMatchObject({ product_id: '11', match_type: 'identifier', evidence: { method: 'barcode', confidence: 'verified' } });
    expect(imageReply(r)).toMatch(/^Verified match from the barcode/);
    // bad check digit: not a GTIN, nothing verified
    expect((await runImageSearch({ search: fakeSearch() }, { barcodes: ['5012345678901'] })).confidence).toBe('none');
  });
  it('OCR part number: one hit verified, several ambiguous', async () => {
    expect((await runImageSearch({ search: fakeSearch() }, { ocr_text: 'Model ST8000VN004\nMade in Thailand' })).confidence).toBe('verified');
    const amb = await runImageSearch({ search: fakeSearch() }, { ocr_text: 'P/N ABC123X' });
    expect(amb.confidence).toBe('ambiguous');
    expect(amb.resultSet.items.map((i) => i.product_id)).toEqual(['13', '14']);
  });
  it('barcode and OCR disagree -> both shown, visitor confirms', async () => {
    const r = await runImageSearch({ search: fakeSearch() }, { barcodes: ['5012345678900'], ocr_text: 'ST8000VN004' });
    expect(r.confidence).toBe('conflict');
    expect(r.resultSet.items.map((i) => i.product_id)).toEqual(['11', '12']);
    expect(imageReply(r)).toMatch(/point to different products/);
  });
  it('visual similarity only when no identifier matched: "possible matches", match_type image', async () => {
    const vec = new Array(4).fill(0.5);
    const qdrantFetch = vi.fn(async () =>
      jsonResponse({
        result: {
          points: [
            { id: 'a', score: 0.91, payload: { tenant_id: 't', client_id: 't', product_id: '12', source: 's', kind: 'other', summary: 'Seagate IronWolf 8TB' } },
            { id: 'b', score: 0.8, payload: { tenant_id: 't', client_id: 't', product_id: '12', source: 's', kind: 'other', summary: 'Seagate IronWolf 8TB' } },
            { id: 'c', score: 0.7, payload: { tenant_id: 't', client_id: 't', product_id: '11', source: 's', kind: 'other', summary: 'WD Red' } },
          ],
        },
      }),
    );
    const embedder = { name: 'fake-mm', dim: 4, embedImages: vi.fn(async () => [vec]) };
    const funding = { run: vi.fn(async <T,>(_usd: number, fn: () => Promise<T>) => ({ funded: true as const, value: await fn() })) };
    const deps: ImageSearchDeps = {
      search: fakeSearch(),
      imageIndex: { qdrant: { url: 'https://q.test', apiKey: 'k', tenantId: 't', fetchFn: qdrantFetch as unknown as typeof fetch }, spec: collectionSpecs(4, 4).envision_product_images, embedder, funding: funding as never },
    };
    const r = await runImageSearch(deps, { image_b64: 'data:image/jpeg;base64,AAAA' });
    expect(r.confidence).toBe('possible');
    expect(r.resultSet.items).toEqual([
      { product_id: '12', rank: 1, match_type: 'image', evidence: { method: 'visual', confidence: 'possible', label: 'possible matches', score: 0.91 } },
      { product_id: '11', rank: 2, match_type: 'image', evidence: { method: 'visual', confidence: 'possible', label: 'possible matches', score: 0.7 } },
    ]);
    expect(imageReply(r)).toMatch(/^Possible matches \(visual similarity only/);
    expect(funding.run).toHaveBeenCalledWith(0.008, expect.any(Function)); // reserved for both allowed attempts (R1 #5)
    // unfunded (no reservation possible) -> no paid embedding
    const unfunded = await runImageSearch({ ...deps, imageIndex: { ...deps.imageIndex!, funding: undefined } }, { image_b64: 'data:image/jpeg;base64,AAAA' });
    expect(unfunded.degraded).toContain('image_unfunded');
    // a verified barcode never falls through to visual similarity
    embedder.embedImages.mockClear();
    await runImageSearch(deps, { barcodes: ['5012345678900'], image_b64: 'data:image/jpeg;base64,AAAA' });
    expect(embedder.embedImages).not.toHaveBeenCalled();
  });
});

describe('voyage-multimodal-3 wrapper (same pattern as yousell embedders/voyage.ts)', () => {
  it('request shape, index order and dimension check', async () => {
    let sent: Record<string, unknown> = {};
    const f = vi.fn(async (_u: string, init: RequestInit) => {
      sent = JSON.parse(String(init.body));
      return jsonResponse({ data: [{ index: 1, embedding: [0, 1] }, { index: 0, embedding: [1, 0] }] });
    });
    const e = createVoyageMultimodalEmbedder({ inputType: 'document', dim: 2, apiKey: 'k', fetchFn: f as unknown as typeof fetch });
    const out = await e.embedImages([{ kind: 'url', url: 'https://img.test/a.jpg' }, { kind: 'base64', dataUrl: 'data:image/png;base64,AAAA' }]);
    expect(out).toEqual([[1, 0], [0, 1]]);
    expect(sent).toEqual({
      inputs: [{ content: [{ type: 'image_url', image_url: 'https://img.test/a.jpg' }] }, { content: [{ type: 'image_base64', image_base64: 'data:image/png;base64,AAAA' }] }],
      model: 'voyage-multimodal-3',
      input_type: 'document',
      truncation: true,
    });
    expect(f.mock.calls[0][0]).toBe('https://api.voyageai.com/v1/multimodalembeddings');
    await expect(e.embedImages([{ kind: 'url', url: 'http://img.test/a.jpg' }])).rejects.toThrow(/https/);
    const wrongDim = createVoyageMultimodalEmbedder({ inputType: 'query', dim: 3, apiKey: 'k', fetchFn: f as unknown as typeof fetch });
    await expect(wrongDim.embedImages([{ kind: 'url', url: 'https://img.test/a.jpg' }, { kind: 'url', url: 'https://img.test/b.jpg' }])).rejects.toThrow(/expected 3/);
  });
});

describe('image index ingestion (envision_product_images through the product-evidence-store)', () => {
  it('one point per product image (max 3), url embedded by Voyage, generation-tagged, reconciled', async () => {
    const calls: Array<{ method: string; path: string; body: Record<string, unknown> }> = [];
    const f = vi.fn(async (u: string, init: RequestInit = {}) => {
      const url = new URL(u);
      calls.push({ method: init.method ?? 'GET', path: url.pathname, body: init.body ? JSON.parse(String(init.body)) : {} });
      if (url.pathname.endsWith('/points/scroll')) return jsonResponse({ result: { points: [] } });
      if (init.method === 'GET' || !init.method) return jsonResponse({ result: { status: 'green' } }, 200);
      return jsonResponse({ result: { status: 'ok' } });
    });
    const catalogue: CatalogueClient = {
      search: async () => [],
      exportPage: async () => ({
        items: [
          { product_id: '11', title: 'WD Red', category_ids: [], gtin14: '05012345678900', image: 'https://s.test/1.jpg', images: ['https://s.test/1.jpg', 'https://s.test/2.jpg', 'https://s.test/3.jpg', 'https://s.test/4.jpg'] },
          { product_id: '12', title: 'No image', category_ids: [] },
        ],
        hasMore: false,
      }),
    };
    const embedImages = vi.fn(async (imgs: readonly unknown[]) => imgs.map(() => [0.1, 0.2, 0.3, 0.4]));
    const ctx: QdrantContext = { url: 'https://q.test', apiKey: 'k', tenantId: 'envision-connect', fetchFn: f as unknown as typeof fetch };
    const r = await ingestImages({ ctx, spec: collectionSpecs(4, 4).envision_product_images, catalogue, embedder: { name: 'mm', dim: 4, embedImages }, embedModel: 'voyage-multimodal-3', generation: 'g1', imagesPerProduct: 3 });
    expect(r).toMatchObject({ collection: 'envision_product_images', points: 3, reconciled: true, generation: 'g1' });
    expect(embedImages.mock.calls[0][0]).toEqual([1, 2, 3].map((n) => ({ kind: 'url', url: `https://s.test/${n}.jpg` })));
    const upsert = calls.find((c) => c.method === 'PUT' && c.path.endsWith('/points'))!;
    const pts = upsert.body.points as Array<{ payload: { product_id: string; metadata: Record<string, unknown> }; vector: Record<string, unknown> }>;
    expect(pts.map((p) => p.payload.metadata.image_index)).toEqual([0, 1, 2]);
    expect(pts[0].payload.metadata).toMatchObject({ gtin14: '05012345678900', ingest_generation: 'g1', embed_model: 'voyage-multimodal-3' });
    expect(Object.keys(pts[0].vector)).toEqual(['dense']);
  });
});

// ------------------------------------------------------------------- live findings 2026-11-14
describe('Qdrant upsert_failed: bm25Sparse collisions and duplicate ids', () => {
  const page = JSON.parse(readFileSync(join(__dirname, 'fixtures', 'returns-policy-page.json'), 'utf8')).pages[0];
  it('the real returns-policy chunk has a colliding index in yousell bm25Sparse; sparseFor merges it', () => {
    const chunks = chunkPolicyPage({ url: page.url, title: page.title, text: page.text, updatedAt: page.updated_at });
    const raw = chunks.map((c) => bm25Sparse(c.text));
    const collided = raw.find((v) => new Set(v.indices).size < v.indices.length);
    expect(collided, 'fixture must reproduce the upstream collision').toBeDefined();
    for (const c of chunks) {
      const v = sparseFor(c.text);
      expect(new Set(v.indices).size).toBe(v.indices.length);
      expect([...v.indices].sort((a, b) => a - b)).toEqual(v.indices);
    }
    const before = collided!;
    const merged = mergeSparse(before);
    expect(merged.indices.length).toBe(new Set(before.indices).size);
    const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
    expect(sum(merged.values)).toBeCloseTo(sum(before.values), 10);
  });
  it('policy chunk ids include the page url and position: shared boilerplate never collides', () => {
    const t = 'Boilerplate footer text that repeats.\n\n'.repeat(3);
    const a = chunkPolicyPage({ url: 'https://envision-connect.com/a/', title: 'A', text: t, updatedAt: 'x' });
    const b = chunkPolicyPage({ url: 'https://envision-connect.com/b/', title: 'B', text: t, updatedAt: 'x' });
    expect(a[0].id).not.toBe(b[0].id);
  });
  it('duplicate keys inside one upsert batch are sent once, the last one winning', async () => {
    let body: { points: Array<{ id: string; payload: { summary: string } }> } = { points: [] };
    const f = vi.fn(async (_u: string, init: RequestInit) => {
      body = JSON.parse(String(init.body));
      return jsonResponse({ result: { status: 'ok' } });
    });
    const ctx: QdrantContext = { url: 'https://q.test', apiKey: 'k', tenantId: 't', fetchFn: f as unknown as typeof fetch };
    const p = (text: string) => ({ key: 'policy:same', productId: 'policy:/a/', kind: 'other' as const, source: 's', text, dense: [0.1, 0.2, 0.3, 0.4], metadata: {} });
    expect(await upsertPoints(ctx, collectionSpecs(4, 4).envision_policies, [p('first'), p('second')])).toBe(1);
    expect(body.points.map((x) => x.payload.summary)).toEqual(['second']);
  });
});

describe('Voyage rate limits: classify, backoff with jitter + Retry-After, pacing', () => {
  const fast: BackoffPolicy = { maxAttempts: 4, baseMs: 100, capMs: 10_000, maxWaitMs: 60_000 };
  it('codes: voyage_429, voyage_http_<n>, transport', () => {
    expect(classifyVoyageError(new Error('Voyage 429: {"detail":"rate limit"}')).code).toBe('voyage_429');
    expect(classifyVoyageError(new Error('Voyage 400: bad')).code).toBe('voyage_http_400');
    expect(classifyVoyageError(new Error('voyage-mm http 503')).code).toBe('voyage_http_503');
    expect(classifyVoyageError(new Error('fetch failed')).code).toBe('voyage_transport');
  });
  it('429 is retried with exponential full-jitter backoff and honours Retry-After; 400 is not retried', async () => {
    const waits: number[] = [];
    const sleep = async (ms: number) => void waits.push(ms);
    let n = 0;
    noteVoyageRetryAfter('7');
    const v = await withVoyageBackoff(async () => (++n < 3 ? Promise.reject(new Error('Voyage 429: slow down')) : 'ok'), fast, { sleep, random: () => 0.5 });
    expect(v).toBe('ok');
    expect(waits).toEqual([7000, 100]); // hint first, then jittered 0.5 x 200
    const bad = vi.fn(async () => Promise.reject(new Error('Voyage 400: nope')));
    await expect(withVoyageBackoff(bad, fast, { sleep })).rejects.toMatchObject({ code: 'voyage_http_400' });
    expect(bad).toHaveBeenCalledTimes(1);
    await expect(withVoyageBackoff(async () => Promise.reject(new Error('Voyage 429: x')), fast, { sleep })).rejects.toMatchObject({ code: 'voyage_429' });
  });
  it('pacer: at most RPM requests and TPM tokens per minute; batches split to fit tpm/rpm', async () => {
    let now = 0;
    const slept: number[] = [];
    const pacer = createPacer({ tpm: 9000, rpm: 3, clock: () => now, sleep: async (ms) => { slept.push(ms); now += ms; } });
    for (let i = 0; i < 4; i++) await pacer.acquire(1000);
    expect(slept.length).toBe(1); // the 4th request waited for the window
    expect(now).toBeGreaterThanOrEqual(60_000);
    expect(splitByBudget(['a'.repeat(3000), 'b'.repeat(3000), 'c'.repeat(9000), 'd'], 3000).map((g) => g.length)).toEqual([2, 1, 1]);
    const inner = { name: 'voyage:voyage-3.5-lite:document', dim: 2, embed: vi.fn(), embedBatch: vi.fn(async (t: string[]) => t.map(() => [1, 0])) };
    const paced = pacedDenseEmbedder(inner, { pacer: createPacer({ tpm: 9000, rpm: 3, clock: () => now, sleep: async (ms) => void (now += ms) }), policy: fast });
    const texts = Array.from({ length: 60 }, () => 'x'.repeat(600)); // ~201 tokens each
    expect((await paced.embedBatch!(texts)).length).toBe(60);
    for (const call of inner.embedBatch.mock.calls) expect(call[0].reduce((n: number, t: string) => n + Math.ceil(t.length / 3) + 1, 0)).toBeLessThanOrEqual(3000);
    expect(paced.name).toBe(inner.name);
  });
  it('config: ENVISION_EMBED_TPM / _RPM default 9000 / 3', () => {
    expect(loadConfig({}).embed).toMatchObject({ tpm: 9000, rpm: 3 });
    expect(loadConfig({ ENVISION_EMBED_TPM: '20000', ENVISION_EMBED_RPM: '10' }).embed).toMatchObject({ tpm: 20000, rpm: 10 });
  });
});

describe('T2X_CATALOGUE_URL must be the store origin', () => {
  it('refuses a /wp-json value; accepts and trims the origin', () => {
    expect(() => loadConfig({ T2X_CATALOGUE_URL: 'https://envision-connect.com/wp-json/t2x-catalogue/v1' })).toThrow(/origin/);
    expect(() => loadConfig({ T2X_CATALOGUE_URL: 'envision-connect.com' })).toThrow();
    expect(loadConfig({ T2X_CATALOGUE_URL: 'https://envision-connect.com/' }).catalogue.baseUrl).toBe('https://envision-connect.com');
  });
});

// ------------------------------------------------------------------------- HTTP ingest route
let server: ReturnType<ReturnType<typeof createServer>['listen']> | null = null;
afterEach(() => (server ? new Promise((r) => server!.close(r)) : undefined));

async function start(over: Partial<ServiceDeps>): Promise<string> {
  const cfg = testConfig();
  const deps: ServiceDeps = {
    cfg,
    redis,
    rate: createInMemoryRateStore(),
    spend: null,
    sessionLog: null,
    semaphores: createSemaphores(redis),
    nonces: null,
    graph: null,
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
    searchDeps: { products: collectionSpecs(4, 4).envision_products },
    qdrant: { url: 'https://q.test', apiKey: 'k', tenantId: 'envision-connect' },
    embedders: { document: { name: 'd', dim: 4, embed: async () => [0, 0, 0, 0] }, query: { name: 'q', dim: 4, embed: async () => [0, 0, 0, 0] }, model: 'm', dim: 4, kind: 'voyage' },
    checkpointerKind: 'none',
    guardReason: 'test',
    ...over,
  };
  server = createServer(deps).listen(0);
  await new Promise((r) => server!.once('listening', r));
  return `http://127.0.0.1:${(server!.address() as AddressInfo).port}`;
}
const ingest = (base: string, body: unknown) =>
  fetch(`${base}/internal/ingest`, { method: 'POST', headers: { 'content-type': 'application/json', authorization: 'Bearer test-ingest-token' }, body: JSON.stringify(body) });

describe('POST /internal/ingest: lease, error codes, images target', () => {
  it('a second run on the same collection while one holds the lease gets 409 ingest_busy', async () => {
    const base = await start({});
    const sem = createSemaphores(redis);
    const held = await sem.acquire(ingestLeaseName('envision-connect', 'envision_policies'), 1, 60_000);
    expect(held).not.toBeNull();
    const r = await ingest(base, { target: 'policies', pages: [] });
    expect(r.status).toBe(409);
    expect(await r.json()).toEqual({ error: 'ingest_busy', collection: 'envision_policies' });
  });
  it('a Voyage 429 surfaces as code voyage_429, not "Error"', async () => {
    const qf = vi.fn(async (u: string, init: RequestInit = {}) =>
      init.method === 'PUT' || String(u).includes('/index') ? jsonResponse({ result: true }) : jsonResponse({ result: { status: 'green' } }),
    );
    const embedBatch = async () => Promise.reject(new Error('Voyage 429: rate limited'));
    const base = await start({
      qdrant: { url: 'https://q.test', apiKey: 'k', tenantId: 'envision-connect', fetchFn: qf as unknown as typeof fetch },
      embedders: {
        document: pacedDenseEmbedder({ name: 'd', dim: 4, embed: vi.fn(), embedBatch }, { policy: { maxAttempts: 1, baseMs: 1, capMs: 1, maxWaitMs: 1 } }),
        query: { name: 'q', dim: 4, embed: async () => [0, 0, 0, 0] },
        model: 'm',
        dim: 4,
        kind: 'voyage',
      },
    });
    const r = await ingest(base, { target: 'policies', pages: [{ url: 'https://envision-connect.com/a/', title: 'A', text: 'Returns within 14 days.', updated_at: '2026-11-14' }] });
    expect(r.status).toBe(502);
    expect(await r.json()).toEqual({ error: 'ingest_failed', code: 'voyage_429', stage: 'embed' });
  });
  it('reports the failed export stage and page without logging a token, signature or query', async () => {
    const secret = 'token=do-not-log&signature=do-not-log';
    const catalogue: CatalogueClient = {
      search: async () => [],
      exportPage: async () => { throw new DOMException(secret, 'TimeoutError'); },
    };
    const qf = vi.fn(async (u: string, init: RequestInit = {}) =>
      init.method === 'PUT' || String(u).includes('/index') ? jsonResponse({ result: true }) : jsonResponse({ result: { status: 'green' } }),
    );
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const base = await start({
      searchDeps: { products: collectionSpecs(4, 4).envision_products, catalogue },
      qdrant: { url: 'https://q.test', apiKey: 'qdrant-secret', tenantId: 'envision-connect', fetchFn: qf as unknown as typeof fetch },
    });
    const r = await ingest(base, { target: 'products' });
    expect(r.status).toBe(502);
    const body = await r.json();
    expect(body).toEqual({ error: 'ingest_failed', code: 23, stage: 'export_page', page: 1 });
    const line = warn.mock.calls.flat().join(' ');
    expect(line).toContain('stage=export_page');
    expect(`${JSON.stringify(body)} ${line}`).not.toContain('do-not-log');
    expect(line).not.toMatch(/[?&](?:token|signature)=/);
    warn.mockRestore();
  });
  it('images target needs the catalogue and the multimodal embedder; no Redis lock -> refused', async () => {
    let base = await start({});
    expect(await (await ingest(base, { target: 'images' })).json()).toEqual({ error: 'catalogue_unconfigured' });
    await new Promise((r) => server!.close(r));
    server = null;
    const catalogue: CatalogueClient = { search: async () => [], exportPage: async () => ({ items: [], hasMore: false }) };
    base = await start({ searchDeps: { products: collectionSpecs(4, 4).envision_products, catalogue } });
    expect(await (await ingest(base, { target: 'images' })).json()).toEqual({ error: 'image_embedder_unconfigured' });
    await new Promise((r) => server!.close(r));
    server = null;
    base = await start({ semaphores: null });
    expect(await (await ingest(base, { target: 'policies', pages: [] })).json()).toEqual({ error: 'ingest_lock_unavailable' });
  });
  it('withIngestLease releases the lease after a run', async () => {
    const sem = createSemaphores(redis);
    expect(await withIngestLease(sem, 'ingest:t:c', 60_000, async () => 7)).toEqual({ status: 'ok', value: 7 });
    expect(await sem.count('ingest:t:c')).toBe(0);
  });
});

describe('ingest CLI (railway.ingest.toml)', () => {
  it('calls /internal/ingest per target with the bearer token, one receipt line each, never printing the token', async () => {
    const lines: string[] = [];
    const f = vi.fn(async (_u: string, init: RequestInit) => jsonResponse({ collection: JSON.parse(String(init.body)).target, points: 3 }));
    const code = await runIngestCli(
      { INGEST_BASE_URL: 'http://assistant.railway.internal:8787/', INTERNAL_INGEST_TOKEN: 'tok-secret-value', ENVISION_INGEST_TARGETS: 'products,images' },
      f as unknown as typeof fetch,
      (l) => lines.push(l),
      [],
    );
    expect(code).toBe(0);
    expect(f.mock.calls.map((c) => [c[0], JSON.parse(String(c[1].body)).target, (c[1].headers as Record<string, string>).authorization])).toEqual([
      ['http://assistant.railway.internal:8787/internal/ingest', 'products', 'Bearer tok-secret-value'],
      ['http://assistant.railway.internal:8787/internal/ingest', 'images', 'Bearer tok-secret-value'],
    ]);
    expect(lines).toHaveLength(2);
    expect(lines.join('\n')).not.toContain('tok-secret-value');
  });
  it('exit 1 on a 409 busy or a missing token', async () => {
    const f = async () => jsonResponse({ error: 'ingest_busy' }, 409);
    expect(await runIngestCli({ INGEST_BASE_URL: 'http://localhost:8787', INTERNAL_INGEST_TOKEN: 't', ENVISION_INGEST_TARGETS: 'products' }, f as unknown as typeof fetch, () => undefined, [])).toBe(1);
    expect(await runIngestCli({ INGEST_BASE_URL: 'http://localhost:8787' }, f as unknown as typeof fetch, () => undefined, [])).toBe(1);
  });
  it('railway.ingest.toml: 02:30 UTC cron running the built CLI', () => {
    const toml = readFileSync(join(__dirname, '..', 'railway.ingest.toml'), 'utf8');
    expect(toml).toMatch(/cronSchedule = "30 2 \* \* \*"/);
    expect(toml).toMatch(/startCommand = "node dist\/ingest-cli\.mjs"/);
    expect(toml).toMatch(/restartPolicyType = "never"/);
  });
});
