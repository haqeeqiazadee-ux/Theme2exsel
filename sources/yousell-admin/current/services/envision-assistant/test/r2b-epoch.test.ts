// Codex R2b P1 (codexA/VERDICT_R2P1.md, probe qa-r2p1.test.ts): a checkpoint write that is already
// inside the saver can land after the lease is lost. The fix makes such a write UNREACHABLE: each
// turn runs on its own epoch thread, and only the fenced commit moves the session's pointer.
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import type { Checkpoint } from '@langchain/langgraph-checkpoint';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { buildGraph, type GraphDeps } from '../src/graph';
import type { AssertionClaims } from '../src/http/assertion';
import { buildResultSet } from '../src/knowledge/result-contract';
import type { RedisClient } from '../src/redis/client';
import { epochThreadId, seedEpochThread } from '../src/redis/epoch-threads';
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

const claims: AssertionClaims = { sid: 'qa_session', consent: 'essential', trade_customer_id: null, exp: 0, nonce: 'n' };
const thread = (epoch: number) => epochThreadId(claims.sid, epoch);

function graphDeps(): GraphDeps {
  const items = [{ product_id: 'p1', match_type: 'keyword' as const, evidence: {} }];
  return {
    cfg: testConfig(),
    guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
    llm: async () => {
      throw new Error('no llm in this test');
    },
    spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
    search: async (q, f) => ({ resultSet: buildResultSet(q, f, items), degraded: [] }),
    policySearch: async () => [],
  };
}

function turnDeps(saver: MemorySaver, clock?: () => number): TurnDeps {
  const cfg = testConfig();
  return {
    cfg,
    graph: buildGraph(graphDeps(), fenceCheckpointer(saver)),
    rate: { check: async () => ({ allowed: true }) } as unknown as TurnDeps['rate'],
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800, pendingTtlMs: cfg.session.turnLeaseMs, clock }),
    semaphores: createSemaphores(redis, clock),
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
  };
}

/** The oldest checkpoint of a thread: the seed copied from the committed thread. */
async function seedOf(saver: MemorySaver, threadId: string): Promise<Record<string, unknown> | undefined> {
  const all: Checkpoint[] = [];
  for await (const t of saver.list({ configurable: { thread_id: threadId } })) all.push(t.checkpoint);
  return all.at(-1)?.channel_values as Record<string, unknown> | undefined;
}

describe('R2b: epoch-isolated threads + fenced commit pointer', () => {
  it('Codex race: A blocks INSIDE saver.put, loses the lease, B commits, A resumes and writes; A is unreachable', async () => {
    let clock = Date.now();
    const saver = new MemorySaver();
    const realPut = saver.put.bind(saver) as (...args: unknown[]) => Promise<unknown>;
    let resume!: () => void;
    let entered!: () => void;
    const gate = new Promise<void>((r) => (resume = r));
    const inside = new Promise<void>((r) => (entered = r));
    let blocked = false;
    let aWrote = false;
    // Block A's write that carries the search result, AFTER the early-abort fence has passed.
    saver.put = (async (...args: unknown[]) => {
      const [config, checkpoint] = args as [{ configurable?: { thread_id?: string } }, Checkpoint];
      const isA = config.configurable?.thread_id === thread(1);
      if (isA && !blocked && (checkpoint.channel_values as Record<string, unknown>).result_set) {
        blocked = true;
        entered();
        await gate;
        const r = await realPut(...args);
        aWrote = true;
        return r;
      }
      return realPut(...args);
    }) as unknown as typeof saver.put;
    const d = turnDeps(saver, () => clock);

    const a = runTurn(d, claims, { message: 'WD80EFAX', event_id: 'a' });
    await inside;
    clock += d.cfg.session.turnLeaseMs + 1; // A's lease is gone
    const b = await runTurn(d, claims, { message: 'DS923+', event_id: 'b' });
    if (b.kind !== 'ok') throw new Error(`B should commit, got ${b.kind}`);
    resume();
    expect(await a).toEqual({ kind: 'lease_lost' });

    // A's write DID land (LangGraph may finish it after invoke returns), in its own epoch thread ...
    await vi.waitFor(() => expect(aWrote).toBe(true));
    const aState = (await saver.getTuple({ configurable: { thread_id: thread(1) } }))?.checkpoint.channel_values as Record<string, unknown>;
    expect(aState.result_set).toBeTruthy();
    // ... but the committed pointer is B's, and the next turn loads B's state, never A's.
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(thread(2));
    expect((await d.sessionLog.read(claims.sid)).map((e) => e.event_id)).toEqual(['b']);
    const c = await runTurn(d, claims, { message: 'switch', event_id: 'c' });
    expect(c.kind).toBe('ok');
    const seed = await seedOf(saver, thread(3));
    expect(seed?.correlation_id).toBe(b.body.correlation_id);
    expect(seed?.message).toBe('DS923+');
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(thread(3));
  });

  it('seeding continuity: turn 2 starts from turn 1 committed state', async () => {
    const saver = new MemorySaver();
    const d = turnDeps(saver);
    const t1 = await runTurn(d, claims, { message: 'WD80EFAX', event_id: 'e1' });
    if (t1.kind !== 'ok') throw new Error('turn 1');
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(thread(1));
    const t2 = await runTurn(d, claims, { message: 'DS923+', event_id: 'e2' });
    expect(t2.kind).toBe('ok');
    const seed = await seedOf(saver, thread(2));
    expect(seed).toMatchObject({ correlation_id: t1.body.correlation_id, message: 'WD80EFAX', final: t1.body.answer });
    const t2Final = (await saver.getTuple({ configurable: { thread_id: thread(2) } }))?.checkpoint.channel_values as Record<string, unknown>;
    expect(t2Final.message).toBe('DS923+');
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(thread(2));
  });

  it('first turn of a session: no pointer, nothing to seed, the commit creates the pointer', async () => {
    const saver = new MemorySaver();
    const d = turnDeps(saver);
    expect(await d.sessionLog.committedThread(claims.sid)).toBeNull();
    expect(await seedEpochThread(saver, null, thread(1))).toBe(false);
    expect(await seedEpochThread(saver, thread(9), thread(1))).toBe(false); // expired / unknown thread
    expect((await runTurn(d, claims, { message: 'WD80EFAX', event_id: 'first' })).kind).toBe('ok');
    expect(await d.sessionLog.committedThread(claims.sid)).toBe(thread(1));
    expect(await redis.ttl('ea:sess:qa_session:ckpt')).toBeGreaterThan(0);
  });

  it('fencing tokens: every fresh acquire gets a higher epoch; renew keeps it', async () => {
    const s = createSemaphores(redis);
    const a = (await s.acquire('turn:z', 1, 1000, 'A', { epochTtlMs: 60_000 }))!;
    expect((await s.renew(a, 1000))!.epoch).toBe(a.epoch);
    await s.release(a);
    const b = (await s.acquire('turn:z', 1, 1000, 'B'))!;
    expect(b.epoch).toBe(a.epoch + 1);
    expect(() => epochThreadId('s', 0)).toThrow();
  });
});
