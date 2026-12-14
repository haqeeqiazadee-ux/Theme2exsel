// Voyage rate limits (live finding 2026-11-14: back-to-back /internal/ingest calls failed with a plain
// Error and succeeded a minute later; the account is on Voyage's low default limits, about 3 RPM and
// 10K TPM). NEW, because no generic retry/backoff helper exists in yousell src/lib (searched `retry`,
// `backoff`, `jitter`, `p-retry`: only shopify/client.ts shopifyGraphQLWithRetry and
// webhooks/delivery.ts retryWebhook, both bound to their own clients). yousell embedders/voyage.ts is
// WRAPPED, never edited:
//  - classify: voyage.ts throws `Voyage <status>: ...`; this maps it to a coded VoyageError
//    (voyage_429, voyage_http_<n>, voyage_transport), the code the ingest response reports;
//  - backoff: 429 and 5xx are retried with exponential backoff and full jitter, honouring a
//    Retry-After hint (the egress guard notes the header for api.voyageai.com, host-bindings.ts,
//    since voyage.ts never exposes the response);
//  - pacing: a token-per-minute and request-per-minute budget (ENVISION_EMBED_TPM / _RPM) over a
//    sliding 60 s window; a document batch is split so each request fits the budget, and each
//    request waits until the window has room. In-process: one ingest runs at a time (ingest lease).
import type { DenseEmbedder } from '@/lib/ai/rag/embeddings';
import type { ImageEmbedder, ImageInput } from './multimodal-embedder';

export class VoyageError extends Error {
  constructor(
    readonly code: string,
    readonly status: number | null,
  ) {
    super(code);
    this.name = 'VoyageError';
  }
}

/** Maps any Voyage failure to a coded error (no response body or key is kept). */
export function classifyVoyageError(err: unknown): VoyageError {
  if (err instanceof VoyageError) return err;
  if ((err as { code?: unknown })?.code === 'voyage_request_exceeds_tpm') return new VoyageError('voyage_request_exceeds_tpm', null);
  const msg = err instanceof Error ? err.message : String(err);
  const m = /^voyage(?:-mm)? (?:http )?(\d{3})\b/i.exec(msg) ?? /^Voyage (\d{3}):/.exec(msg);
  if (m) {
    const status = Number(m[1]);
    return new VoyageError(status === 429 ? 'voyage_429' : `voyage_http_${status}`, status);
  }
  if (/VOYAGE_API_KEY/.test(msg)) return new VoyageError('voyage_not_configured', null);
  if (/abort|timeout/i.test(msg)) return new VoyageError('voyage_timeout', null);
  return new VoyageError('voyage_transport', null);
}

const retryable = (e: VoyageError) =>
  e.status === 429 || (e.status !== null && e.status >= 500) || e.code === 'voyage_transport' || e.code === 'voyage_timeout';

// Retry-After hints noted by the egress guard (seconds), consumed by the next backoff. Held on a
// globalThis symbol: bootstrap.mjs (egress guard) and app.mjs are separate bundles with separate
// copies of this module.
const HINT = Symbol.for('envision-assistant.voyage-retry-after');
type HintSlot = { [HINT]?: number | null };
export function noteVoyageRetryAfter(header: string | null): void {
  if (!header) return;
  const n = Number(header);
  const sec = Number.isFinite(n) ? n : Math.max(0, (Date.parse(header) - Date.now()) / 1000);
  if (Number.isFinite(sec) && sec >= 0) (globalThis as HintSlot)[HINT] = sec;
}
function takeRetryAfter(): number | null {
  const g = globalThis as HintSlot;
  const v = g[HINT] ?? null;
  g[HINT] = null;
  return v;
}

export interface BackoffPolicy {
  readonly maxAttempts: number;
  readonly baseMs: number;
  readonly capMs: number;
  /**
   * Longest single wait this caller accepts. A Retry-After is honoured IN FULL (Codex C1 R1 #6);
   * when it exceeds this (or the caller's remaining deadline) the call fails with
   * voyage_429_deferred instead of retrying early.
   */
  readonly maxWaitMs: number;
}
/** Ingest: patient (the nightly job holds a heartbeat lease). Query: one quick retry inside a turn. */
export const DOCUMENT_BACKOFF: BackoffPolicy = { maxAttempts: 6, baseMs: 2_000, capMs: 65_000, maxWaitMs: 15 * 60_000 };
export const QUERY_BACKOFF: BackoffPolicy = { maxAttempts: 2, baseMs: 300, capMs: 1_500, maxWaitMs: 1_500 };

export type Sleep = (ms: number) => Promise<void>;
const realSleep: Sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function withVoyageBackoff<T>(
  fn: (attempt: number) => Promise<T>,
  policy: BackoffPolicy,
  opts: { sleep?: Sleep; random?: () => number; deadlineAt?: number; clock?: () => number } = {},
): Promise<T> {
  const sleep = opts.sleep ?? realSleep;
  const random = opts.random ?? Math.random;
  const clock = opts.clock ?? (() => Date.now());
  for (let attempt = 1; ; attempt++) {
    try {
      return await fn(attempt);
    } catch (err) {
      // A lost lease or a passed deadline (the turn/ingest abort reason) is never retried or recoded.
      const code = (err as { code?: unknown })?.code;
      if (code === 'lease_lost' || code === 'turn_deadline') throw err;
      const e = classifyVoyageError(err);
      if (!retryable(e) || attempt >= policy.maxAttempts) throw e;
      const hintSec = e.status === 429 ? takeRetryAfter() : null;
      const expo = Math.min(policy.capMs, policy.baseMs * 2 ** (attempt - 1));
      const jittered = Math.floor(random() * expo); // full jitter
      const wait = hintSec !== null ? Math.max(Math.ceil(hintSec * 1000), jittered) : jittered;
      const room = Math.min(policy.maxWaitMs, opts.deadlineAt !== undefined ? opts.deadlineAt - clock() : Number.POSITIVE_INFINITY);
      if (wait > room) throw new VoyageError(hintSec !== null ? 'voyage_429_deferred' : e.code, e.status);
      await sleep(wait);
    }
  }
}

/** Conservative token estimate for pacing (Voyage counts ~4 chars/token for English; 3 errs high). */
export function estimateTokens(text: string): number {
  return Math.ceil(text.length / 3) + 1;
}

export interface Pacer {
  /** Ingest lane: waits until a request of `tokens` fits the per-minute budgets, then books it. */
  acquire(tokens: number): Promise<void>;
  /**
   * Query lane (D1, BACKLOG item 6): books a request of `tokens` only if the window admits it
   * within `maxWaitMs`; otherwise books nothing and resolves false at once, so the caller skips the
   * dense leg and searches sparse-only. It never queues behind ingest acquisitions.
   */
  admit?(tokens: number, maxWaitMs: number): Promise<boolean>;
  readonly tpm: number;
  readonly rpm: number;
}

export class PacerRequestTooLarge extends Error {
  readonly code = 'voyage_request_exceeds_tpm';
}

/**
 * One window shared by ingest and customer queries (the same Voyage account), with PER-LANE
 * accounting (Codex D1 R1 #1):
 *  - ingest is guaranteed rpm - reservedQueryRpm requests (and the matching TPM share) per minute;
 *  - queries always have their reserved share (reservedQueryRpm and its TPM share), and may burst
 *    into ingest's share only while NO ingest request is waiting. So while ingest waits, queries
 *    hold at most their reserved slots and ingest's slots free up within one window: neither lane
 *    can starve the other;
 *  - every booking also respects the account totals (rpm, tpm).
 * reservedQueryRpm applies only when rpm > reservedQueryRpm (with rpm 3 and 1 reserved, ingest gets
 * 2 RPM guaranteed). With no reservation queries only use capacity ingest is not waiting for.
 */
export function createPacer(opts: { tpm: number; rpm: number; reservedQueryRpm?: number; clock?: () => number; sleep?: Sleep }): Pacer {
  const clock = opts.clock ?? (() => Date.now());
  const sleep = opts.sleep ?? realSleep;
  type Lane = 'ingest' | 'query';
  const log: Array<{ at: number; tokens: number; lane: Lane }> = [];
  let chain: Promise<void> = Promise.resolve();
  let ingestWaiting = false;
  const reserve = opts.rpm > 0 && (opts.reservedQueryRpm ?? 0) > 0 && opts.rpm > (opts.reservedQueryRpm ?? 0) ? Math.floor(opts.reservedQueryRpm!) : 0;
  const ingestRpm = opts.rpm > 0 ? opts.rpm - reserve : 0;
  const ingestTpm = opts.tpm > 0 && opts.rpm > 0 ? Math.floor((opts.tpm * ingestRpm) / opts.rpm) : opts.tpm;
  const queryTpm = opts.tpm > 0 ? opts.tpm - ingestTpm : 0;
  const WINDOW = 60_000;

  /** Would a `lane` request of `tokens` fit among the entries alive at time t? */
  const fitsAt = (t: number, tokens: number, lane: Lane, burst: boolean): boolean => {
    let n = 0;
    let used = 0;
    let laneN = 0;
    let laneUsed = 0;
    for (const e of log) {
      if (e.at <= t - WINDOW) continue;
      n++;
      used += e.tokens;
      if (e.lane === lane) {
        laneN++;
        laneUsed += e.tokens;
      }
    }
    const totalOk = (opts.rpm <= 0 || n < opts.rpm) && (opts.tpm <= 0 || used + tokens <= opts.tpm);
    if (!totalOk) return false;
    if (lane === 'ingest') return (opts.rpm <= 0 || laneN < ingestRpm) && (opts.tpm <= 0 || laneUsed + tokens <= ingestTpm);
    if (burst) return true; // no ingest waiting: queries may use any free capacity
    return (opts.rpm <= 0 || laneN < reserve) && (opts.tpm <= 0 || laneUsed + tokens <= queryTpm);
  };
  /** ms until the request fits (0 = now; Infinity = never, with the current log). */
  const waitFor = (now: number, tokens: number, lane: Lane, burst: boolean): number => {
    while (log.length && log[0].at <= now - WINDOW) log.shift();
    if (fitsAt(now, tokens, lane, burst)) return 0;
    for (const e of log) {
      const t = e.at + WINDOW + 1; // the moment this entry has left the window
      if (fitsAt(t, tokens, lane, burst)) return t - now;
    }
    return Number.POSITIVE_INFINITY;
  };
  const acquireOne = async (tokens: number) => {
    // Codex C1 R1 #7: no "empty window" bypass; a request larger than the lane budget is refused.
    if (opts.tpm > 0 && tokens > ingestTpm) throw new PacerRequestTooLarge(`request of ${tokens} tokens exceeds ${ingestTpm} ingest TPM`);
    ingestWaiting = true;
    try {
      for (;;) {
        const now = clock();
        const w = waitFor(now, tokens, 'ingest', false);
        if (w === 0) {
          log.push({ at: now, tokens, lane: 'ingest' });
          return;
        }
        await sleep(Math.max(50, Number.isFinite(w) ? w : WINDOW));
      }
    } finally {
      ingestWaiting = false;
    }
  };
  const admit = async (tokens: number, maxWaitMs: number): Promise<boolean> => {
    // Above the total account TPM can never fit. A query above its reserved share may still burst
    // into idle ingest capacity, so do not reject it before waitFor() applies the burst rule.
    if (opts.tpm > 0 && tokens > opts.tpm) return false;
    const deadline = clock() + Math.max(0, maxWaitMs);
    for (;;) {
      const now = clock();
      // Codex D1 R1 #2: the deadline is checked on EVERY pass, after any sleep and before booking,
      // so an overshooting timer can never admit late.
      if (now > deadline) return false;
      const w = waitFor(now, tokens, 'query', !ingestWaiting);
      if (w === 0) {
        log.push({ at: now, tokens, lane: 'query' }); // check + book in one synchronous step
        return true;
      }
      if (!Number.isFinite(w) || now + w > deadline) return false;
      await sleep(Math.max(1, w));
    }
  };
  return {
    tpm: opts.tpm,
    rpm: opts.rpm,
    admit,
    acquire(tokens) {
      const next = chain.then(() => acquireOne(tokens));
      chain = next.catch(() => undefined);
      return next;
    },
  };
}

/** Per-request token budget: tpm / rpm, so rpm requests a minute fit the TPM window. */
export function requestBudget(pacer?: Pacer): number {
  // (per request; with a query reservation the ingest lane gets the same per-request share)
  return pacer && pacer.tpm > 0 ? Math.max(1, Math.floor(pacer.tpm / Math.max(1, pacer.rpm))) : Number.POSITIVE_INFINITY;
}

/** Splits texts into consecutive groups whose estimated tokens fit `budget` (one text at least). */
export function splitByBudget(texts: readonly string[], budget: number, maxItems = 128): string[][] {
  const out: string[][] = [];
  let cur: string[] = [];
  let n = 0;
  for (const t of texts) {
    const k = estimateTokens(t);
    if (cur.length && (n + k > budget || cur.length >= maxItems)) {
      out.push(cur);
      cur = [];
      n = 0;
    }
    cur.push(t);
    n += k;
  }
  if (cur.length) out.push(cur);
  return out;
}

/** A single text never exceeds the per-request budget (Voyage would truncate it anyway). */
export function fitText(text: string, budget: number): string {
  if (!Number.isFinite(budget)) return text;
  const maxChars = Math.max(1, (budget - 1) * 3);
  return text.length > maxChars ? text.slice(0, maxChars) : text;
}

/** Spend reservation per paid attempt (src/knowledge/funding.ts RetrievalFunding). */
export interface AttemptFunding {
  run<T>(worstCaseUsd: number, fn: () => Promise<T>): Promise<{ readonly funded: true; readonly value: T } | { readonly funded: false; readonly reason: string }>;
}

interface PacedOpts {
  readonly pacer?: Pacer;
  readonly policy: BackoffPolicy;
  readonly sleep?: Sleep;
  /**
   * Codex C1 R1 #5: when given, EVERY attempt (retries included) first reserves its worst-case
   * cost through the spend reservation and settles it after. A getter, because the reservation
   * store (Redis) is created after the embedders; returning undefined refuses the call.
   */
  readonly funding?: () => AttemptFunding | undefined;
  /** USD per 1M tokens for the reservation (config spend.embedPerM / imageEmbed.pricePerM). */
  readonly pricePerM?: number;
  /**
   * Query lane (D1): admission through pacer.admit() within maxWaitMs; when the window cannot take
   * the request in time the call fails at once with voyage_query_budget (no wait, no paid call) and
   * the caller searches sparse-only.
   */
  readonly admission?: { readonly maxWaitMs: number };
}

/** One paid attempt: paced (booked in the TPM/RPM window) and funded, every time it is tried. */
async function attempt<T>(opts: PacedOpts, tokens: number, fn: () => Promise<T>): Promise<T> {
  if (opts.admission && opts.pacer?.admit) {
    if (!(await opts.pacer.admit(tokens, opts.admission.maxWaitMs))) throw new VoyageError('voyage_query_budget', null);
  } else {
    await opts.pacer?.acquire(tokens);
  }
  if (!opts.funding) return fn();
  const funding = opts.funding();
  if (!funding) throw new VoyageError('voyage_unfunded', null);
  const r = await funding.run((tokens * (opts.pricePerM ?? 0.06)) / 1_000_000, fn);
  if (!r.funded) throw new VoyageError('voyage_unfunded', null);
  return r.value;
}

/**
 * A paced, funded, backed-off view of a yousell DenseEmbedder: each request carries at most
 * tpm / rpm estimated tokens (texts longer than that are cut to it), and each attempt is booked and
 * funded separately, so retries are counted too.
 */
export function pacedDenseEmbedder(inner: DenseEmbedder, opts: PacedOpts): DenseEmbedder {
  const budget = requestBudget(opts.pacer);
  const call = (texts: string[]): Promise<number[][]> => {
    const tokens = texts.reduce((n, t) => n + estimateTokens(t), 0);
    return withVoyageBackoff(
      () => attempt(opts, tokens, () => (inner.embedBatch ? inner.embedBatch(texts) : Promise.all(texts.map((t) => inner.embed(t))))),
      opts.policy,
      { sleep: opts.sleep },
    );
  };
  return {
    name: inner.name, // unchanged: the deterministic-embedder checks compare names
    dim: inner.dim,
    async embed(text: string) {
      return (await call([fitText(text, budget)]))[0];
    },
    async embedBatch(texts: string[]) {
      const out: number[][] = [];
      for (const group of splitByBudget(texts.map((t) => fitText(t, budget)), budget)) out.push(...(await call(group)));
      return out;
    },
  };
}

/**
 * The multimodal embedder, paced by image tokens (tokensPerImage each, conservative) and funded per
 * attempt; a batch is split so each request fits the per-request budget (at least one image).
 */
export function pacedImageEmbedder(inner: ImageEmbedder, opts: PacedOpts & { tokensPerImage: number }): ImageEmbedder {
  const budget = requestBudget(opts.pacer);
  if (opts.pacer && opts.pacer.tpm > 0 && opts.tokensPerImage > opts.pacer.tpm) {
    throw new Error(`image pacing: ${opts.tokensPerImage} tokens per image exceeds ${opts.pacer.tpm} TPM`);
  }
  const perRequest = Number.isFinite(budget) ? Math.max(1, Math.floor(budget / opts.tokensPerImage)) : 128;
  return {
    name: inner.name,
    dim: inner.dim,
    async embedImages(images: readonly ImageInput[]) {
      const out: number[][] = [];
      for (let i = 0; i < images.length; i += perRequest) {
        const group = images.slice(i, i + perRequest);
        out.push(...(await withVoyageBackoff(() => attempt(opts, group.length * opts.tokensPerImage, () => inner.embedImages(group)), opts.policy, { sleep: opts.sleep })));
      }
      return out;
    },
  };
}
