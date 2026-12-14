import { beforeEach, describe, expect, it } from 'vitest';
import { DEFAULT_ROUTES } from '@/lib/ai/multi-llm-router';
import { StoreUnavailableError, type RedisClient } from '../src/redis/client';
import { createSpendReservations, MICROS } from '../src/redis/spend-reservation';
import { routeChain, worstCaseForRoute } from '../src/spend';
import { deadRedis, mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

describe('worst-case sizing covers every failover the router can take', () => {
  it('chat chain = remapped Groq gpt-oss-120b primary + the LEAN fallbacks, each with retries', () => {
    const chain = routeChain('chat');
    expect(chain[0]).toEqual({ provider: 'groq', model: 'openai/gpt-oss-120b' });
    expect(chain.length).toBeGreaterThan(1);
    expect(chain.map((c) => c.model)).not.toContain('llama-3.1-8b-instant');
    const cfg = testConfig();
    const w = worstCaseForRoute(cfg, 'chat', '', 'x'.repeat(3_000), 800);
    expect(w.attempts).toBe(chain.length * (DEFAULT_ROUTES.chat.retries + 1));
    // Every attempt is priced: unknown fallback models at the G48 ceiling, so failover cannot escape.
    const primaryOnly = (DEFAULT_ROUTES.chat.retries + 1) * ((3_000 * 0.15 + 800 * 0.75) / 1e6);
    expect(w.usd).toBeGreaterThan(primaryOnly * 2);
  });

  it('routing chain uses gpt-oss-20b', () => {
    expect(routeChain('scoring')[0]).toEqual({ provider: 'groq', model: 'openai/gpt-oss-20b' });
  });
});

describe('atomic spend reservation', () => {
  const opts = { ceilingUsd: 1, reservationTtlSec: 60, clock: () => Date.parse('2026-11-14T12:00:00Z') };

  it('refuses a reservation that would cross the ceiling, frees on settle', async () => {
    const s = createSpendReservations(redis, opts);
    const a = await s.reserve(0.6);
    expect(a.ok).toBe(true);
    const b = await s.reserve(0.6);
    expect(b).toMatchObject({ ok: false, reason: 'ceiling_reached' });
    if (!a.ok) throw new Error('unreachable');
    await s.settle(a.reservation, { kind: 'actual', costUsd: 0.1 });
    expect(await s.totals()).toEqual({ committedMicros: 0.1 * MICROS, reservedMicros: 0, ceilingMicros: MICROS });
    expect((await s.reserve(0.6)).ok).toBe(true);
  });

  it('settles an unknown outcome (timeout / failover) at the worst case', async () => {
    const s = createSpendReservations(redis, opts);
    const r = await s.reserve(0.4);
    if (!r.ok) throw new Error('reserve failed');
    await s.settle(r.reservation, { kind: 'unknown' });
    expect((await s.totals()).committedMicros).toBe(0.4 * MICROS);
  });

  it('settles once only; a duplicate id is refused; none releases', async () => {
    const s = createSpendReservations(redis, opts);
    const r = await s.reserve(0.2, 'fixed-id');
    if (!r.ok) throw new Error('reserve failed');
    expect((await s.reserve(0.2, 'fixed-id')).ok).toBe(false);
    expect((await s.settle(r.reservation, { kind: 'none' })).settled).toBe(true);
    expect((await s.settle(r.reservation, { kind: 'actual', costUsd: 5 })).settled).toBe(false);
    expect(await s.totals()).toMatchObject({ committedMicros: 0, reservedMicros: 0 });
  });

  it('holds across workers: concurrent reservations never exceed the ceiling', async () => {
    const workers = [createSpendReservations(redis, opts), createSpendReservations(redis, opts), createSpendReservations(redis, opts)];
    const results = await Promise.all(Array.from({ length: 30 }, (_, i) => workers[i % 3].reserve(0.1)));
    expect(results.filter((r) => r.ok)).toHaveLength(10);
    expect((await workers[0].totals()).reservedMicros).toBe(MICROS);
  });

  it('fails closed when Redis is down (no AI call may proceed)', async () => {
    const s = createSpendReservations(deadRedis(), opts);
    await expect(s.reserve(0.01)).rejects.toBeInstanceOf(StoreUnavailableError);
  });
});
