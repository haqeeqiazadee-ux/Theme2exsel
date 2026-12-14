// Codex C1 round 1 (REJECT, 16 findings): one test per fix, including Codex's own probes
// (S:/q/envision-build/c1qa/probes.ts, lifecycle-probes.ts) turned into assertions of the fixed
// behaviour. Offline: Redis is ioredis-mock, every external call is a fake.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { visualFixture, type ImageCase, type ImageManifest } from '../eval/cases';
import { buildGraph, stripImageBytes, turnInput, type GraphDeps } from '../src/graph';
import { isPrivateIngestHost, runIngestCli } from '../src/ingest-cli';
import type { CatalogueClient } from '../src/knowledge/catalogue-client';
import { ingestCatalogue } from '../src/knowledge/ingest';
import { withIngestLease } from '../src/knowledge/ingest-lease';
import { collectionSpecs, type QdrantContext } from '../src/knowledge/qdrant';
import { buildResultSet } from '../src/knowledge/result-contract';
import {
  createPacer,
  DOCUMENT_BACKOFF,
  noteVoyageRetryAfter,
  pacedDenseEmbedder,
  pacedImageEmbedder,
  QUERY_BACKOFF,
  requestBudget,
  withVoyageBackoff,
  type AttemptFunding,
} from '../src/knowledge/voyage-pacing';
import { forgetSession, type ForgetDeps } from '../src/lifecycle/forget';
import type { RedisClient } from '../src/redis/client';
import { createSemaphores, type SemaphoreLease, type Semaphores } from '../src/redis/semaphore';
import { createSessionIndex, retainedSessionKeys, TOMBSTONE_SEC } from '../src/redis/session-index';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { deleteLangfuseTraces } from '../src/tracing/langfuse';
import { runInTurnContext } from '../src/turn-context';
import { jsonResponse, mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** A semaphore fake whose lease is lost on the first renewal (Codex probe shape). */
function losingSemaphores(): Semaphores & { renewCalls: number } {
  const lease: SemaphoreLease = { name: 't', holder: 'a', epoch: 1, expiresAt: Date.now() + 1000 };
  let live = true;
  const s = {
    renewCalls: 0,
    acquire: async () => lease,
    renew: async () => {
      s.renewCalls++;
      live = false;
      return null;
    },
    held: async () => live,
    fence: () => ({ key: 'k', holder: 'a', now: Date.now() }),
    release: async () => undefined,
    count: async () => 0,
  };
  return s;
}

describe('R1 #1 ingest lease: fenced writes, no reconcile after loss', () => {
  it('Codex probe ingest_lease_loss: a write after the lost renewal is refused', async () => {
    const sem = losingSemaphores();
    let writes = 0;
    const outcome = await withIngestLease(sem, 't', 12, async (guard) => {
      await sleep(25);
      await guard.assertOwner(); // the fence every upsert batch and reconcile runs
      writes++;
      return 'write and reconcile happened';
    });
    expect(sem.renewCalls).toBeGreaterThan(0);
    expect(outcome).toEqual({ status: 'lease_lost' });
    expect(writes).toBe(0);
  });
  it('real ingest: after the lease is lost, no further upsert batch and no reconcile delete', async () => {
    const calls: string[] = [];
    const f = vi.fn(async (u: string, init: RequestInit = {}) => {
      const path = new URL(u).pathname;
      calls.push(`${init.method ?? 'GET'} ${path}`);
      if (path.endsWith('/points/scroll')) return jsonResponse({ result: { points: [{ id: 'old', payload: {} }] } });
      return jsonResponse({ result: { status: 'ok' } });
    });
    let page = 0;
    const catalogue: CatalogueClient = {
      search: async () => [],
      exportPage: async () => ({ items: [{ product_id: String(++page), title: `P${page}`, category_ids: [] }], hasMore: page < 3 }),
    };
    let owned = 2; // the lease survives two fence checks, then is gone
    const guard = { signal: new AbortController().signal, assertOwner: vi.fn(async () => { if (owned-- <= 0) throw Object.assign(new Error('lost'), { code: 'lease_lost' }); }) };
    const ctx: QdrantContext = { url: 'https://q.test', apiKey: 'k', tenantId: 't', fetchFn: f as unknown as typeof fetch };
    await expect(
      ingestCatalogue({ ctx, spec: collectionSpecs(4, 4).envision_products, catalogue, embedder: { name: 'd', dim: 4, embed: async () => [0, 0, 0, 1] }, embedModel: 'm', guard }),
    ).rejects.toThrow('lost');
    expect(calls.filter((c) => c === 'PUT /collections/envision_products/points')).toHaveLength(2);
    expect(calls.some((c) => c.includes('/points/scroll') || c.includes('/points/delete'))).toBe(false);
  });
  it('the lease signal reaches outbound requests through the turn context', async () => {
    const sem = createSemaphores(redis);
    let seen: AbortSignal | undefined;
    await withIngestLease(sem, 'ingest:t:c', 60_000, async () => {
      const { currentTurnContext } = await import('../src/turn-context');
      seen = currentTurnContext()?.signal;
    });
    expect(seen).toBeInstanceOf(AbortSignal);
  });
});

function forgetDeps(over: Partial<ForgetDeps> & { semaphores: Semaphores }): ForgetDeps {
  return {
    redis: { get: async () => 0, del: async () => 0 } as unknown as RedisClient,
    sessionIndex: { read: async () => ({ threadIds: [], correlationIds: [] }), erase: async () => undefined } as never,
    sessionLog: { committedThread: async () => null, erase: async () => undefined } as never,
    saver: null,
    langfuse: { host: '', publicKey: '', secretKey: '' },
    langsmith: { deleteTraces: async () => ({ status: 'deleted', count: 0 }) } as never,
    leaseMs: 120_000,
    ...over,
  };
}

describe('R1 #2 and #3 forget: owner-scoped release only, heartbeat, fenced steps', () => {
  it("Codex probe forget_successor_lease_deleted: a successor's lease key is never deleted", async () => {
    let newOwner = false;
    let deletedSuccessor = false;
    const sem = {
      acquire: async () => ({ name: 'turn:session123', holder: 'old', epoch: 1, expiresAt: 0 }),
      renew: async (l: SemaphoreLease) => l,
      held: async () => true,
      fence: () => ({ key: 'k', holder: 'old', now: 0 }),
      count: async () => 0,
      release: async () => {
        newOwner = true;
      },
    };
    const r = {
      get: async () => 0,
      del: async (...ks: string[]) => {
        if (newOwner && ks.includes('ea:sem:turn:session123')) deletedSuccessor = true;
        return 0;
      },
    };
    await forgetSession(forgetDeps({ semaphores: sem, redis: r as unknown as RedisClient }), 'session123');
    expect(newOwner).toBe(true);
    expect(deletedSuccessor).toBe(false);
    expect(readFileSync(join(__dirname, '..', 'src', 'lifecycle', 'forget.ts'), 'utf8')).not.toMatch(/del\(`\$\{keyPrefix\(\)\}:sem:\$\{leaseName\}`\)/);
  });
  it('a long erasure renews the lease (same heartbeat as a turn)', async () => {
    const sem = createSemaphores(redis);
    const renew = vi.spyOn(sem, 'renew');
    const saver = { deleteThread: vi.fn(async () => sleep(40)) } as unknown as ForgetDeps['saver'];
    const idx = { read: async () => ({ threadIds: ['s1#1', 's1#2', 's1#3'], correlationIds: [] }), erase: async () => undefined } as never;
    const out = await forgetSession(forgetDeps({ semaphores: sem, saver, sessionIndex: idx, redis, leaseMs: 60 }), 'sess_renew_000000001');
    expect(out.kind).toBe('done');
    expect(renew).toHaveBeenCalled();
  });
  it('lease lost mid-erasure: it stops (no log erase, no trace delete) and reports lease_lost', async () => {
    const sem = losingSemaphores();
    const erase = vi.fn(async () => undefined);
    const traces = vi.fn(async () => ({ status: 'deleted' as const, count: 0 }));
    const saver = { deleteThread: vi.fn(async () => sleep(30)) } as unknown as ForgetDeps['saver'];
    const out = await forgetSession(
      forgetDeps({
        semaphores: sem,
        saver,
        leaseMs: 15,
        sessionIndex: { read: async () => ({ threadIds: ['a#1', 'a#2', 'a#3'], correlationIds: [] }), erase: async () => undefined } as never,
        sessionLog: { committedThread: async () => null, erase } as never,
        langsmith: { deleteTraces: traces } as never,
      }),
      'sess_lost_00000001',
    );
    expect(out).toEqual({ kind: 'lease_lost' });
    expect(erase).not.toHaveBeenCalled();
    expect(traces).not.toHaveBeenCalled();
  });
});

describe('R1 #5 and #7: every attempt is paced and funded; image tokens counted; batches split', () => {
  const funding = () => {
    const runs: number[] = [];
    const f: AttemptFunding = {
      run: async <T,>(usd: number, fn: () => Promise<T>) => {
        runs.push(usd);
        return { funded: true as const, value: await fn() };
      },
    };
    return { f, runs };
  };
  it('Codex probe retry_pacing: three attempts, three bookings and three reservations', async () => {
    let attempts = 0;
    const bookings: number[] = [];
    const { f, runs } = funding();
    const inner = { name: 'test', dim: 1, embed: async () => [1], embedBatch: async () => (++attempts < 3 ? Promise.reject(new Error('Voyage 500: failed')) : [[1]]) };
    await pacedDenseEmbedder(inner, { pacer: { tpm: 9000, rpm: 3, acquire: async (t) => void bookings.push(t) }, policy: DOCUMENT_BACKOFF, sleep: async () => undefined, funding: () => f, pricePerM: 0.06 }).embedBatch!(['test']);
    expect(attempts).toBe(3);
    expect(bookings).toEqual([3, 3, 3]);
    expect(runs).toHaveLength(3);
  });
  it('Codex probe image_tpm_booking: an image books tokensPerImage; 5 images split to the per-request budget', async () => {
    const bookings: number[] = [];
    const { f, runs } = funding();
    const seen: number[] = [];
    const e = pacedImageEmbedder(
      { name: 'im', dim: 1, embedImages: async (imgs) => (seen.push(imgs.length), imgs.map(() => [1])) },
      { pacer: { tpm: 9000, rpm: 3, acquire: async (t) => void bookings.push(t) }, policy: DOCUMENT_BACKOFF, tokensPerImage: 1500, funding: () => f, pricePerM: 0.36 },
    );
    const out = await e.embedImages(Array.from({ length: 5 }, (_, i) => ({ kind: 'url' as const, url: `https://s.test/${i}.jpg` })));
    expect(out).toHaveLength(5);
    expect(seen).toEqual([2, 2, 1]); // 9000/3 = 3000 tokens per request = 2 images
    expect(bookings).toEqual([3000, 3000, 1500]);
    expect(runs.map((u) => Number(u.toFixed(8)))).toEqual([0.00108, 0.00108, 0.00054]);
  });
  it('no reservation possible -> voyage_unfunded and no paid call', async () => {
    const inner = vi.fn(async () => [[1]]);
    const e = pacedImageEmbedder({ name: 'im', dim: 1, embedImages: inner }, { policy: DOCUMENT_BACKOFF, tokensPerImage: 1500, funding: () => undefined });
    await expect(e.embedImages([{ kind: 'url', url: 'https://s.test/a.jpg' }])).rejects.toMatchObject({ code: 'voyage_unfunded' });
    expect(inner).not.toHaveBeenCalled();
  });
  it('a ceiling refusal from the real spend reservation stops the image ingest call', async () => {
    const spend = createSpendReservations(redis, { ceilingUsd: 0.000001, reservationTtlSec: 60 });
    const { createRetrievalFunding } = await import('../src/knowledge/funding');
    const fund = createRetrievalFunding(spend);
    const inner = vi.fn(async () => [[1]]);
    const e = pacedImageEmbedder({ name: 'im', dim: 1, embedImages: inner }, { policy: DOCUMENT_BACKOFF, tokensPerImage: 1500, funding: () => fund, pricePerM: 0.36 });
    await expect(e.embedImages([{ kind: 'url', url: 'https://s.test/a.jpg' }])).rejects.toMatchObject({ code: 'voyage_unfunded' });
    expect(inner).not.toHaveBeenCalled();
  });
  it('oversized input: no empty-window bypass; a text is cut to the per-request budget', async () => {
    const p = createPacer({ tpm: 9000, rpm: 3, sleep: async () => undefined });
    await expect(p.acquire(9001)).rejects.toMatchObject({ code: 'voyage_request_exceeds_tpm' });
    const got: string[][] = [];
    const e = pacedDenseEmbedder({ name: 'd', dim: 1, embed: async () => [1], embedBatch: async (t) => (got.push(t), t.map(() => [1])) }, { pacer: p, policy: DOCUMENT_BACKOFF });
    await e.embedBatch!(['x'.repeat(50_000)]);
    expect(Math.ceil(got[0][0].length / 3) + 1).toBeLessThanOrEqual(requestBudget(p));
    expect(() => pacedImageEmbedder({ name: 'im', dim: 1, embedImages: async () => [] }, { pacer: p, policy: DOCUMENT_BACKOFF, tokensPerImage: 10_000 })).toThrow(/exceeds/);
  });
});

describe('R1 #6 Retry-After honoured in full', () => {
  it('Codex probe retry_after_120_seconds: ingest waits the full 120 s', async () => {
    const delays: number[] = [];
    let n = 0;
    noteVoyageRetryAfter('120');
    await withVoyageBackoff(async () => (n++ === 0 ? Promise.reject(new Error('Voyage 429: rate limit')) : 1), DOCUMENT_BACKOFF, { sleep: async (ms) => void delays.push(ms), random: () => 0 });
    expect(delays).toEqual([120_000]);
  });
  it('a hint longer than the caller can wait fails with voyage_429_deferred (never retried early)', async () => {
    const delays: number[] = [];
    noteVoyageRetryAfter('120');
    await expect(withVoyageBackoff(async () => Promise.reject(new Error('Voyage 429: x')), QUERY_BACKOFF, { sleep: async (ms) => void delays.push(ms) })).rejects.toMatchObject({
      code: 'voyage_429_deferred',
    });
    noteVoyageRetryAfter('10');
    await expect(
      withVoyageBackoff(async () => Promise.reject(new Error('Voyage 429: x')), DOCUMENT_BACKOFF, { sleep: async (ms) => void delays.push(ms), deadlineAt: Date.now() + 5_000 }),
    ).rejects.toMatchObject({ code: 'voyage_429_deferred' });
    expect(delays).toEqual([]);
  });
});

describe('R1 #8 absolute retention', () => {
  it('every retained key is capped at born + 24 h; the born key is a tombstone of 24 h beyond', async () => {
    let now = Date.parse('2026-11-14T00:00:00Z');
    const idx = createSessionIndex(redis, { idleTtlSec: 1800, absoluteTtlSec: 86400, retainSec: 2160, clock: () => now });
    const sid = 'sess_abs_0000000001';
    expect(await idx.admit(sid)).toBe('ok');
    expect(await redis.ttl(idx.keys(sid).born)).toBe(86400 + TOMBSTONE_SEC);
    now += 23 * 3600 * 1000; // 1 h left
    for (const k of retainedSessionKeys(sid)) await redis.set(k, '1', 'EX', 7200);
    await idx.capRetention(sid);
    for (const k of retainedSessionKeys(sid)) {
      const t = await redis.pttl(k);
      expect(t).toBeGreaterThan(0);
      expect(t).toBeLessThanOrEqual(3600 * 1000);
    }
  });
  it('a turn is refused once its checkpoints could outlive the limit, and an expired sid stays refused', async () => {
    let now = Date.parse('2026-11-14T00:00:00Z');
    const idx = createSessionIndex(redis, { idleTtlSec: 1800, absoluteTtlSec: 86400, retainSec: 2160, clock: () => now });
    const sid = 'sess_abs_0000000002';
    expect(await idx.admit(sid)).toBe('ok');
    now += (86400 - 2160) * 1000 - 1000;
    expect(await idx.admit(sid)).toBe('ok');
    now += 2000;
    expect(await idx.admit(sid)).toBe('expired'); // 36 min before the limit: checkpoints would outlive it
    now += 30 * 3600 * 1000; // past the limit, born tombstone still there
    expect(await idx.admit(sid)).toBe('expired');
  });
});

describe('R1 #9 image bytes never enter checkpointed state', () => {
  it('the photo is read from the turn context; no checkpoint contains it', async () => {
    const PHOTO = `data:image/jpeg;base64,${'QUJD'.repeat(50)}`;
    const imageSearch = vi.fn(async () => ({ resultSet: buildResultSet('[image]', {}, []), confidence: 'none' as const, degraded: [] as string[], texts: new Map<string, string>() }));
    const saver = new MemorySaver();
    const deps: GraphDeps = {
      cfg: testConfig(),
      guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 't' },
      llm: async () => {
        throw new Error('no');
      },
      spend: createSpendReservations(redis, { ceilingUsd: 1, reservationTtlSec: 60 }),
      search: async (q, f) => ({ resultSet: buildResultSet(q, f, []), degraded: [] }),
      policySearch: async () => [],
      imageSearch,
    };
    const g = buildGraph(deps, saver);
    await runInTurnContext({ signal: new AbortController().signal, fence: async () => undefined, imageB64: PHOTO }, () =>
      g.invoke(turnInput('c', '', { image: { ocr_text: 'X', image_b64: PHOTO } }), { configurable: { thread_id: 'img-1' } }),
    );
    expect(imageSearch).toHaveBeenCalledWith({ ocr_text: 'X', image_b64: PHOTO });
    const stored = JSON.stringify((saver as unknown as { storage: unknown }).storage, (_k, v) => (v instanceof Uint8Array ? Buffer.from(v).toString('utf8') : v));
    expect(stored).not.toContain('QUJDQUJD');
    expect(stripImageBytes({ barcodes: ['1'], image_b64: PHOTO })).toEqual({ barcodes: ['1'] });
  });
});

describe('R1 #12 visual eval fixtures', () => {
  const manifest = JSON.parse(readFileSync(join(__dirname, '..', 'eval', 'fixtures', 'images', 'manifest.json'), 'utf8')) as ImageManifest;
  const cases = (JSON.parse(readFileSync(join(__dirname, '..', 'eval', 'image-cases.json'), 'utf8')).cases as ImageCase[]).filter((c) => c.category === 'visual');
  it('the manifest names one file per visual case, for the product the case expects', () => {
    expect(Object.keys(manifest.cases).sort()).toEqual(cases.map((c) => c.id).sort());
    for (const c of cases) expect(manifest.cases[c.id].product_id).toBe(c.expect.product);
  });
  it('missing file, hash mismatch and the happy path', () => {
    const c = cases[0];
    const m: ImageManifest = { cases: { [c.id]: { product_id: c.expect.product!, file: `${c.id}.jpg`, sha256: 'abc' } } };
    expect(visualFixture(c, m, () => null, () => 'abc')).toEqual({ ok: false, error: 'image fixture missing' });
    expect(visualFixture(c, m, () => Buffer.from('x'), () => 'def')).toEqual({ ok: false, error: 'image fixture sha256 mismatch' });
    expect(visualFixture(c, { cases: { [c.id]: { ...m.cases[c.id], sha256: null } } }, () => Buffer.from('x'), () => 'abc').ok).toBe(false);
    expect(visualFixture(c, m, () => Buffer.from('x'), () => 'abc').ok).toBe(true);
  });
});

describe('R1 #14 Langfuse pagination', () => {
  const lf = { host: 'https://lf.test', publicKey: 'p', secretKey: 's' };
  const pager = (total: number) => {
    let pages = 0;
    let deleted = 0;
    const f = async (_u: string, i: RequestInit = {}) => {
      if (i.method === 'DELETE') {
        deleted += JSON.parse(String(i.body)).traceIds.length;
        return Response.json({});
      }
      pages++;
      return Response.json({ data: [{ id: String(pages) }], meta: { totalPages: total } });
    };
    return { f: f as unknown as typeof fetch, stats: () => ({ pages, deleted }) };
  };
  it('Codex probe langfuse_21_pages: all 21 pages listed and deleted', async () => {
    const p = pager(21);
    expect(await deleteLangfuseTraces(lf, 'session123', [], p.f)).toEqual({ status: 'deleted', count: 21 });
    expect(p.stats()).toEqual({ pages: 21, deleted: 21 });
  });
  it('more pages than the cap: partial, never deleted; forget keeps its pending state', async () => {
    const p = pager(21);
    expect(await deleteLangfuseTraces(lf, 'session123', [], p.f, 20)).toEqual({ status: 'partial', count: 20, code: 'langfuse_listing_incomplete' });
    const erase = vi.fn(async () => undefined);
    const out = await forgetSession(
      forgetDeps({
        semaphores: createSemaphores(redis),
        redis,
        langfuse: lf,
        fetchFn: pager(1000).f,
        sessionIndex: { read: async () => ({ threadIds: [], correlationIds: [] }), erase } as never,
      }),
      'sess_partial_000001',
    );
    expect(out).toMatchObject({ kind: 'trace_pending', langfuse: { status: 'partial' } });
    expect(erase).not.toHaveBeenCalled();
  });
});

describe('R1 #15 ingest CLI: private destination only', () => {
  it('*.railway.internal and localhost pass; a public host is refused unless --allow-public', async () => {
    expect(isPrivateIngestHost('assistant.railway.internal')).toBe(true);
    expect(isPrivateIngestHost('localhost')).toBe(true);
    expect(isPrivateIngestHost('envision-assistant.up.railway.app')).toBe(false);
    const f = vi.fn(async () => jsonResponse({ ok: true }));
    const lines: string[] = [];
    const env = { INGEST_BASE_URL: 'https://envision-assistant.up.railway.app', INTERNAL_INGEST_TOKEN: 'secret-token' };
    expect(await runIngestCli(env, f as unknown as typeof fetch, (l) => lines.push(l), [])).toBe(1);
    expect(f).not.toHaveBeenCalled();
    expect(lines.join('')).not.toContain('secret-token');
    expect(await runIngestCli(env, f as unknown as typeof fetch, () => undefined, ['--allow-public'])).toBe(0);
    expect(readFileSync(join(__dirname, '..', 'railway.ingest.toml'), 'utf8')).toContain('INGEST_BASE_URL=http://assistant.railway.internal:8787');
  });
});
