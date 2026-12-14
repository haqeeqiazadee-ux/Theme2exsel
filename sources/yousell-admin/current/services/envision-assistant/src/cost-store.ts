// Injected cost store: the host binding that replaces yousell's `@/lib/supabase` for the
// cost monitor (yousell src/lib/ai/cost-monitor.ts + cost-monitor-internals.ts, bundled as-is).
// Those modules only touch two tables: `ai_usage_log` (insert; select cost_usd by provider since
// month start) and `ai_cost_thresholds` (select/upsert by provider). The service binds a
// Redis-backed store in production (src/redis/cost-store.ts) and an in-memory one in tests.
//
// Pattern: digital-marketing-agency host-bindings.ts (explicit binding, injected at boot).

export interface CostUsageRow {
  readonly provider: string;
  readonly cost_usd: number;
  readonly created_at: string;
  readonly [field: string]: unknown;
}

export interface CostThresholdRow {
  readonly provider: string;
  readonly monthly_threshold?: number;
  readonly auto_switch?: boolean;
  readonly [field: string]: unknown;
}

export interface CostStore {
  readonly name: string;
  insertUsage(row: Record<string, unknown>): Promise<void>;
  usageSince(sinceIso: string, provider?: string): Promise<readonly CostUsageRow[]>;
  threshold(provider: string): Promise<CostThresholdRow | null>;
  upsertThreshold(row: CostThresholdRow): Promise<void>;
}

export function normaliseUsageRow(row: Record<string, unknown>, now: () => Date = () => new Date()): CostUsageRow {
  const cost = Number(row.cost_usd ?? 0);
  return {
    ...row,
    provider: String(row.provider ?? 'unknown'),
    cost_usd: Number.isFinite(cost) && cost >= 0 ? cost : 0,
    created_at: typeof row.created_at === 'string' ? row.created_at : now().toISOString(),
  };
}

const MAX_MEMORY_ROWS = 10_000;

export function createMemoryCostStore(): CostStore {
  let rows: readonly CostUsageRow[] = [];
  let thresholds: Readonly<Record<string, CostThresholdRow>> = {};
  return {
    name: 'memory',
    async insertUsage(row) {
      rows = [...rows, normaliseUsageRow(row)].slice(-MAX_MEMORY_ROWS);
    },
    async usageSince(sinceIso, provider) {
      return rows.filter((r) => r.created_at >= sinceIso && (provider === undefined || r.provider === provider));
    },
    async threshold(provider) {
      return thresholds[provider] ?? null;
    },
    async upsertThreshold(row) {
      thresholds = { ...thresholds, [row.provider]: row };
    },
  };
}

let bound: CostStore = createMemoryCostStore();

/** Binds the cost store used by the supabase shim. Call once at boot, before the first turn. */
export function bindCostStore(store: CostStore): void {
  bound = store;
}

export function getCostStore(): CostStore {
  return bound;
}
