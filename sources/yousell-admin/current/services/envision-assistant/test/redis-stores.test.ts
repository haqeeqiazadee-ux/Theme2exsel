import { beforeEach, describe, expect, it, vi } from 'vitest';
import { createInMemoryRateStore } from '@/lib/core/guardrails/rate-limiter';
import { getMonthlySpend } from '@/lib/ai/cost-monitor-internals';
import { supabaseAdmin } from '@/lib/supabase';
import { bindCostStore } from '../src/cost-store';
import { createRedisBudgetLedger } from '../src/redis/budget-ledger';
import { StoreUnavailableError, type RedisClient } from '../src/redis/client';
import { createRedisCostCircuitBreaker } from '../src/redis/cost-breaker';
import { createRedisCostStore } from '../src/redis/cost-store';
import { createRedisRateStore } from '../src/redis/rate-store';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionLog } from '../src/redis/session-log';
import { deadRedis, mockRedis } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

describe('Redis RateStore (yousell rate-limiter.ts interface)', () => {
  it('matches the yousell in-memory store decision for decision on the same hit sequence', async () => {
    let t = 1_000_000;
    const clock = () => t;
    const mem = createInMemoryRateStore(clock);
    const red = createRedisRateStore(redis, clock);
    const caps = { perMinute: 3, perHour: 5 };
    const seq: Array<[boolean, boolean, string | undefined, string | undefined]> = [];
    for (let i = 0; i < 8; i++) {
      const a = await mem.check('k', caps);
      const b = await red.check('k', caps);
      seq.push([a.allowed, b.allowed, a.reason, b.reason]);
      t += 15_000;
    }
    for (const [a, b, ra, rb] of seq) {
      expect(b).toBe(a);
      expect(rb).toBe(ra);
    }
    expect(seq.some(([a]) => !a)).toBe(true);
  });

  it('per_minute window frees after 60 s', async () => {
    let t = 0;
    const store = createRedisRateStore(redis, () => t);
    expect((await store.check('x', { perMinute: 1 })).allowed).toBe(true);
    const blocked = await store.check('x', { perMinute: 1 });
    expect(blocked).toEqual({ allowed: false, reason: 'per_minute', retryAfterSec: 60 });
    t += 60_001;
    expect((await store.check('x', { perMinute: 1 })).allowed).toBe(true);
  });

  it('fails closed with StoreUnavailableError when Redis is down', async () => {
    await expect(createRedisRateStore(deadRedis()).check('x', { perMinute: 1 })).rejects.toBeInstanceOf(StoreUnavailableError);
  });
});

describe('Redis CostCircuitBreaker (yousell cost-circuit-breaker.ts interface)', () => {
  it('accumulates, trips exactly once at the envelope, resets', async () => {
    const onTrip = vi.fn();
    const b = createRedisCostCircuitBreaker(redis, () => 100, onTrip, () => Date.parse('2026-11-14T10:00:00Z'));
    expect((await b.record('t1', 40)).tripped).toBe(false);
    const s = await b.record('t1', 70);
    expect(s).toMatchObject({ tenantId: 't1', dayIso: '2026-11-14', spentCents: 110, envelopeCents: 100, tripped: true });
    await b.record('t1', 5);
    expect(onTrip).toHaveBeenCalledTimes(1);
    expect((await b.state('t1'))?.tripped).toBe(true);
    await b.reset('t1');
    expect(await b.state('t1')).toBeNull();
  });
});

describe('Redis budget ledger (yousell modal-budget-meter BudgetStore contract)', () => {
  it('persists events and runs yousell checkBudget / enforceBudget on the snapshot', async () => {
    const l = createRedisBudgetLedger(redis, 'test');
    await l.append({ provider: 'groq', costUsd: 1, ceilingUsd: 3, ts: 1 });
    await l.append({ provider: 'groq', costUsd: 2, ceilingUsd: 5, ts: 2 });
    const c = await l.check(10);
    expect(c).toMatchObject({ withinBudget: true, spent: 3, remaining: 7, marginUpside: 5 });
    expect((await l.enforce(10, 8)).allowed).toBe(false);
    expect((await l.enforce(10, 7)).allowed).toBe(true);
  });

  it('refuses an invalid event using the yousell validator (never stored)', async () => {
    const l = createRedisBudgetLedger(redis, 'bad');
    await expect(l.append({ provider: 'x', costUsd: -1, ceilingUsd: 1, ts: 1 })).rejects.toThrow(/costUsd/);
    expect((await l.snapshot()).getEvents()).toHaveLength(0);
  });
});

describe('Session event log on Redis Streams', () => {
  it('assigns seq on the server, dedupes by event_id, rejects stale mutations, erases', async () => {
    const log = createSessionLog(redis, { idleTtlSec: 1800 });
    const a = await log.append('sid-1', { event_id: 'e1', tab_id: 'tabA', type: 'search', payload: { q: '8tb nas' }, result_set_id: 'rs_x' });
    const b = await log.append('sid-1', { event_id: 'e2', tab_id: 'tabB', type: 'search', payload: { q: 'switch' } });
    expect(a).toEqual({ status: 'ok', seq: 1 });
    expect(b).toEqual({ status: 'ok', seq: 2 });
    expect(await log.append('sid-1', { event_id: 'e1', tab_id: 'tabA', type: 'search', payload: {} })).toEqual({ status: 'duplicate', seq: 1 });
    expect(await log.append('sid-1', { event_id: 'e3', tab_id: 'tabA', type: 'filter', payload: {}, mutation: true, last_seen_seq: 1 })).toEqual({ status: 'stale', currentSeq: 2 });
    expect(await log.append('sid-1', { event_id: 'e4', tab_id: 'tabB', type: 'filter', payload: {}, mutation: true, last_seen_seq: 2 })).toEqual({ status: 'ok', seq: 3 });
    const events = await log.read('sid-1');
    expect(events.map((e) => [e.seq, e.event_id])).toEqual([[1, 'e1'], [2, 'e2'], [3, 'e4']]);
    expect(events[0]).toMatchObject({ tab_id: 'tabA', result_set_id: 'rs_x', payload: { q: '8tb nas' } });
    expect((await log.read('sid-1', 2)).map((e) => e.seq)).toEqual([3]);
    expect(await redis.ttl('ea:sess:sid-1:log')).toBeGreaterThan(0);
    await log.erase('sid-1');
    expect(await log.read('sid-1')).toEqual([]);
  });

  it('rejects unsafe ids and fails closed without Redis', async () => {
    const log = createSessionLog(redis, { idleTtlSec: 10 });
    await expect(log.append('bad id!', { event_id: 'e', tab_id: 't', type: 'x', payload: null })).rejects.toThrow();
    await expect(createSessionLog(deadRedis(), { idleTtlSec: 10 }).append('sid', { event_id: 'e', tab_id: 't', type: 'x', payload: null })).rejects.toBeInstanceOf(StoreUnavailableError);
  });
});

describe('Expiring semaphores', () => {
  it('caps concurrent holders and frees expired leases', async () => {
    let t = 1_000;
    const s = createSemaphores(redis, () => t);
    const a = await s.acquire('llm', 2, 5_000);
    const b = await s.acquire('llm', 2, 5_000);
    expect(a && b).toBeTruthy();
    expect(await s.acquire('llm', 2, 5_000)).toBeNull();
    await s.release(a!);
    expect(await s.acquire('llm', 2, 5_000)).not.toBeNull();
    t += 6_000; // both remaining leases expired
    expect(await s.count('llm')).toBe(0);
    expect(await s.acquire('llm', 2, 5_000)).not.toBeNull();
  });
});

describe('Injected cost store behind the supabase host binding', () => {
  it('yousell cost-monitor reads monthly spend through the shim from the Redis cost store', async () => {
    bindCostStore(createRedisCostStore(redis));
    const now = new Date();
    await supabaseAdmin.from('ai_usage_log').insert({ provider: 'groq', model: 'openai/gpt-oss-120b', cost_usd: 0.25, created_at: now.toISOString() });
    await supabaseAdmin.from('ai_usage_log').insert({ provider: 'groq', cost_usd: 0.5, created_at: now.toISOString() });
    await supabaseAdmin.from('ai_usage_log').insert({ provider: 'deepseek', cost_usd: 9, created_at: now.toISOString() });
    expect(await getMonthlySpend('groq')).toBeCloseTo(0.75, 6);
    const unbound = await supabaseAdmin.from('users').select('*');
    expect(unbound.error?.message).toMatch(/host_binding_unbound/);
  });
});
