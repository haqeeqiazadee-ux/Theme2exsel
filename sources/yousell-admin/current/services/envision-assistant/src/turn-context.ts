// Per-turn execution context (Codex R2 P1): the turn's abort signal (lease lost or hard deadline)
// and its ownership fence, carried through AsyncLocalStorage so that code the service does not own
// still honours them:
//  - the process fetch wrapper (host-bindings.ts installEgressGuard) merges the turn signal into
//    every outbound request, so yousell's router (AI SDK -> globalThis.fetch) and Voyage embedder
//    calls are cancelled when the turn is;
//  - the fenced checkpointer (redis/fenced-saver.ts) runs the fence before every checkpoint write.
// bootstrap.mjs and app.mjs are separate bundles, so the store lives on a globalThis symbol.
import { AsyncLocalStorage } from 'node:async_hooks';

export interface TurnContext {
  readonly signal: AbortSignal;
  /** Throws when this turn no longer owns its session lease. */
  readonly fence: () => Promise<void>;
  /**
   * The turn's uploaded image (data URL), held ONLY here, in memory, for the life of the turn
   * (Codex C1 R1 #9): it never enters a graph state channel, so no checkpoint ever contains it.
   */
  readonly imageB64?: string;
}

const KEY = Symbol.for('envision-assistant.turn-context');

function store(): AsyncLocalStorage<TurnContext> {
  const g = globalThis as unknown as Record<symbol, AsyncLocalStorage<TurnContext> | undefined>;
  return (g[KEY] ??= new AsyncLocalStorage<TurnContext>());
}

export function runInTurnContext<T>(ctx: TurnContext, fn: () => Promise<T>): Promise<T> {
  return store().run(ctx, fn);
}

export function currentTurnContext(): TurnContext | undefined {
  return store().getStore();
}

export class LeaseLostError extends Error {
  readonly code = 'lease_lost';
  constructor() {
    super('session lease lost');
    this.name = 'LeaseLostError';
  }
}

export class TurnDeadlineError extends Error {
  readonly code = 'turn_deadline';
  constructor() {
    super('turn deadline exceeded');
    this.name = 'TurnDeadlineError';
  }
}

/** Host -> request timeout (ms). Voyage's embedder has no timeout and no fetchFn option. */
export function hostTimeouts(env: NodeJS.ProcessEnv = process.env): ReadonlyMap<string, number> {
  const voyage = Number(env.ENVISION_VOYAGE_TIMEOUT_MS ?? 10_000);
  return new Map([['api.voyageai.com', Number.isFinite(voyage) && voyage > 0 ? voyage : 10_000]]);
}

/** The signal an outbound request must carry: its own, the turn's, and the host timeout. */
export function requestSignal(host: string, own: AbortSignal | null | undefined, timeouts: ReadonlyMap<string, number>): AbortSignal | undefined {
  const signals: AbortSignal[] = [];
  if (own) signals.push(own);
  const turn = currentTurnContext()?.signal;
  if (turn) signals.push(turn);
  const ms = timeouts.get(host);
  if (ms) signals.push(AbortSignal.timeout(ms));
  if (signals.length === 0) return undefined;
  return signals.length === 1 ? signals[0] : AbortSignal.any(signals);
}
