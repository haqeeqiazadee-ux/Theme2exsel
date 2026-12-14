// Counts the HTTP requests a model call really makes, so spend settlement can see retries that the
// router cannot report. The AI SDK's generateText() retries a retryable failure twice by default
// (ai@6 dist: `maxRetries = 2`; yousell's router passes no maxRetries and the SDK has no global
// override), and RouteResult.attempts counts router attempts only. installEgressGuard() (the
// process-wide fetch wrapper, host-bindings.ts) calls noteProviderCall() for every outbound request;
// countingProviderCalls() scopes the count to one model call through AsyncLocalStorage.
//
// bootstrap.mjs and app.mjs are separate bundles, so the store lives on a globalThis symbol: both
// copies of this module share one AsyncLocalStorage and one "hook installed" flag.
import { AsyncLocalStorage } from 'node:async_hooks';

interface Counter {
  calls: number;
}
interface Shared {
  readonly als: AsyncLocalStorage<Counter>;
  hookInstalled: boolean;
}

const KEY = Symbol.for('envision-assistant.provider-calls');

function shared(): Shared {
  const g = globalThis as unknown as Record<symbol, Shared | undefined>;
  return (g[KEY] ??= { als: new AsyncLocalStorage<Counter>(), hookInstalled: false });
}

/** Called by the fetch wrapper for every outbound request. Outside a counted call it is a no-op. */
export function noteProviderCall(): void {
  const c = shared().als.getStore();
  if (c) c.calls++;
}

/** Set by the fetch wrapper when it is installed; without it a count of 0 means "not observed". */
export function markProviderCallHookInstalled(installed = true): void {
  shared().hookInstalled = installed;
}

export interface CountedCall<T> {
  readonly value: T;
  /** HTTP requests made inside fn; null when no fetch hook is installed (count not observable). */
  readonly httpCalls: number | null;
}

export async function countingProviderCalls<T>(fn: () => Promise<T>): Promise<CountedCall<T>> {
  const s = shared();
  const counter: Counter = { calls: 0 };
  const value = await s.als.run(counter, fn);
  return { value, httpCalls: s.hookInstalled ? counter.calls : null };
}
