// Redis implementation of yousell's RateStore (src/lib/core/guardrails/rate-limiter.ts).
// Same semantics as yousell's createInMemoryRateStore (sliding window over per-minute,
// per-hour and per-day caps, same reasons and retry hints), but atomic across workers:
// one Lua script prunes, counts and records the hit in a sorted set.
import { randomUUID } from 'node:crypto';
import type { RateCaps, RateCheckResult, RateStore } from '@/lib/core/guardrails/rate-limiter';
import { guarded, keyPrefix, type RedisClient } from './client';

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

// KEYS[1] = zset; ARGV = now, perMinute, perHour, perDay (-1 = no cap), member
const SCRIPT = `
local now = tonumber(ARGV[1])
local pm = tonumber(ARGV[2]); local ph = tonumber(ARGV[3]); local pd = tonumber(ARGV[4])
local window = ${MINUTE}
if pd >= 0 then window = ${DAY} elseif ph >= 0 then window = ${HOUR} end
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', '(' .. (now - window))
if pm >= 0 and redis.call('ZCOUNT', KEYS[1], now - ${MINUTE}, '+inf') >= pm then return {0, 'per_minute', 60} end
if ph >= 0 and redis.call('ZCOUNT', KEYS[1], now - ${HOUR}, '+inf') >= ph then return {0, 'per_hour', 600} end
if pd >= 0 and redis.call('ZCARD', KEYS[1]) >= pd then return {0, 'per_day', 3600} end
redis.call('ZADD', KEYS[1], now, ARGV[5])
redis.call('PEXPIRE', KEYS[1], window)
return {1}
`;

export function createRedisRateStore(redis: RedisClient, clock: () => number = () => Date.now()): RateStore {
  return {
    check: (key: string, caps: RateCaps): Promise<RateCheckResult> =>
      guarded('rate.check', async () => {
        const res = (await redis.eval(
          SCRIPT,
          1,
          `${keyPrefix()}:rate:${key}`,
          String(clock()),
          String(caps.perMinute ?? -1),
          String(caps.perHour ?? -1),
          String(caps.perDay ?? -1),
          randomUUID(),
        )) as [number, string?, number?];
        if (Number(res[0]) === 1) return { allowed: true };
        return { allowed: false, reason: String(res[1]), retryAfterSec: Number(res[2]) };
      }),
  };
}
