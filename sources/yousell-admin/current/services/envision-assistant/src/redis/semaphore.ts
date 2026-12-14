// NEW (reuse map item 11: only asyncio semaphores exist, none distributed or expiring).
// Expiring counting semaphore on a sorted set scored by expiry time: a holder that crashes
// frees its slot when its lease runs out (plan 13.2 "semaphores carry expiry times").
// Owner-checked ops (Codex R2 P1): renew() extends a lease only while its holder still owns a live
// slot (an expired or stolen lease is never resurrected); held() is the fence a writer runs before
// writing; fence() names the key/holder/time so other Lua scripts can run the same check atomically.
// Fencing token (Codex R2b): every fresh admission INCRs a per-semaphore epoch counter inside the
// acquire script, so each lease carries a strictly increasing epoch (renewals keep theirs).
import { randomUUID } from 'node:crypto';
import { guarded, keyPrefix, type RedisClient } from './client';

// KEYS[1] = zset, KEYS[2] = epoch counter; ARGV = now, limit, expiresAt, holder, epochTtlMs (0 = none)
// Returns 0 (refused), -1 (renewed, no new epoch) or the new epoch (>= 1).
// A renewal (holder already present) takes the new expiry AND recomputes the key's PEXPIRE from the
// latest-expiring holder, exactly like a fresh admission: the key must never expire while any
// renewed lease is still live (a stale PEXPIRE would free the slot early and admit another holder).
const ACQUIRE = `
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
local renewing = redis.call('ZSCORE', KEYS[1], ARGV[4])
if not renewing and redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[2]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[3], ARGV[4])
local top = redis.call('ZRANGE', KEYS[1], -1, -1, 'WITHSCORES')
redis.call('PEXPIRE', KEYS[1], math.max(1, tonumber(top[2]) - tonumber(ARGV[1])))
if renewing then return -1 end
local epoch = redis.call('INCR', KEYS[2])
if tonumber(ARGV[5]) > 0 then redis.call('PEXPIRE', KEYS[2], ARGV[5]) end
return epoch
`;

// KEYS[1] = zset; ARGV = now, expiresAt, holder. Owner-checked: only a live holder is extended.
const RENEW = `
local s = redis.call('ZSCORE', KEYS[1], ARGV[3])
if (not s) or tonumber(s) <= tonumber(ARGV[1]) then return 0 end
redis.call('ZADD', KEYS[1], ARGV[2], ARGV[3])
local top = redis.call('ZRANGE', KEYS[1], -1, -1, 'WITHSCORES')
redis.call('PEXPIRE', KEYS[1], math.max(1, tonumber(top[2]) - tonumber(ARGV[1])))
return 1
`;

// KEYS[1] = zset; ARGV = now, holder.
const HELD = `
local s = redis.call('ZSCORE', KEYS[1], ARGV[2])
if s and tonumber(s) > tonumber(ARGV[1]) then return 1 end
return 0
`;

export interface SemaphoreLease {
  readonly name: string;
  readonly holder: string;
  readonly expiresAt: number;
  /** Fencing token: strictly increasing per semaphore name (0 when acquire() only renewed). */
  readonly epoch: number;
}

/** What another Lua script needs to check lease ownership inside its own atomic step. */
export interface Fence {
  readonly key: string;
  readonly holder: string;
  readonly now: number;
}

export interface Semaphores {
  acquire(name: string, limit: number, leaseMs: number, holder?: string, opts?: { epochTtlMs?: number }): Promise<SemaphoreLease | null>;
  /** Extends a lease the holder still owns; null when it expired or was taken over. */
  renew(lease: SemaphoreLease, leaseMs: number): Promise<SemaphoreLease | null>;
  /** Owner check (Lua): true only while this holder's lease is live. */
  held(lease: SemaphoreLease): Promise<boolean>;
  fence(lease: SemaphoreLease): Fence;
  release(lease: SemaphoreLease): Promise<void>;
  count(name: string): Promise<number>;
}

export function createSemaphores(redis: RedisClient, clock: () => number = () => Date.now()): Semaphores {
  const key = (name: string) => `${keyPrefix()}:sem:${name}`;
  return {
    acquire: (name, limit, leaseMs, holder = randomUUID(), opts = {}) =>
      guarded('semaphore.acquire', async () => {
        const now = clock();
        const expiresAt = now + leaseMs;
        const r = Number(
          await redis.eval(ACQUIRE, 2, key(name), `${key(name)}:epoch`, String(now), String(limit), String(expiresAt), holder, String(Math.floor(opts.epochTtlMs ?? 0))),
        );
        if (r === 0) return null;
        return { name, holder, expiresAt, epoch: r > 0 ? r : 0 };
      }),
    renew: (lease, leaseMs) =>
      guarded('semaphore.renew', async () => {
        const now = clock();
        const expiresAt = now + leaseMs;
        const ok = await redis.eval(RENEW, 1, key(lease.name), String(now), String(expiresAt), lease.holder);
        return Number(ok) === 1 ? { ...lease, expiresAt } : null;
      }),
    held: (lease) =>
      guarded('semaphore.held', async () => Number(await redis.eval(HELD, 1, key(lease.name), String(clock()), lease.holder)) === 1),
    fence: (lease) => ({ key: key(lease.name), holder: lease.holder, now: clock() }),
    release: (lease) =>
      guarded('semaphore.release', async () => {
        await redis.zrem(key(lease.name), lease.holder);
      }),
    count: (name) =>
      guarded('semaphore.count', async () => {
        await redis.zremrangebyscore(key(name), '-inf', clock());
        return redis.zcard(key(name));
      }),
  };
}
