// Redis persistence for yousell's BudgetStore contract (src/lib/ops/modal-budget-meter.ts).
// The yousell contract is synchronous and immutable ("callers own the backing - Redis / Postgres
// in production - same contract"), so the ledger appends events durably to a Redis list and hands
// back yousell's own makeInMemoryStore() snapshot, on which checkBudget/enforceBudget run unchanged.
import {
  checkBudget,
  enforceBudget,
  makeInMemoryStore,
  recordUsage,
  type BudgetCheck,
  type BudgetStore,
  type EnforcementResult,
  type UsageEvent,
} from '@/lib/ops/modal-budget-meter';
import { guarded, keyPrefix, type RedisClient } from './client';

export interface RedisBudgetLedger {
  append(event: UsageEvent): Promise<void>;
  snapshot(): Promise<BudgetStore>;
  check(ceilingUsd: number): Promise<BudgetCheck>;
  enforce(ceilingUsd: number, nextCostUsd: number): Promise<EnforcementResult>;
}

export function createRedisBudgetLedger(redis: RedisClient, ledgerName: string, ttlSec = 40 * 24 * 3600): RedisBudgetLedger {
  const key = `${keyPrefix()}:budget:${ledgerName}`;
  const snapshot = () =>
    guarded('budget.snapshot', async () => {
      const raw = await redis.lrange(key, 0, -1);
      return makeInMemoryStore(raw.map((r) => JSON.parse(r) as UsageEvent));
    });
  return {
    async append(event) {
      // yousell's validator decides what a valid event is; an invalid one is refused, never stored.
      const { error } = recordUsage(makeInMemoryStore(), event);
      if (error) throw new Error(error);
      await guarded('budget.append', async () => {
        await redis.multi().rpush(key, JSON.stringify(event)).expire(key, ttlSec).exec();
      });
    },
    snapshot,
    async check(ceilingUsd) {
      return checkBudget(await snapshot(), ceilingUsd);
    },
    async enforce(ceilingUsd, nextCostUsd) {
      return enforceBudget(await snapshot(), ceilingUsd, nextCostUsd);
    },
  };
}
