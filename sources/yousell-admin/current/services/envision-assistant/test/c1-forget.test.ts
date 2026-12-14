// Card C1 section 2: lifecycle. POST /assistant/forget erases the session (checkpoints of every
// epoch thread + pointer, log, claims, outcomes, rate keys, Langfuse traces by session id, LangSmith
// runs by correlation id); TTLs 30 min idle / 24 h absolute.
import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { toOtelTraceId } from '@/lib/telemetry/langfuse-otlp';
import { createServer, type ServiceDeps } from '../src/app';
import { loadConfig } from '../src/config';
import { buildGraph } from '../src/graph';
import { createRedisNonceStore, signAssertion } from '../src/http/assertion';
import { buildResultSet } from '../src/knowledge/result-contract';
import { sessionRateKeys } from '../src/lifecycle/forget';
import type { RedisClient } from '../src/redis/client';
import { createRedisRateStore } from '../src/redis/rate-store';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionIndex } from '../src/redis/session-index';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { jsonResponse, mockRedis, testConfig } from './helpers';

const SECRET = 'test-assertion-secret';
const SID = 'sess_forget_0123456789';
let redis: RedisClient;
let server: ReturnType<ReturnType<typeof createServer>['listen']>;
let base: string;
let saver: MemorySaver;
const traceCalls: Array<{ url: string; method: string; body: unknown }> = [];

function assertion(nonce: string, sid = SID) {
  return signAssertion(SECRET, { sid, consent: 'essential', trade_customer_id: null, exp: Math.floor(Date.now() / 1000) + 60, nonce });
}

async function start(opts: { langfuseStatus?: number; absoluteSec?: number } = {}) {
  const cfg = testConfig({
    LANGFUSE_HOST: 'https://lf.test',
    LANGFUSE_PUBLIC_KEY: 'pk-lf-test',
    LANGFUSE_SECRET_KEY: 'sk-lf-test',
    ...(opts.absoluteSec ? { ENVISION_SESSION_ABSOLUTE_SEC: String(opts.absoluteSec) } : {}),
  });
  const traceFetch = vi.fn(async (u: string, init: RequestInit = {}) => {
    traceCalls.push({ url: String(u), method: init.method ?? 'GET', body: init.body ? JSON.parse(String(init.body)) : null });
    const url = new URL(String(u));
    if (url.pathname === '/api/public/traces' && (init.method ?? 'GET') === 'GET') return jsonResponse({ data: [{ id: 'f'.repeat(32) }], meta: { totalPages: 1 } });
    if (url.pathname === '/api/public/traces') return jsonResponse({}, opts.langfuseStatus ?? 200);
    if (url.pathname === '/api/v1/sessions') return jsonResponse([{ id: 'proj-1', name: 'p' }]);
    if (url.pathname === '/api/v1/workspaces') return jsonResponse([{ id: 'ws-1' }]);
    return jsonResponse({}, 200);
  });
  saver = new MemorySaver();
  const spend = createSpendReservations(redis, { ceilingUsd: 1, reservationTtlSec: 60 });
  const graph = buildGraph(
    {
      cfg,
      guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
      llm: async () => {
        throw new Error('no llm');
      },
      spend,
      search: async (q) => ({ resultSet: buildResultSet(q, {}, [{ product_id: 'p1', match_type: 'keyword', evidence: {} }]), degraded: [] }),
      policySearch: async () => [],
    },
    saver,
  );
  const langsmith = createLangSmithWriter({ tracing: false, apiKey: 'ls-test-key', endpoint: 'https://ls.test', project: 'p', workspaceId: '' }, traceFetch as unknown as typeof fetch);
  const sessionLog = createSessionLog(redis, { idleTtlSec: cfg.session.idleTtlSec });
  const semaphores = createSemaphores(redis);
  const sessionIndex = createSessionIndex(redis, { idleTtlSec: cfg.session.idleTtlSec, absoluteTtlSec: cfg.session.absoluteTtlSec });
  const deps: ServiceDeps = {
    cfg,
    redis,
    rate: createRedisRateStore(redis),
    spend,
    sessionLog,
    semaphores,
    sessionIndex,
    nonces: createRedisNonceStore(redis),
    graph,
    langsmith,
    searchDeps: { products: { name: 'envision_products', dim: 4, sparse: true, indexes: [] } },
    qdrant: null,
    embedders: null,
    checkpointerKind: 'memory',
    guardReason: 'test',
    fetchFn: traceFetch as unknown as typeof fetch,
    forget: { redis, sessionLog, semaphores, sessionIndex, saver, langsmith, langfuse: cfg.langfuse, leaseMs: 30_000, fetchFn: traceFetch as unknown as typeof fetch },
  };
  server = createServer(deps).listen(0);
  await new Promise((r) => server.once('listening', r));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
  return deps;
}

const post = (path: string, body: unknown, nonce: string, sid = SID) =>
  fetch(`${base}${path}`, { method: 'POST', headers: { 'content-type': 'application/json', 'x-t2x-assertion': assertion(nonce, sid) }, body: JSON.stringify(body) });

beforeEach(async () => {
  redis = await mockRedis();
  traceCalls.length = 0;
});
afterEach(() => new Promise((r) => server.close(r)));

// ioredis-mock also lists its internal per-entry stream keys ("stream:<key>:<id>"); real Redis has
// only the stream key, which DEL removes with its entries (checked with XRANGE below).
// ioredis-mock also keeps an EMPTY sorted set after ZREM (real Redis deletes it): ignored here.
const sessionKeys = async () => {
  const keys = (await redis.keys('*')).filter((k) => k.includes(SID) && !k.startsWith('stream:'));
  const live: string[] = [];
  for (const k of keys) if ((await redis.type(k)) !== 'zset' || (await redis.zcard(k)) > 0) live.push(k);
  return live.sort();
};

describe('POST /assistant/forget', () => {
  it('erases checkpoints of every epoch thread, the log, claims, outcomes, rate keys and the index; deletes traces', async () => {
    await start();
    const t1 = await (await post('/assistant/turn', { message: 'netgear switch', event_id: 'e1' }, 'nonce-turn-00000001')).json();
    await post('/assistant/turn', { message: 'poe switch', event_id: 'e2' }, 'nonce-turn-00000002');
    expect((await saver.getTuple({ configurable: { thread_id: `${SID}#1`, checkpoint_ns: '' } }))).toBeDefined();
    expect((await sessionKeys()).length).toBeGreaterThan(5);

    const r = await post('/assistant/forget', {}, 'nonce-forget-0000001');
    expect(r.status).toBe(200);
    const body = await r.json();
    expect(body).toMatchObject({ forgotten: true, session_reset: true, traces: { langfuse: 'deleted', langsmith: 'deleted' } });
    expect(body.deleted.threads).toBeGreaterThanOrEqual(2);

    for (const t of [`${SID}#1`, `${SID}#2`]) expect(await saver.getTuple({ configurable: { thread_id: t, checkpoint_ns: '' } })).toBeUndefined();
    expect(await redis.xrange(`ea:sess:${SID}:log`, '-', '+')).toEqual([]);
    // log, seq, eids, outcomes, pointer, rate keys, lease, epoch and index are gone; only the born
    // tombstone stays (it keeps an expired sid refused, Codex C1 R1 #8).
    expect(await sessionKeys()).toEqual([`ea:sess:${SID}:born`]);
    for (const k of sessionRateKeys(SID)) expect(await redis.exists(k)).toBe(0);

    // Langfuse: listed by session id, deleted by trace id (own correlation ids + listing)
    const list = traceCalls.find((c) => c.method === 'GET' && c.url.includes('/api/public/traces'))!;
    expect(new URL(list.url).searchParams.get('sessionId')).toBe(SID);
    const del = traceCalls.find((c) => c.method === 'DELETE')!;
    expect((del.body as { traceIds: string[] }).traceIds).toEqual(expect.arrayContaining([toOtelTraceId(t1.correlation_id), 'f'.repeat(32)]));
    // LangSmith: runs deleted by trace id = correlation id (children share the trace id)
    const ls = traceCalls.find((c) => c.url.endsWith('/api/v1/runs/delete'))!;
    expect(ls.body).toMatchObject({ session_id: 'proj-1', trace_ids: expect.arrayContaining([t1.correlation_id]) });
  });

  it('a failed trace deletion answers 502 and keeps the index so a retry can finish it', async () => {
    await start({ langfuseStatus: 500 });
    await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000003');
    const r = await post('/assistant/forget', {}, 'nonce-forget-0000002');
    expect(r.status).toBe(502);
    expect(await r.json()).toEqual({ error: 'trace_delete_pending', traces: { langfuse: 'failed', langsmith: 'deleted' } });
    expect((await sessionKeys()).sort()).toEqual([`ea:sess:${SID}:born`, `ea:sess:${SID}:cids`, `ea:sess:${SID}:threads`]);
  });

  it('needs the assertion, refuses a body, and is busy while a turn holds the session', async () => {
    const deps = await start();
    expect((await fetch(`${base}/assistant/forget`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' })).status).toBe(401);
    expect((await post('/assistant/forget', { sid: 'someone_else_123' }, 'nonce-forget-0000003')).status).toBe(400);
    const lease = await deps.semaphores!.acquire(`turn:${SID}`, 1, 30_000);
    const r = await post('/assistant/forget', {}, 'nonce-forget-0000004');
    expect(r.status).toBe(409);
    await deps.semaphores!.release(lease!);
  });

  it('only the asserting session is erased', async () => {
    await start();
    const OTHER = 'sess_other_0123456789';
    await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000004', OTHER);
    await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000005');
    await post('/assistant/forget', {}, 'nonce-forget-0000005');
    expect((await redis.keys('*')).some((k) => k.includes(OTHER))).toBe(true);
    expect(await saver.getTuple({ configurable: { thread_id: `${OTHER}#1`, checkpoint_ns: '' } })).toBeDefined();
  });
});

describe('session TTLs (plan 12.1)', () => {
  it('defaults: 30 min idle, 24 h absolute; session keys expire on the idle TTL', async () => {
    const cfg = loadConfig({});
    expect(cfg.session).toMatchObject({ idleTtlSec: 1800, absoluteTtlSec: 86400 });
    await start();
    await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000006');
    const ttl = await redis.ttl(`ea:sess:${SID}:log`);
    expect(ttl).toBeGreaterThan(1700);
    expect(ttl).toBeLessThanOrEqual(1800);
    const idx = await redis.ttl(`ea:sess:${SID}:born`);
    expect(idx).toBeLessThanOrEqual(86400 + 86400); // born is a tombstone: absolute + 24 h
    for (const k of [`ea:sess:${SID}:cids`, `ea:sess:${SID}:threads`, `ea:sess:${SID}:out`]) {
      const t = await redis.ttl(k);
      expect(t).toBeGreaterThan(0);
      expect(t).toBeLessThanOrEqual(86400);
    }
  });
  it('a session older than the absolute limit is refused with session_reset', async () => {
    await start({ absoluteSec: 60 });
    await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000007');
    await redis.set(`ea:sess:${SID}:born`, String(Date.now() - 61_000));
    const r = await post('/assistant/turn', { message: 'netgear switch' }, 'nonce-turn-00000008');
    expect(r.status).toBe(401);
    expect(await r.json()).toEqual({ error: 'session_expired', session_reset: true });
  });
});
