// Codex R2c P1 (codexA/VERDICT_R2P1b.md, probe qa-r2p1b.test.ts "P1: committed thread must outlive
// its live pointer"): the committed checkpoint must outlive the pointer, and a missing committed
// checkpoint must never silently become a fresh session.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { RedisSaver } from '@langchain/langgraph-checkpoint-redis';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { loadConfig } from '../src/config';
import { buildGraph, type GraphDeps } from '../src/graph';
import type { AssertionClaims } from '../src/http/assertion';
import { buildResultSet } from '../src/knowledge/result-contract';
import { installSafeConsole } from '../src/logging';
import { assertRetentionInvariant, CHECKPOINT_TTL_MARGIN_SEC, minCheckpointTtlSec, saverTtlConfig, saverTtlMinutes } from '../src/redis/checkpointer';
import type { RedisClient } from '../src/redis/client';
import { epochThreadId } from '../src/redis/epoch-threads';
import { fenceCheckpointer } from '../src/redis/fenced-saver';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { runTurn, type TurnDeps } from '../src/turn';
import { mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});
afterEach(() => vi.restoreAllMocks());

describe('retention arithmetic: checkpoint TTL >= idle TTL + lease TTL + margin', () => {
  it('defaults satisfy the invariant, rounded up to the saver minute', () => {
    const cfg = testConfig();
    const { idleTtlSec, turnLeaseMs, checkpointTtlSec } = cfg.session;
    expect(minCheckpointTtlSec(1800, 120_000)).toBe(1800 + 120 + CHECKPOINT_TTL_MARGIN_SEC);
    expect(CHECKPOINT_TTL_MARGIN_SEC).toBeGreaterThanOrEqual(120);
    expect(checkpointTtlSec).toBe(minCheckpointTtlSec(idleTtlSec, turnLeaseMs));
    expect(saverTtlMinutes(2040)).toBe(34);
    expect(saverTtlMinutes(2041)).toBe(35); // never rounded down
    expect(saverTtlMinutes(checkpointTtlSec) * 60).toBeGreaterThanOrEqual(idleTtlSec + turnLeaseMs / 1000 + CHECKPOINT_TTL_MARGIN_SEC);
    expect(saverTtlConfig(checkpointTtlSec)).toEqual({ defaultTTL: 34, refreshOnRead: true });
  });

  it('config refuses a checkpoint TTL that would let the pointer outlive the checkpoint', () => {
    expect(() => loadConfig({ ENVISION_SESSION_IDLE_SEC: '60', ENVISION_CHECKPOINT_TTL_SEC: '60' })).toThrow(/checkpoint TTL/);
    expect(() => assertRetentionInvariant({ idleTtlSec: 60, turnLeaseMs: 120_000, checkpointTtlSec: 240 })).toThrow(); // 4 min < 300 s
    expect(() => assertRetentionInvariant({ idleTtlSec: 60, turnLeaseMs: 120_000, checkpointTtlSec: 241 })).not.toThrow(); // rounds up to 5 min = 300 s
    expect(loadConfig({ ENVISION_SESSION_IDLE_SEC: '60' }).session.checkpointTtlSec).toBe(60 + 120 + 120);
  });

  it("Codex probe adapted: the real RedisSaver.applyTTL expiry outlives the pointer, even with a full lease of commit latency", async () => {
    const cfg = testConfig({ ENVISION_SESSION_IDLE_SEC: '60' });
    const sem = createSemaphores(redis);
    const log = createSessionLog(redis, { idleTtlSec: cfg.session.idleTtlSec });
    const lease = (await sem.acquire('turn:ttl', 1, cfg.session.turnLeaseMs, 'owner'))!;
    // Installed RedisSaver TTL implementation with the service's TTL config and a recording client.
    const real = Object.create(RedisSaver.prototype) as { ttlConfig: unknown; client: unknown; applyTTL: (k: string) => Promise<void> };
    real.ttlConfig = saverTtlConfig(cfg.session.checkpointTtlSec);
    let checkpointExpiresAt = 0;
    real.client = { expire: async (_key: string, seconds: number) => ((checkpointExpiresAt = Date.now() + seconds * 1000), 1) };
    await real.applyTTL('checkpoint');
    await new Promise((r) => setTimeout(r, 100)); // saver completion -> fenced commit latency (Codex's 100 ms)
    await log.append('ttl', { event_id: 'e', tab_id: 'tab', type: 'turn', payload: {} }, sem.fence(lease), { outcome: { answer: 'B' }, threadId: 'ttl#1' });
    const pointerExpiresAt = Date.now() + (await redis.pttl('ea:sess:ttl:ckpt'));
    expect(await log.committedThread('ttl')).toBe('ttl#1');
    expect(checkpointExpiresAt).toBeGreaterThanOrEqual(pointerExpiresAt);
    // worst case: the commit lands a whole lease after the last checkpoint write
    expect(checkpointExpiresAt).toBeGreaterThanOrEqual(pointerExpiresAt + cfg.session.turnLeaseMs);
  });
});

const claims: AssertionClaims = { sid: 'qa_session', consent: 'essential', trade_customer_id: null, exp: 0, nonce: 'n' };

function turnDeps(saver: MemorySaver): TurnDeps {
  const cfg = testConfig();
  const items = [{ product_id: 'p1', match_type: 'keyword' as const, evidence: {} }];
  const gd: GraphDeps = {
    cfg,
    guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
    llm: async () => {
      throw new Error('no llm');
    },
    spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
    search: async (q, f) => ({ resultSet: buildResultSet(q, f, items), degraded: [] }),
    policySearch: async () => [],
  };
  return {
    cfg,
    graph: buildGraph(gd, fenceCheckpointer(saver)),
    rate: { check: async () => ({ allowed: true }) } as unknown as TurnDeps['rate'],
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800, pendingTtlMs: cfg.session.turnLeaseMs }),
    semaphores: createSemaphores(redis),
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
  };
}

describe('a pointer whose checkpoint is missing never becomes a silent fresh session', () => {
  it('drops the stale pointer (fenced), logs checkpoint_missing, runs fresh and returns session_reset', async () => {
    const lines: unknown[][] = [];
    const sink = { log: () => undefined, info: () => undefined, warn: (...a: unknown[]) => lines.push(a), error: () => undefined, debug: () => undefined };
    installSafeConsole(sink);
    vi.spyOn(console, 'warn').mockImplementation((...a: unknown[]) => sink.warn(...a));

    const saver = new MemorySaver();
    const d = turnDeps(saver);
    const t1 = await runTurn(d, claims, { message: 'WD80EFAX', event_id: 'e1' });
    if (t1.kind !== 'ok') throw new Error('turn 1');
    expect(t1.body.session_reset).toBeUndefined();
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(epochThreadId(claims.sid, 1));

    await saver.deleteThread(epochThreadId(claims.sid, 1)); // the committed checkpoint is gone

    const t2 = await runTurn(d, claims, { message: 'DS923+', event_id: 'e2' });
    if (t2.kind !== 'ok') throw new Error(`turn 2: ${t2.kind}`);
    expect(t2.body.session_reset).toBe(true);
    expect(lines).toContainEqual(['[envision-assistant] committed checkpoint missing; session reset', 'code=checkpoint_missing']);
    // the new conversation starts empty (nothing of turn 1) and is committed
    const all: Array<Record<string, unknown>> = [];
    for await (const t of saver.list({ configurable: { thread_id: epochThreadId(claims.sid, 2) } })) all.push(t.checkpoint.channel_values as Record<string, unknown>);
    expect(all.some((v) => v.correlation_id === t1.body.correlation_id)).toBe(false);
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(epochThreadId(claims.sid, 2));
    // a duplicate of the reset turn replays session_reset too
    const dup = await runTurn(d, claims, { message: 'DS923+', event_id: 'e2' });
    expect(dup).toMatchObject({ kind: 'ok', body: { session_reset: true, duplicate: true } });
  });

  it('dropPointer is fenced and only drops the pointer it was asked about', async () => {
    const sem = createSemaphores(redis);
    const log = createSessionLog(redis, { idleTtlSec: 60 });
    const lease = (await sem.acquire('turn:s', 1, 10_000, 'A'))!;
    await log.append('s', { event_id: 'e', tab_id: 't', type: 'turn', payload: {} }, sem.fence(lease), { outcome: {}, threadId: 's#1' });
    expect(await log.dropPointer('s', 's#9', sem.fence(lease))).toBe('ok');
    expect(await log.committedThread('s')).toBe('s#1');
    expect(await log.dropPointer('s', 's#1', { ...sem.fence(lease), holder: 'not-the-owner' })).toBe('fenced');
    expect(await log.committedThread('s')).toBe('s#1');
    expect(await log.dropPointer('s', 's#1', sem.fence(lease))).toBe('ok');
    expect(await log.committedThread('s')).toBeNull();
  });
});
