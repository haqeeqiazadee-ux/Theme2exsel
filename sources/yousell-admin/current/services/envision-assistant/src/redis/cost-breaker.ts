// Redis implementation of yousell's CostCircuitBreaker (src/lib/core/guardrails/cost-circuit-breaker.ts).
// Same contract and day key as yousell's in-memory breaker; the add-and-trip step is one Lua
// script, so the ceiling holds across workers and onTrip fires exactly once per tenant-day.
import type { CostCircuitBreaker, DailyCostState } from '@/lib/core/guardrails/cost-circuit-breaker';
import { guarded, keyPrefix, type RedisClient } from './client';

const DAY_TTL_SEC = 3 * 24 * 3600;

// KEYS[1] = hash; ARGV = costCents, envelopeCents, nowMs, ttlSec
const RECORD = `
local spent = redis.call('HINCRBYFLOAT', KEYS[1], 'spentCents', ARGV[1])
redis.call('HSET', KEYS[1], 'envelopeCents', ARGV[2])
local justTripped = 0
if redis.call('HGET', KEYS[1], 'tripped') ~= '1' and tonumber(spent) >= tonumber(ARGV[2]) then
  redis.call('HSET', KEYS[1], 'tripped', '1', 'trippedAt', ARGV[3])
  justTripped = 1
end
redis.call('EXPIRE', KEYS[1], ARGV[4])
return {tostring(spent), justTripped, redis.call('HGET', KEYS[1], 'tripped') or '0', redis.call('HGET', KEYS[1], 'trippedAt') or ''}
`;

function today(clock: () => number): string {
  return new Date(clock()).toISOString().slice(0, 10);
}

export function createRedisCostCircuitBreaker(
  redis: RedisClient,
  envelopeCentsByTenant: (tenantId: string) => number,
  onTrip?: (state: DailyCostState) => void,
  clock: () => number = () => Date.now(),
): CostCircuitBreaker {
  const key = (tenantId: string) => `${keyPrefix()}:ccb:${tenantId}:${today(clock)}`;
  return {
    record: (tenantId, costCents) =>
      guarded('ccb.record', async () => {
        const envelope = envelopeCentsByTenant(tenantId);
        const [spent, justTripped, tripped, trippedAt] = (await redis.eval(
          RECORD,
          1,
          key(tenantId),
          String(costCents),
          String(envelope),
          String(clock()),
          String(DAY_TTL_SEC),
        )) as [string, number, string, string];
        const state: DailyCostState = {
          tenantId,
          dayIso: today(clock),
          spentCents: Number(spent),
          envelopeCents: envelope,
          tripped: tripped === '1',
          ...(trippedAt ? { trippedAt: Number(trippedAt) } : {}),
        };
        if (Number(justTripped) === 1) onTrip?.(state);
        return state;
      }),
    state: (tenantId) =>
      guarded('ccb.state', async () => {
        const h = await redis.hgetall(key(tenantId));
        if (!h || Object.keys(h).length === 0) return null;
        return {
          tenantId,
          dayIso: today(clock),
          spentCents: Number(h.spentCents ?? 0),
          envelopeCents: Number(h.envelopeCents ?? envelopeCentsByTenant(tenantId)),
          tripped: h.tripped === '1',
          ...(h.trippedAt ? { trippedAt: Number(h.trippedAt) } : {}),
        };
      }),
    reset: (tenantId) =>
      guarded('ccb.reset', async () => {
        await redis.del(key(tenantId));
      }),
  };
}
