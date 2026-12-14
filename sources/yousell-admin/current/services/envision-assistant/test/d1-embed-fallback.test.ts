// D1 (live finding 2026-11-14): Voyage 429s ("You have not yet added your payment method", 3 RPM /
// 10K TPM) during the nightly ingest made every policy answer degrade to "I cannot confirm". A failed
// query embedding is now treated like unfunded (sparse/BM25 only), and query embeddings share the
// account pacer through deadline-aware admission with a reserved query RPM (BACKLOG item 6, closed).
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import type { RouteResult } from '@/lib/ai/multi-llm-router';
import { policySearchFor } from '../src/app';
import { loadConfig } from '../src/config';
import { buildGraph, turnInput, type GraphDeps, type TurnStateT } from '../src/graph';
import type { EnvisionEmbedders } from '../src/knowledge/embedder';
import type { QdrantContext } from '../src/knowledge/qdrant';
import { createPacer, pacedDenseEmbedder, QUERY_BACKOFF, VoyageError } from '../src/knowledge/voyage-pacing';
import type { RedisClient } from '../src/redis/client';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { jsonResponse, mockRedis, testConfig } from './helpers';

const URL_RETURNS = 'https://envision-connect.com/returns-policy/';
const CHUNK = 'Returns are accepted within 14 days of delivery if the goods are unused and in their original packaging.';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

/** Qdrant fake: answers sparse (bm25) queries with one policy chunk; records which vectors were used. */
function qdrant() {
  const used: string[] = [];
  const fetchFn = vi.fn(async (_u: string, init: RequestInit = {}) => {
    const body = init.body ? (JSON.parse(String(init.body)) as { using?: string }) : {};
    used.push(String(body.using));
    if (body.using !== 'bm25') return jsonResponse({ result: { points: [] } });
    return jsonResponse({
      result: {
        points: [
          { id: 'c1', score: 3.2, payload: { tenant_id: 'envision-connect', client_id: 'envision-connect', product_id: 'policy:/returns-policy/', source: 'policy-page', kind: 'other', summary: CHUNK, url: URL_RETURNS, metadata: { heading: 'Returns' } } },
        ],
      },
    });
  });
  const ctx: QdrantContext = { url: 'https://q.test', apiKey: 'k', tenantId: 'envision-connect', fetchFn: fetchFn as unknown as typeof fetch };
  return { ctx, used };
}

const embeddersWith = (embed: (q: string) => Promise<number[]>): EnvisionEmbedders => ({
  document: { name: 'voyage:voyage-3.5-lite:document', dim: 4, embed },
  query: { name: 'voyage:voyage-3.5-lite:query', dim: 4, embed },
  model: 'voyage-3.5-lite',
  dim: 4,
  kind: 'voyage',
});
const funded = { run: async <T,>(_u: number, fn: () => Promise<T>) => ({ funded: true as const, value: await fn() }) };

describe('policy search: a failed query embedding degrades to sparse-only, never to "cannot confirm"', () => {
  it.each([
    ['Voyage 429 (no payment method)', () => Promise.reject(new Error('Voyage 429: {"detail":"You have not yet added your payment method"}'))],
    ['deferred Retry-After', () => Promise.reject(new VoyageError('voyage_429_deferred', 429))],
    ['query admission budget', () => Promise.reject(new VoyageError('voyage_query_budget', null))],
    ['network', () => Promise.reject(new TypeError('fetch failed'))],
  ])('%s -> cited sparse hits + policy_dense_unavailable', async (_name, fail) => {
    const q = qdrant();
    const search = policySearchFor(q.ctx, embeddersWith(fail as () => Promise<number[]>), 4, funded, 0.06);
    const r = await search('what is your returns policy?');
    expect(r.degraded).toEqual(['policy_dense_unavailable']);
    expect(r.hits).toEqual([{ url: URL_RETURNS, heading: 'Returns', text: CHUNK }]);
    expect(q.used).toEqual(['bm25']); // no dense query was sent
  });

  it('end to end through the policy node: the answer is cited from the sparse hit', async () => {
    const q = qdrant();
    const policySearch = policySearchFor(q.ctx, embeddersWith(() => Promise.reject(new Error('Voyage 429: rate limit'))), 4, funded, 0.06);
    const llm = vi.fn(async (): Promise<RouteResult> => ({
      text: `Returns are accepted "within 14 days of delivery" [${URL_RETURNS}].`,
      provider: 'groq',
      model: 'openai/gpt-oss-120b',
      latencyMs: 1,
      tokensIn: 10,
      tokensOut: 10,
      fallbackUsed: false,
      attempts: 1,
    }));
    const deps: GraphDeps = {
      cfg: testConfig(),
      guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 't' },
      llm,
      spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
      search: async () => {
        throw new Error('not used');
      },
      policySearch,
    };
    const s = (await buildGraph(deps, new MemorySaver()).invoke(turnInput('c', 'returns policy'), { configurable: { thread_id: 'p1' } })) as TurnStateT;
    expect(s.route_decision?.kind).toBe('policy');
    expect(s.citations).toEqual([URL_RETURNS]);
    expect(s.final).toBe(`Our published policy says: "${CHUNK}" [${URL_RETURNS}]`);
    expect(s.degraded).toContain('policy_dense_unavailable');
    expect(s.degraded).not.toContain('policy_kb');
  });

  it('a working embedding still uses dense + sparse, with no degraded reason', async () => {
    const q = qdrant();
    const r = await policySearchFor(q.ctx, embeddersWith(async () => [0.1, 0.2, 0.3, 0.4]), 4, funded, 0.06)('returns');
    expect(r.degraded).toEqual([]);
    expect(q.used.sort()).toEqual(['bm25', 'dense']);
  });
});

describe('query admission on the shared Voyage pacer (BACKLOG item 6)', () => {
  it('ingest leaves the reserved query RPM free; a query is admitted at once while ingest waits', async () => {
    let now = 0;
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (now += ms) });
    await p.acquire(3000);
    await p.acquire(3000); // ingest lane full (2 RPM)
    const before = now;
    expect(await p.admit!(10, 1500)).toBe(true); // the reserved slot
    expect(now).toBe(before);
    const third = p.acquire(3000); // ingest waits for the window
    await third;
    expect(now).toBeGreaterThanOrEqual(60_000);
  });

  it('when the window cannot take a query within the budget it is skipped at once, booking nothing', async () => {
    let now = 0;
    const slept: number[] = [];
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (slept.push(ms), (now += ms)) });
    for (let i = 0; i < 3; i++) expect(await p.admit!(10, 1500)).toBe(true);
    expect(await p.admit!(10, 1500)).toBe(false); // next slot is ~60 s away
    expect(slept).toEqual([]); // no waiting past the budget
    now += 59_995;
    expect(await p.admit!(10, 1500)).toBe(true); // within 1.5 s of the slot: waits briefly, then admitted
    expect(slept.length).toBe(1);
    expect(slept[0]).toBeLessThanOrEqual(1500);
  });

  it('a paced query embedder skips Voyage (voyage_query_budget, no call) and policy search goes sparse', async () => {
    let now = 0;
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (now += ms) });
    for (let i = 0; i < 3; i++) await p.admit!(10, 1500);
    const inner = vi.fn(async () => [0.1, 0.2, 0.3, 0.4]);
    const query = pacedDenseEmbedder({ name: 'voyage:voyage-3.5-lite:query', dim: 4, embed: inner }, { policy: QUERY_BACKOFF, pacer: p, admission: { maxWaitMs: 1500 } });
    await expect(query.embed('returns')).rejects.toMatchObject({ code: 'voyage_query_budget' });
    expect(inner).not.toHaveBeenCalled();
    const q = qdrant();
    const r = await policySearchFor(q.ctx, { ...embeddersWith(inner), query }, 4, funded, 0.06)('returns policy');
    expect(r.degraded).toEqual(['policy_dense_unavailable']);
    expect(r.hits[0].url).toBe(URL_RETURNS);
  });

  it('config: ENVISION_QUERY_EMBED_WAIT_MS default 1500, ENVISION_QUERY_RESERVED_RPM default 1', () => {
    expect(loadConfig({}).embed).toMatchObject({ queryWaitMs: 1500, queryReservedRpm: 1 });
    expect(loadConfig({ ENVISION_QUERY_EMBED_WAIT_MS: '500', ENVISION_QUERY_RESERVED_RPM: '0' }).embed).toMatchObject({ queryWaitMs: 500, queryReservedRpm: 0 });
  });
  it('no reservation when rpm does not exceed it (ingest keeps the whole window)', async () => {
    let now = 0;
    const p = createPacer({ tpm: 9000, rpm: 1, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (now += ms) });
    await p.acquire(3000);
    expect(now).toBe(0);
  });
});

/** Virtual time: sleep() registers a timer; run() advances to the earliest timer until `until`. */
function virtualClock() {
  let now = 0;
  const timers: Array<{ at: number; resolve: () => void }> = [];
  const sleep = (ms: number) => new Promise<void>((resolve) => timers.push({ at: now + ms, resolve }));
  const flush = async () => {
    for (let i = 0; i < 50; i++) await Promise.resolve();
  };
  return {
    clock: () => now,
    sleep,
    async run(until: number) {
      for (;;) {
        await flush();
        timers.sort((a, b) => a.at - b.at);
        const t = timers.shift();
        if (!t || t.at > until) break;
        now = Math.max(now, t.at);
        t.resolve();
      }
    },
  };
}

describe('Codex D1 R1: per-lane fairness and deadline re-check', () => {
  it('sustained traffic: a query every 20 s for 20 minutes while ingest makes steady progress', async () => {
    const v = virtualClock();
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: v.clock, sleep: v.sleep });
    let stop = false;
    let ingested = 0;
    const admitted: boolean[] = [];
    void (async () => {
      while (!stop) {
        await p.acquire(3000);
        if (!stop) ingested++;
      }
    })();
    void (async () => {
      for (let k = 0; k < 60; k++) {
        await v.sleep(20_000);
        admitted.push(await p.admit!(10, 1500));
      }
    })();
    await v.run(20 * 60_000);
    stop = true;
    // ingest keeps its guaranteed 2 RPM; queries keep their reserved 1 RPM (the rest go sparse at once)
    expect(ingested).toBeGreaterThanOrEqual(38);
    expect(admitted.length).toBeGreaterThanOrEqual(59);
    expect(admitted.filter(Boolean).length).toBeGreaterThanOrEqual(19);
    expect(admitted.filter(Boolean).length + ingested).toBeLessThanOrEqual(3 * 21); // account RPM held
  });

  it('queries may burst into ingest capacity only while no ingest request is waiting', async () => {
    let now = 0;
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (now += ms) });
    expect(await p.admit!(10, 0)).toBe(true);
    expect(await p.admit!(10, 0)).toBe(true); // burst: nobody waiting
    await p.acquire(3000); // ingest still gets its slot inside the account limit
    expect(now).toBe(0);
  });

  it('timer overshoot: a wake-up after the deadline refuses instead of booking late', async () => {
    let now = 0;
    const p = createPacer({ tpm: 9000, rpm: 3, reservedQueryRpm: 1, clock: () => now, sleep: async (ms) => void (now += ms + 5000) });
    for (let i = 0; i < 3; i++) expect(await p.admit!(10, 0)).toBe(true);
    now = 59_995;
    const t0 = now;
    expect(await p.admit!(10, 1500)).toBe(false); // the slot frees at ~60 001, but the timer fires 5 s late
    expect(now - t0).toBeGreaterThan(1500);
    now = 60_000 + 60_000; // every entry gone: nothing was booked by the refused call
    for (let i = 0; i < 3; i++) expect(await p.admit!(10, 0)).toBe(true);
  });
});
