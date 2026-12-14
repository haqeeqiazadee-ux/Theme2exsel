// Regression tests for the Codex round-2 findings (S:/q/envision-build/codexA/run_r2.log):
// P1 lease expiry during execution, P2 #2 stranded event claims.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { loadConfig } from '../src/config';
import { buildGraph, type GraphDeps } from '../src/graph';
import type { AssertionClaims } from '../src/http/assertion';
import { buildResultSet } from '../src/knowledge/result-contract';
import type { RedisClient } from '../src/redis/client';
import { fenceCheckpointer } from '../src/redis/fenced-saver';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { hostTimeouts, LeaseLostError, requestSignal, runInTurnContext } from '../src/turn-context';
import { runTurn, type TurnDeps } from '../src/turn';
import { mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});
afterEach(() => vi.restoreAllMocks());

const claims: AssertionClaims = { sid: 'qa_session', consent: 'essential', trade_customer_id: null, exp: 0, nonce: 'n' };
const SEM_KEY = 'ea:sem:turn:qa_session';

function deps(graph: TurnDeps['graph'], opts: { clock?: () => number; env?: Record<string, string> } = {}): TurnDeps {
  const cfg = testConfig(opts.env);
  return {
    cfg,
    graph,
    rate: { check: async () => ({ allowed: true }) } as unknown as TurnDeps['rate'],
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800, pendingTtlMs: cfg.session.turnLeaseMs, clock: opts.clock }),
    semaphores: createSemaphores(redis, opts.clock),
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
  };
}

const okState = { final: 'ok', result_set: null, citations: [], degraded: [], llm_calls: [], timings: {} };

describe('R2 P1: a turn that loses its lease writes nothing', () => {
  it("Codex probe: clock advanced past the lease while graph 1 is blocked -> graph 2 runs, graph 1's writes are fenced", async () => {
    let clock = Date.now();
    let release!: () => void;
    let entered!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const started = new Promise<void>((r) => (entered = r));
    let calls = 0;
    const graph = {
      invoke: vi.fn(async () => {
        calls++;
        if (calls === 1) {
          entered();
          await gate;
        }
        return okState;
      }),
    } as unknown as TurnDeps['graph'];
    const d = deps(graph, { clock: () => clock });
    const first = runTurn(d, claims, { message: 'nas', event_id: 'a' });
    await started;
    clock += d.cfg.session.turnLeaseMs + 1;
    const second = await runTurn(d, claims, { message: 'switch', event_id: 'b' });
    expect(second.kind).toBe('ok');
    release();
    expect(await first).toEqual({ kind: 'lease_lost' });
    // only the owner's turn reached the session log; graph 1 wrote no event and no outcome
    expect((await d.sessionLog.read(claims.sid)).map((e) => e.event_id)).toEqual(['b']);
    // its claim was released (owner-checked), so a retry of event 'a' runs
    expect((await runTurn(d, claims, { message: 'nas', event_id: 'a' })).kind).toBe('ok');
    expect(calls).toBe(3);
  });

  it('the real graph: checkpoint writes after the lease is lost are refused by the fenced saver', async () => {
    let clock = Date.now();
    let release!: () => void;
    let entered!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const started = new Promise<void>((r) => (entered = r));
    const saver = new MemorySaver();
    const items = [{ product_id: 'p1', match_type: 'keyword' as const, evidence: {} }];
    const gd: GraphDeps = {
      cfg: testConfig(),
      guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
      llm: async () => {
        throw new Error('no llm');
      },
      spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
      search: async (q, f) => {
        entered();
        await gate;
        return { resultSet: buildResultSet(q, f, items), degraded: [] };
      },
      policySearch: async () => [],
    };
    const d = deps(buildGraph(gd, fenceCheckpointer(saver)), { clock: () => clock });
    const turn = runTurn(d, claims, { message: 'WD80EFAX', event_id: 'a' });
    await started;
    clock += d.cfg.session.turnLeaseMs + 1; // another worker could now take the session
    release();
    expect(await turn).toEqual({ kind: 'lease_lost' });
    // the turn ran on its own epoch thread; the early-abort fence stopped the search node's write
    const tuple = await saver.getTuple({ configurable: { thread_id: `${claims.sid}#1` } });
    const values = (tuple?.checkpoint.channel_values ?? {}) as Record<string, unknown>;
    expect(values.result_set ?? null).toBeNull();
    expect(values.final ?? '').toBe('');
    // and nothing was committed: no event, no pointer to that thread
    expect(await d.sessionLog.read(claims.sid)).toEqual([]);
    expect(await d.sessionLog.committedThread(claims.sid)).toBeNull();
  });

  it('outside a turn context the fenced saver passes writes through; a failing fence blocks them', async () => {
    const saver = fenceCheckpointer(new MemorySaver());
    const cfg = { configurable: { thread_id: 't1', checkpoint_ns: '' } };
    const cp = { v: 1, id: '1ef00000-0000-6000-8000-000000000001', ts: new Date().toISOString(), channel_values: {}, channel_versions: {}, versions_seen: {}, pending_sends: [] };
    await saver.put(cfg, cp as never, { source: 'input', step: -1, parents: {} } as never);
    expect(await saver.getTuple({ configurable: { thread_id: 't1' } })).toBeDefined();
    const ctl = new AbortController();
    await expect(
      runInTurnContext({ signal: ctl.signal, fence: async () => { throw new LeaseLostError(); } }, () =>
        saver.put({ configurable: { thread_id: 't2', checkpoint_ns: '' } }, cp as never, { source: 'input', step: -1, parents: {} } as never),
      ),
    ).rejects.toBeInstanceOf(LeaseLostError);
    expect(await saver.getTuple({ configurable: { thread_id: 't2' } })).toBeUndefined();
  });

  it('heartbeat renews the lease at TTL/3 while the turn runs', async () => {
    const env = { ENVISION_TURN_LEASE_MS: '150', ENVISION_TURN_DEADLINE_MS: '120' };
    let firstExpiry = 0;
    let renewedExpiry = 0;
    const graph = {
      invoke: vi.fn(async () => {
        firstExpiry = Number((await redis.zrange(SEM_KEY, 0, -1, 'WITHSCORES'))[1]);
        await new Promise((r) => setTimeout(r, 90));
        renewedExpiry = Number((await redis.zrange(SEM_KEY, 0, -1, 'WITHSCORES'))[1]);
        return okState;
      }),
    } as unknown as TurnDeps['graph'];
    const d = deps(graph, { env });
    expect((await runTurn(d, claims, { message: 'nas', event_id: 'hb' })).kind).toBe('ok');
    expect(renewedExpiry).toBeGreaterThan(firstExpiry);
    expect(await d.semaphores.count(`turn:${claims.sid}`)).toBe(0);
  });

  it('hard deadline below the lease: the graph signal aborts, the turn times out, claim and lease are freed', async () => {
    const env = { ENVISION_TURN_LEASE_MS: '400', ENVISION_TURN_DEADLINE_MS: '60' };
    let seen: AbortSignal | undefined;
    const graph = {
      invoke: vi.fn(
        (_input: unknown, config: { signal?: AbortSignal }) =>
          new Promise((_, reject) => {
            seen = config.signal;
            config.signal?.addEventListener('abort', () => reject(config.signal!.reason));
          }),
      ),
    } as unknown as TurnDeps['graph'];
    const d = deps(graph, { env });
    expect(await runTurn(d, claims, { message: 'nas', event_id: 'dl' })).toEqual({ kind: 'timeout' });
    expect(seen?.aborted).toBe(true);
    expect(await d.semaphores.count(`turn:${claims.sid}`)).toBe(0);
    expect(await d.sessionLog.claimEvent(claims.sid, 'dl')).toEqual({ status: 'claimed' });
  });

  it('renew and held are owner-checked: an expired or taken-over lease is never resurrected', async () => {
    let clock = 1_000;
    const s = createSemaphores(redis, () => clock);
    const a = (await s.acquire('x', 1, 100_000, 'A'))!;
    expect(await s.held(a)).toBe(true);
    expect(await s.renew(a, 100_000)).not.toBeNull();
    clock += 500_000; // logical clock only; real key PEXPIRE stays long (no wall-clock flake)
    expect(await s.held(a)).toBe(false);
    expect(await s.renew(a, 100_000)).toBeNull();
    const b = (await s.acquire('x', 1, 100_000, 'B'))!;
    expect(await s.renew(a, 100_000)).toBeNull();
    expect(await s.held(b)).toBe(true);
  });

  it('turn deadline must be below the lease TTL', () => {
    expect(() => loadConfig({ ENVISION_TURN_LEASE_MS: '1000', ENVISION_TURN_DEADLINE_MS: '1000' })).toThrow(/DEADLINE/);
    expect(testConfig().session.turnDeadlineMs).toBeLessThan(testConfig().session.turnLeaseMs);
  });

  it('outbound requests carry the turn signal; Voyage gets a timeout of its own', () => {
    const t = hostTimeouts({ ENVISION_VOYAGE_TIMEOUT_MS: '5000' });
    expect(t.get('api.voyageai.com')).toBe(5000);
    expect(requestSignal('api.voyageai.com', undefined, t)).toBeInstanceOf(AbortSignal);
    expect(requestSignal('api.groq.com', undefined, t)).toBeUndefined();
    const ctl = new AbortController();
    ctl.abort();
    const inTurn = runInTurnContext({ signal: ctl.signal, fence: async () => undefined }, async () => requestSignal('api.groq.com', undefined, t));
    return expect(inTurn.then((s) => s?.aborted)).resolves.toBe(true);
  });
});

describe('R2 P2: event claims are owner-scoped and expire', () => {
  it('Codex probe: a failed release no longer strands the event once the owner lease is gone', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    let fail = true;
    const d = deps({ invoke: async () => { if (fail) throw new Error('graph failed'); return okState; } } as unknown as TurnDeps['graph']);
    const original = d.sessionLog.releaseEvent;
    d.sessionLog.releaseEvent = async () => {
      throw new Error('temporary redis failure');
    };
    await expect(runTurn(d, claims, { message: 'nas', event_id: 'a' })).rejects.toThrow('graph failed');
    d.sessionLog.releaseEvent = original;
    expect(await d.semaphores.count(`turn:${claims.sid}`)).toBe(0);
    // cleanup failure was recorded through the (sanitising) console, with a code, not the message
    expect(warn).toHaveBeenCalledWith('[envision-assistant] event claim release failed', 'error');
    fail = false;
    expect((await runTurn(d, claims, { message: 'nas', event_id: 'a' })).kind).toBe('ok');
  });

  it('a crashed claimant (no owner, expired pending TTL) is taken over; a live owner still blocks', async () => {
    let clock = 10_000;
    const log = createSessionLog(redis, { idleTtlSec: 60, pendingTtlMs: 500, clock: () => clock });
    const sem = createSemaphores(redis, () => clock);
    expect(await log.claimEvent('s', 'e')).toEqual({ status: 'claimed' });
    expect(await log.claimEvent('s', 'e')).toEqual({ status: 'pending' });
    clock += 501;
    expect(await log.claimEvent('s', 'e')).toEqual({ status: 'claimed' });
    // owner-scoped: a claim by a live lease holder stays pending; once the lease is gone it is taken over
    const a = (await sem.acquire('turn:s', 1, 10_000, 'A'))!;
    const other = () => ({ key: 'ea:sem:turn:s', holder: 'B', now: clock });
    expect(await log.claimEvent('s', 'f', sem.fence(a))).toEqual({ status: 'claimed' });
    expect(await log.claimEvent('s', 'f', other())).toEqual({ status: 'pending' });
    await sem.release(a);
    expect(await log.claimEvent('s', 'f', other())).toEqual({ status: 'claimed' });
    // release is owner-checked: another holder cannot drop A's claim
    const a2 = (await sem.acquire('turn:s', 1, 10_000, 'A2'))!;
    expect(await log.claimEvent('s', 'g', sem.fence(a2))).toEqual({ status: 'claimed' });
    await log.releaseEvent('s', 'g', { key: 'ea:sem:turn:s', holder: 'someone-else', now: clock });
    expect(await log.claimEvent('s', 'g', other())).toEqual({ status: 'pending' });
  });
});
