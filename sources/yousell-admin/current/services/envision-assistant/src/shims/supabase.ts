// Host binding for `@/lib/supabase` (yousell-admin src/lib/supabase.ts).
// The assistant has no Supabase connection. The only bundled yousell modules that import this
// are the cost monitor pair, so this shim implements exactly the query shapes they use and
// delegates them to the INJECTED cost store (src/cost-store.ts). Any other table or shape
// resolves to an error result (never a silent success), so an unexpected new caller is visible.
import { getCostStore } from '../cost-store';

type Filter = { op: 'eq' | 'gte'; column: string; value: unknown };
type Result = { data: unknown; error: { message: string } | null };

export interface RecordedDbCall {
  readonly table: string;
  readonly op: string;
  readonly at: string;
}

/** Bounded audit of shim calls (names only, no row values), for /health and tests. */
export const recordedDbCalls: RecordedDbCall[] = [];
const MAX_RECORDED = 200;

function note(table: string, op: string): void {
  recordedDbCalls.push({ table, op, at: new Date().toISOString() });
  if (recordedDbCalls.length > MAX_RECORDED) recordedDbCalls.splice(0, recordedDbCalls.length - MAX_RECORDED);
}

function unbound(table: string, op: string): Result {
  return { data: null, error: { message: `host_binding_unbound:${table}.${op}` } };
}

async function execute(table: string, op: string, filters: Filter[], row: unknown, single: boolean): Promise<Result> {
  note(table, op);
  const store = getCostStore();
  const eq = (col: string) => filters.find((f) => f.op === 'eq' && f.column === col)?.value;
  const gte = (col: string) => filters.find((f) => f.op === 'gte' && f.column === col)?.value;

  if (table === 'ai_usage_log' && op === 'insert') {
    const rows = Array.isArray(row) ? row : [row];
    for (const r of rows) await store.insertUsage((r ?? {}) as Record<string, unknown>);
    return { data: null, error: null };
  }
  if (table === 'ai_usage_log' && op === 'select') {
    const since = typeof gte('created_at') === 'string' ? String(gte('created_at')) : '1970-01-01T00:00:00.000Z';
    const provider = eq('provider');
    const data = await store.usageSince(since, provider === undefined ? undefined : String(provider));
    return { data, error: null };
  }
  if (table === 'ai_cost_thresholds' && op === 'select') {
    const data = await store.threshold(String(eq('provider') ?? ''));
    if (single && !data) return { data: null, error: { message: 'host_binding_no_rows' } };
    return { data: single ? data : data ? [data] : [], error: null };
  }
  if (table === 'ai_cost_thresholds' && op === 'upsert') {
    await store.upsertThreshold(row as { provider: string });
    return { data: null, error: null };
  }
  return unbound(table, op);
}

function builder(table: string): unknown {
  let op = 'select';
  let single = false;
  let row: unknown;
  const filters: Filter[] = [];
  const chain: Record<string, unknown> = {};
  for (const m of ['select', 'order', 'limit', 'range', 'in', 'neq', 'lte', 'gt', 'lt', 'match', 'is']) {
    chain[m] = () => chain;
  }
  chain.eq = (column: string, value: unknown) => {
    filters.push({ op: 'eq', column, value });
    return chain;
  };
  chain.gte = (column: string, value: unknown) => {
    filters.push({ op: 'gte', column, value });
    return chain;
  };
  chain.single = () => {
    single = true;
    return chain;
  };
  chain.maybeSingle = chain.single;
  for (const m of ['insert', 'upsert', 'update', 'delete']) {
    chain[m] = (value?: unknown) => {
      op = m;
      row = value;
      return chain;
    };
  }
  chain.then = (resolve: (r: Result) => unknown, reject?: (e: unknown) => unknown) =>
    execute(table, op, filters, row, single).then(resolve, (e: unknown) =>
      reject ? reject(e) : resolve({ data: null, error: { message: e instanceof Error ? e.message : 'cost_store_error' } }),
    );
  return chain;
}

const client = {
  from: (table: string) => builder(table),
  rpc: () => Promise.resolve({ data: null, error: { message: 'host_binding_rpc_disabled' } }),
};

// Same export names as yousell's src/lib/supabase.ts.
export const supabase = client as unknown;
export const supabaseAdmin = client as unknown as {
  from: (table: string) => any; // eslint-disable-line @typescript-eslint/no-explicit-any
};
