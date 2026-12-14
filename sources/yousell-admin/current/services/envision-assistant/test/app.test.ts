import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { createInMemoryRateStore } from '@/lib/core/guardrails/rate-limiter';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { createServer, type ServiceDeps } from '../src/app';
import { buildGraph } from '../src/graph';
import { createRedisNonceStore, signAssertion } from '../src/http/assertion';
import { buildResultSet } from '../src/knowledge/result-contract';
import type { RedisClient } from '../src/redis/client';
import { createRedisRateStore } from '../src/redis/rate-store';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { mockRedis, testConfig } from './helpers';

const SECRET = 'test-assertion-secret';
let redis: RedisClient;
let server: ReturnType<ReturnType<typeof createServer>['listen']>;
let base: string;

function assertion(nonce: string, sid = 'sess_0123456789abcdef') {
  return signAssertion(SECRET, { sid, consent: 'essential', trade_customer_id: null, exp: Math.floor(Date.now() / 1000) + 60, nonce });
}

async function startWith(over: Partial<ServiceDeps> = {}) {
  const cfg = testConfig({ ENVISION_RATE_SESSION_PER_HOUR: '3' });
  const items = [{ product_id: 'p1', match_type: 'keyword' as const, evidence: {} }];
  const search = async (q: string) => ({ resultSet: buildResultSet(q, {}, items), degraded: [] as string[] });
  const spend = createSpendReservations(redis, { ceilingUsd: 1, reservationTtlSec: 60 });
  const graph = buildGraph(
    {
      cfg,
      guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
      llm: async () => { throw new Error('no llm in this test'); },
      spend,
      search,
      policySearch: async () => [],
    },
    new MemorySaver(),
  );
  const deps: ServiceDeps = {
    cfg,
    redis,
    rate: createRedisRateStore(redis),
    spend,
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800 }),
    semaphores: createSemaphores(redis),
    nonces: createRedisNonceStore(redis),
    graph,
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
    searchDeps: { products: { name: 'envision_products', dim: 4, sparse: true, indexes: [] } },
    qdrant: null,
    embedders: null,
    checkpointerKind: 'memory',
    guardReason: 'test',
    ...over,
  };
  server = createServer(deps).listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}

const post = (path: string, body: unknown, headers: Record<string, string> = {}) =>
  fetch(`${base}${path}`, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body) });

beforeEach(async () => {
  redis = await mockRedis();
});
afterEach(() => new Promise((r) => server.close(r)));

describe('HTTP API', () => {
  it('GET /health reports readiness without secret values', async () => {
    await startWith();
    const res = await fetch(`${base}/health`);
    const body = await res.json();
    expect(res.status).toBe(200);
    expect(body).toMatchObject({ ok: true, service: 'envision-assistant', ai_ready: true, redis: true, checkpointer: 'memory' });
    expect(JSON.stringify(body)).not.toContain(SECRET);
    expect(JSON.stringify(body)).not.toContain('test-ingest-token');
  });

  it('POST /assistant/turn: 401 without or with a bad assertion; 200 with a valid one; 401 on replay', async () => {
    await startWith();
    expect((await post('/assistant/turn', { message: 'WD80EFAX' })).status).toBe(401);
    expect((await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': 'v1.abc.def' })).status).toBe(401);
    const a = assertion('nonce_turn_000001');
    const ok = await post('/assistant/turn', { message: 'WD80EFAX', event_id: 'ev1', tab_id: 'tab1' }, { 'x-t2x-assertion': a });
    const body = await ok.json();
    expect(ok.status).toBe(200);
    expect(body).toMatchObject({ route: { kind: 'search', via: 'rules' }, seq: 1, result_set: { items: [{ product_id: 'p1', rank: 1 }] } });
    expect(body.correlation_id).toMatch(/^[0-9a-f-]{36}$/);
    const replay = await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': a });
    expect(replay.status).toBe(401);
    expect((await replay.json()).reason).toBe('replayed');
  });

  it('per-session rate limit returns 429 with Retry-After', async () => {
    await startWith();
    const codes: number[] = [];
    for (let i = 0; i < 4; i++) {
      const r = await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': assertion(`nonce_rate_00000${i}`) });
      codes.push(r.status);
      if (r.status === 429) expect(r.headers.get('retry-after')).toBe('600');
    }
    expect(codes).toEqual([200, 200, 200, 429]);
  });

  it('a stale filter change is rejected with 409', async () => {
    await startWith();
    await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': assertion('nonce_stale_00001') });
    await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': assertion('nonce_stale_00002') });
    const r = await post('/assistant/turn', { message: 'WD80EFAX', filters: { in_stock: true }, last_seen_seq: 1 }, { 'x-t2x-assertion': assertion('nonce_stale_00003') });
    expect(r.status).toBe(409);
    expect(await r.json()).toEqual({ error: 'stale_seq', current_seq: 2 });
  });

  it('a filter change without last_seen_seq is refused with 400; a duplicate event_id replays the stored outcome', async () => {
    await startWith();
    const bad = await post('/assistant/turn', { message: 'WD80EFAX', filters: { in_stock: true } }, { 'x-t2x-assertion': assertion('nonce_seqreq_0001') });
    expect(bad.status).toBe(400);
    expect(await bad.json()).toEqual({ error: 'last_seen_seq_required' });
    const a = await (await post('/assistant/turn', { message: 'WD80EFAX', event_id: 'ev_http_1' }, { 'x-t2x-assertion': assertion('nonce_dup_000001') })).json();
    const b = await (await post('/assistant/turn', { message: 'WD80EFAX', event_id: 'ev_http_1' }, { 'x-t2x-assertion': assertion('nonce_dup_000002') })).json();
    expect(b).toMatchObject({ duplicate: true, correlation_id: a.correlation_id, seq: a.seq });
  });

  it('AI fails closed (503) when the Redis stores are absent', async () => {
    await startWith({ redis: null, spend: null, sessionLog: null, semaphores: null, graph: null, rate: createInMemoryRateStore() });
    const r = await post('/assistant/turn', { message: 'WD80EFAX' }, { 'x-t2x-assertion': assertion('nonce_down_000001') });
    expect(r.status).toBe(503);
  });

  it('POST /search requires the assertion and returns the result contract', async () => {
    await startWith();
    expect((await post('/search', { query: '8tb nas' })).status).toBe(401);
    const r = await post('/search', { query: '8tb nas', filters: { in_stock: true } }, { 'x-t2x-assertion': assertion('nonce_search_00001') });
    const body = await r.json();
    expect(r.status).toBe(200);
    expect(Object.keys(body).sort()).toEqual(['degraded', 'filters', 'generated_at', 'items', 'query', 'result_set_id', 'version']);
    expect(body.degraded).toEqual(['engine_unconfigured', 'semantic_unconfigured']);
  });

  it('POST /internal/ingest requires the ingest token', async () => {
    await startWith();
    expect((await post('/internal/ingest', { target: 'products' })).status).toBe(401);
    expect((await post('/internal/ingest', { target: 'products' }, { authorization: 'Bearer wrong' })).status).toBe(401);
    const r = await post('/internal/ingest', { target: 'products' }, { authorization: 'Bearer test-ingest-token' });
    expect(r.status).toBe(503);
    expect(await r.json()).toEqual({ error: 'knowledge_store_unconfigured' });
  });
});
