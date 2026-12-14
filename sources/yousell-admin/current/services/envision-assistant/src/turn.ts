// One assistant turn: session lease -> event claim -> rate limits -> graph (checkpointed per session
// thread) -> session event log -> tracing. One correlation id per turn is the LangSmith root run id
// AND (dashes stripped) the Langfuse trace id. Redaction runs once, before both exporters.
//
// Serialisation and idempotency (Codex R1 finding 3):
//  - every turn on a session holds that session's lease (the existing expiring semaphore,
//    src/redis/semaphore.ts, limit 1) for the whole graph run, so two requests can never mutate the
//    same checkpoint concurrently; a second concurrent request gets 'busy' (409) without running;
//  - the event_id is claimed atomically BEFORE the graph runs (SessionLog.claimEvent); a duplicate
//    gets the stored outcome back without executing, an in-flight duplicate gets 'busy';
//  - any mutation (a filter change) MUST carry last_seen_seq; without it the turn is refused.
//
// Lease lifetime (Codex R2 P1):
//  - a heartbeat renews the lease every TTL/3 through the semaphore's OWNER-CHECKED renew(); a failed
//    or refused renewal aborts the turn (ownership lost);
//  - a hard turn deadline below the lease TTL (cfg.session.turnDeadlineMs) aborts the turn. The abort
//    signal goes into graph.invoke and, through the turn context (turn-context.ts), into every
//    outbound fetch the router and the Voyage embedder make;
//  - checkpoints are EPOCH-ISOLATED (Codex R2b, redis/epoch-threads.ts): the graph runs on
//    `${sid}#${epoch}` (epoch = the lease's fencing token), seeded from the session's committed
//    thread; the committed pointer moves to it only in the fenced commit script, atomically with
//    the session-log event and the outcome. A turn that lost its lease commits nothing and answers
//    'lease_lost'; any checkpoint writes it still finishes land in its own unreachable thread.
//    (redis/fenced-saver.ts remains only as a cheap early abort, not as the safety mechanism.)
// Event claims are owner-scoped and expire (session-log.ts), and cleanup failures are logged through
// the sanitising console wrapper (logging.ts) instead of being swallowed.
//
// Card C1: the viewer (sid + trade_customer_id) comes ONLY from the verified assertion and is handed
// to the graph's tools; the request body's typed `action` / `image` are passed through as data. The
// session index (redis/session-index.ts) enforces the 24 h absolute limit and records every
// correlation id and checkpoint thread for /assistant/forget. ui_actions come only from the graph's
// tool node; the answer is HTML-escaped at this boundary (text-node safe).
import { randomUUID } from 'node:crypto';
import type { RateStore } from '@/lib/core/guardrails/rate-limiter';
import { keyFor } from '@/lib/core/guardrails/rate-limiter';
import { scoreTrace } from '@/lib/langfuse-client';
import type { ServiceConfig } from './config';
import { buildGraph, turnInput, type ToolAction, type TurnStateT } from './graph';
import type { ImageQuery } from './knowledge/image-search';
import type { SessionIndex } from './redis/session-index';
import { escapeText } from './tools/ui-actions';
import type { AssertionClaims } from './http/assertion';
import type { ResultSet, SearchFilters } from './knowledge/result-contract';
import { errorCode } from './logging';
import { epochThreadId, saverOf, seedEpochThread } from './redis/epoch-threads';
import type { SemaphoreLease, Semaphores } from './redis/semaphore';
import { LeaseLostError, runInTurnContext } from './turn-context';
import { holdLease } from './redis/lease-heartbeat';
import type { SessionLog } from './redis/session-log';
import { exportTurnToLangfuse, type ExportStatus } from './tracing/langfuse';
import type { LangSmithWriter, WriteStatus } from './tracing/langsmith';
import { redactForTrace } from './tracing/redact';

const AGENT = 'envision-assistant';

export interface TurnDeps {
  readonly cfg: ServiceConfig;
  readonly graph: ReturnType<typeof buildGraph>;
  readonly rate: RateStore;
  readonly sessionLog: SessionLog;
  readonly semaphores: Semaphores;
  readonly langsmith: LangSmithWriter;
  readonly fetchFn?: typeof fetch;
  /** Absolute-TTL check and erasure index; absent in unit tests that do not need them. */
  readonly sessionIndex?: SessionIndex;
}

export interface TurnRequest {
  readonly message: string;
  readonly event_id?: string;
  readonly tab_id?: string;
  readonly last_seen_seq?: number;
  readonly filters?: SearchFilters;
  readonly has_image?: boolean;
  /** Typed widget action (validated by app.ts TurnBody). */
  readonly action?: ToolAction;
  /** Image route input (barcodes / OCR text / small image), validated by app.ts TurnBody. */
  readonly image?: ImageQuery;
}

export type TurnOutcome =
  | { kind: 'ok'; body: Record<string, unknown> }
  | { kind: 'rate_limited'; reason: string; retryAfterSec: number }
  | { kind: 'stale'; currentSeq: number }
  | { kind: 'seq_required' }
  | { kind: 'busy' }
  | { kind: 'lease_lost' }
  | { kind: 'timeout' }
  | { kind: 'session_expired' };

/**
 * A request is a mutation of shared session state when it changes the filters or proposes a cart
 * line (plan 12.3 "a mutation such as a cart proposal or filter change based on an out-of-date seq
 * is rejected"; Codex C1 R1 #10): both need last_seen_seq and are refused when it is stale.
 */
export function isMutation(req: TurnRequest): boolean {
  return req.filters !== undefined || req.action?.tool === 'add_to_cart';
}

export async function runTurn(deps: TurnDeps, claims: AssertionClaims, req: TurnRequest): Promise<TurnOutcome> {
  const sid = claims.sid;
  const mutation = isMutation(req);
  if (mutation && req.last_seen_seq === undefined) return { kind: 'seq_required' };
  // Plan 12.1: 24 h absolute limit, held here too (WP rotates the session; this refuses an old sid).
  if (deps.sessionIndex && (await deps.sessionIndex.admit(sid)) === 'expired') return { kind: 'session_expired' };

  const { turnLeaseMs, turnDeadlineMs } = deps.cfg.session;
  // The epoch counter outlives every epoch thread (threads expire with the idle TTL).
  const acquired = await deps.semaphores.acquire(`turn:${sid}`, 1, turnLeaseMs, undefined, { epochTtlMs: deps.cfg.session.idleTtlSec * 2000 });
  if (!acquired) return { kind: 'busy' };
  const held = holdLease(deps.semaphores, acquired, turnLeaseMs, turnDeadlineMs);
  const fence = () => deps.semaphores.fence(held.current());
  const assertOwner = async () => {
    await held.assertOwner();
  };
  const correlationId = randomUUID();
  const eventId = req.event_id ?? correlationId;
  let claimed = false;
  let completed = false;
  try {
    // Recorded before anything can be traced, so erasure finds every trace of this session.
    await deps.sessionIndex?.record(sid, { correlationId, threadId: epochThreadId(sid, acquired.epoch) });
    const claim = await deps.sessionLog.claimEvent(sid, eventId, fence());
    if (claim.status === 'pending') return { kind: 'busy' };
    if (claim.status === 'done') return { kind: 'ok', body: { ...(claim.outcome as Record<string, unknown>), duplicate: true } };
    claimed = true;

    for (const [key, caps] of [
      [keyFor(AGENT, `session:${sid}`), { perHour: deps.cfg.rate.sessionPerHour }],
      [keyFor(AGENT, `turns:${sid}`), { perDay: deps.cfg.session.turnsPerSession }],
    ] as const) {
      const r = await deps.rate.check(key, caps);
      if (!r.allowed) return { kind: 'rate_limited', reason: r.reason ?? 'rate', retryAfterSec: r.retryAfterSec ?? 60 };
    }
    // Under the lease no other turn can move the seq between this check and the append below.
    if (mutation) {
      const cur = await deps.sessionLog.currentSeq(sid);
      if (req.last_seen_seq! < cur) return { kind: 'stale', currentSeq: cur };
    }

    // This turn's own checkpoint thread, seeded from the committed one (none on a first turn).
    const threadId = epochThreadId(sid, acquired.epoch);
    const saver = saverOf(deps.graph);
    let sessionReset = false;
    if (saver) {
      const committed = await deps.sessionLog.committedThread(sid);
      const seeded = await seedEpochThread(saver, committed, threadId);
      if (committed && !seeded) {
        // The pointer names a checkpoint that is gone (Codex R2c): never continue silently. Drop the
        // stale pointer (fenced), run as a new conversation and tell the client.
        if ((await deps.sessionLog.dropPointer(sid, committed, fence())) === 'fenced') return { kind: 'lease_lost' };
        console.warn('[envision-assistant] committed checkpoint missing; session reset', 'code=checkpoint_missing');
        sessionReset = true;
      }
    }

    const startMs = Date.now();
    let state: TurnStateT;
    try {
      state = (await runInTurnContext({ signal: held.signal, fence: assertOwner, imageB64: req.image?.image_b64 }, () =>
        deps.graph.invoke(
          turnInput(correlationId, req.message, {
            hasImage: req.has_image,
            filters: req.filters,
            viewer: { sid, trade_customer_id: claims.trade_customer_id },
            action: req.action,
            image: req.image,
          }),
          {
            configurable: { thread_id: threadId },
            signal: held.signal,
          },
        ),
      )) as TurnStateT;
    } catch (err) {
      const interrupted = held.lost() || err instanceof LeaseLostError ? 'lease_lost' : held.signal.aborted ? 'turn_deadline' : null;
      await traceTurn(deps, claims, correlationId, req.message, '', startMs, Date.now(), undefined, interrupted ?? (err instanceof Error ? err.name : 'turn_failed'));
      if (interrupted === 'lease_lost') return { kind: 'lease_lost' };
      if (interrupted === 'turn_deadline') return { kind: 'timeout' };
      throw err;
    }
    // The graph may finish after ownership was lost (e.g. a blocked call): the fenced writes below
    // then write nothing.
    if (held.lost()) return { kind: 'lease_lost' };

    const rs: ResultSet | null = state.result_set ?? null;
    const outcome = {
      answer: escapeText(state.final ?? ''),
      answer_escaped: true,
      correlation_id: correlationId,
      route: state.route_decision,
      result_set: rs,
      citations: state.citations ?? [],
      degraded: state.degraded ?? [],
      ui_actions: state.ui_actions ?? [],
      ...(sessionReset ? { session_reset: true } : {}),
    };
    // One fenced commit: event + outcome + committed-checkpoint pointer (session-log.ts APPEND).
    const append = await deps.sessionLog.append(
      sid,
      {
        event_id: eventId,
        tab_id: req.tab_id ?? 'default',
        type: 'turn',
        payload: {
          query: req.message,
          route: state.route_decision?.kind ?? null,
          action: req.action?.tool ?? null,
          result_set_version: rs?.version ?? null,
          top: rs ? rs.items.slice(0, 5).map((i) => i.product_id) : [],
          correlation_id: correlationId,
        },
        ...(rs ? { result_set_id: rs.result_set_id } : {}),
        ...(mutation ? { mutation: true, last_seen_seq: req.last_seen_seq } : {}),
      },
      fence(),
      { outcome, threadId },
    );
    if (append.status === 'fenced') return { kind: 'lease_lost' };
    if (append.status === 'stale') return { kind: 'stale', currentSeq: append.currentSeq };
    completed = true;

    const trace = await traceTurn(deps, claims, correlationId, req.message, state.final, startMs, Date.now(), state);
    return { kind: 'ok', body: { ...outcome, seq: append.seq, trace } };
  } finally {
    held.stop();
    // Absolute retention (Codex C1 R1 #8): every key this turn touched ends by born + 24 h.
    await deps.sessionIndex
      ?.capRetention(sid)
      .catch((err) => console.warn('[envision-assistant] retention cap failed', errorCode(err)));
    if (claimed && !completed) {
      await deps.sessionLog
        .releaseEvent(sid, eventId, fence())
        .catch((err) => console.warn('[envision-assistant] event claim release failed', errorCode(err)));
    }
    await deps.semaphores
      .release(held.current())
      .catch((err) => console.warn('[envision-assistant] session lease release failed', errorCode(err)));
  }
}

async function traceTurn(
  deps: TurnDeps,
  claims: AssertionClaims,
  correlationId: string,
  message: string,
  answer: string,
  startMs: number,
  endMs: number,
  state?: TurnStateT,
  error?: string,
): Promise<{ langsmith: WriteStatus; langfuse: ExportStatus }> {
  const input = redactForTrace(message);
  const output = redactForTrace(answer);
  const nodes = Object.entries(state?.timings ?? {}).map(([name, t]) => ({ name, start: t.start, end: t.end }));
  const metadata = {
    consent: claims.consent,
    trade_customer: claims.trade_customer_id !== null,
    route: state?.route_decision?.kind ?? null,
    route_via: state?.route_decision?.via ?? null,
    guard_in: state?.guard_in_result?.flagged ?? null,
    guard_out: state?.guard_out_result?.flagged ?? null,
    result_set_id: state?.result_set?.result_set_id ?? null,
    result_set_version: state?.result_set?.version ?? null,
    llm_calls: state?.llm_calls ?? [],
    // Tool name, trigger, permission and status only: never a token, an id list or a ui_action.
    tool_calls: (state?.tool_calls ?? []).map((t) => `${t.tool}:${t.trigger}:${t.allowed ? 'allowed' : 'denied'}:${t.status}`),
    ui_action_types: (state?.ui_actions ?? []).map((a) => a.type),
    node_timings_ms: Object.fromEntries(nodes.map((n) => [n.name, n.end - n.start])),
    degraded: state?.degraded ?? [],
  };
  const [langsmith, langfuse] = await Promise.all([
    deps.langsmith.writeTurn({
      correlationId,
      sessionId: claims.sid,
      startMs,
      endMs,
      inputs: { message: input },
      outputs: { answer: output },
      ...(error ? { error } : {}),
      nodes,
      metadata,
    }),
    exportTurnToLangfuse(
      deps.cfg.langfuse,
      { correlationId, sessionId: claims.sid, startMs, endMs, isError: Boolean(error), metadata: { ...metadata, input, output } },
      deps.fetchFn,
    ),
  ]);
  // Guard outcome as a Langfuse score on the same trace (yousell langfuse-client scoreTrace).
  if (langfuse.status === 'sent' && state?.guard_out_result) {
    await scoreTrace({
      traceId: langfuse.traceId,
      name: 'guard_out_pass',
      value: state.guard_out_result.flagged ? 0 : 1,
      dataType: 'NUMERIC',
      source: 'API',
      comment: `correlation_id=${correlationId}`,
    }).catch(() => undefined);
  }
  return { langsmith, langfuse };
}
