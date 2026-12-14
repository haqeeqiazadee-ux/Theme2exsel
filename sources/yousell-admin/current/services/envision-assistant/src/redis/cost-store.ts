// Redis-backed CostStore for the cost-monitor host binding (src/cost-store.ts).
// Usage rows are appended to a per-month list; thresholds live in one hash. This replaces the
// Supabase tables `ai_usage_log` / `ai_cost_thresholds` that yousell's cost monitor expects.
import { normaliseUsageRow, type CostStore, type CostThresholdRow, type CostUsageRow } from '../cost-store';
import { guarded, keyPrefix, type RedisClient } from './client';

const MONTH_TTL_SEC = 62 * 24 * 3600;

function monthsBetween(sinceIso: string, now: Date): string[] {
  const since = new Date(sinceIso);
  const start = Number.isNaN(since.getTime()) ? new Date(now.getFullYear(), now.getMonth(), 1) : since;
  const out: string[] = [];
  const cur = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth(), 1));
  while (cur <= now && out.length < 3) {
    out.push(cur.toISOString().slice(0, 7));
    cur.setUTCMonth(cur.getUTCMonth() + 1);
  }
  return out.length ? out : [now.toISOString().slice(0, 7)];
}

export function createRedisCostStore(redis: RedisClient, clock: () => Date = () => new Date()): CostStore {
  const usageKey = (month: string) => `${keyPrefix()}:cost:usage:${month}`;
  const thresholdKey = `${keyPrefix()}:cost:thresholds`;
  return {
    name: 'redis',
    insertUsage: (row) =>
      guarded('cost.insert', async () => {
        const r = normaliseUsageRow(row, clock);
        const key = usageKey(r.created_at.slice(0, 7));
        await redis.multi().rpush(key, JSON.stringify(r)).expire(key, MONTH_TTL_SEC).exec();
      }),
    usageSince: (sinceIso, provider) =>
      guarded('cost.usage', async () => {
        const rows: CostUsageRow[] = [];
        for (const month of monthsBetween(sinceIso, clock())) {
          for (const raw of await redis.lrange(usageKey(month), 0, -1)) {
            const r = JSON.parse(raw) as CostUsageRow;
            if (r.created_at >= sinceIso && (provider === undefined || r.provider === provider)) rows.push(r);
          }
        }
        return rows;
      }),
    threshold: (provider) =>
      guarded('cost.threshold', async () => {
        const raw = await redis.hget(thresholdKey, provider);
        return raw ? (JSON.parse(raw) as CostThresholdRow) : null;
      }),
    upsertThreshold: (row) =>
      guarded('cost.upsertThreshold', async () => {
        await redis.hset(thresholdKey, row.provider, JSON.stringify(row));
      }),
  };
}
