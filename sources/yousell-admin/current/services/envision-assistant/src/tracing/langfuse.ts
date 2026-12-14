// Langfuse export for one assistant turn through yousell's EXISTING OTLP helpers
// (src/lib/telemetry/langfuse-otlp.ts, PR 316): buildLangfuseOtlpBody + langfuseOtlpUrl +
// langfuseBasicAuth, and agent-telemetry.flushFailureCode() for redacted error codes. The spike's
// own OTel exporter is NOT carried over. The Langfuse trace id is derived from the correlation id
// (toOtelTraceId strips the UUID dashes), so the same id finds the turn in LangSmith and Langfuse.
// Flush is bounded (5 s timeout) and failures are reported as codes, never thrown into the turn.
import { buildLangfuseOtlpBody, langfuseBasicAuth, langfuseOtlpUrl, toOtelTraceId } from '@/lib/telemetry/langfuse-otlp';
import { flushFailureCode } from '@/lib/telemetry/agent-telemetry';

export interface LangfuseTurn {
  readonly correlationId: string;
  readonly sessionId: string;
  readonly startMs: number;
  readonly endMs: number;
  readonly isError: boolean;
  /** Already redacted by the caller. */
  readonly metadata: Record<string, unknown>;
}

export interface LangfuseEnv {
  readonly host: string;
  readonly publicKey: string;
  readonly secretKey: string;
}

export type ExportStatus = { status: 'sent'; traceId: string } | { status: 'skipped'; reason: string } | { status: 'failed'; code: string; traceId: string };

export async function exportTurnToLangfuse(env: LangfuseEnv, turn: LangfuseTurn, fetchFn: typeof fetch = fetch): Promise<ExportStatus> {
  if (!env.host || !env.publicKey || !env.secretKey) return { status: 'skipped', reason: 'langfuse_not_configured' };
  const { body, traceId } = buildLangfuseOtlpBody({
    name: 'envision-assistant-turn',
    traceId: turn.correlationId,
    startMs: turn.startMs,
    endMs: turn.endMs,
    sessionId: turn.sessionId,
    metadata: { correlation_id: turn.correlationId, ...turn.metadata },
    serviceName: 'envision-assistant',
    isError: turn.isError,
  });
  try {
    const res = await fetchFn(langfuseOtlpUrl(env.host), {
      method: 'POST',
      headers: { 'content-type': 'application/json', authorization: langfuseBasicAuth(env) },
      body,
      signal: AbortSignal.timeout(5_000),
    });
    if (!res.ok) throw new Error(`langfuse_otlp_http_${res.status}`);
    return { status: 'sent', traceId };
  } catch (err) {
    return { status: 'failed', code: flushFailureCode(err), traceId };
  }
}

// ---------------------------------------------------------------------------------------------
// Erasure (plan 12.2: traces are keyed by session id and deleted by session id on withdrawal or
// erasure). yousell src/lib/langfuse-client.ts has NO delete API (scores, datasets, prompts only;
// its request() helper is module-private and GET/POST only), so this is a minimal NEW delete on the
// Langfuse public API, reusing langfuse-otlp's langfuseBasicAuth() and toOtelTraceId():
//   GET    /api/public/traces?sessionId=<sid>&page=N&limit=100   (traces of the session)
//   DELETE /api/public/traces  {traceIds: [...]}                  (bulk delete)
// The trace ids come from both the session's own correlation ids (toOtelTraceId, the same mapping
// the exporter used) and the session listing, so a trace is found even if one source misses it.
// Endpoints not exercised live (no live calls in this card): mocked in test/forget.test.ts.
// ---------------------------------------------------------------------------------------------

export type DeleteStatus =
  | { status: 'deleted'; count: number }
  | { status: 'skipped'; reason: string }
  | { status: 'failed'; code: string }
  /** Codex C1 R1 #14: the listing was not finished, so completion is NOT claimed; the caller keeps
   *  its pending state (the session index) and retries. */
  | { status: 'partial'; count: number; code: string };

/** Pages listed per erasure call (100 traces each); a session with more is reported 'partial'. */
export const MAX_LIST_PAGES = 200;
const DELETE_CHUNK = 100;

export async function deleteLangfuseTraces(
  env: LangfuseEnv,
  sessionId: string,
  correlationIds: readonly string[],
  fetchFn: typeof fetch = fetch,
  maxPages: number = MAX_LIST_PAGES,
): Promise<DeleteStatus> {
  if (!env.host || !env.publicKey || !env.secretKey) return { status: 'skipped', reason: 'langfuse_not_configured' };
  const base = env.host.replace(/\/$/, '');
  const headers = { authorization: langfuseBasicAuth(env), 'content-type': 'application/json', accept: 'application/json' };
  const ids = new Set(correlationIds.map((c) => toOtelTraceId(c)));
  try {
    let listed = false;
    for (let page = 1; page <= maxPages; page++) {
      const res = await fetchFn(`${base}/api/public/traces?sessionId=${encodeURIComponent(sessionId)}&page=${page}&limit=100`, {
        headers,
        signal: AbortSignal.timeout(5_000),
      });
      if (!res.ok) return { status: 'failed', code: `langfuse_list_http_${res.status}` };
      const body = (await res.json()) as { data?: Array<{ id?: string }>; meta?: { totalPages?: number } };
      for (const t of body.data ?? []) if (t.id) ids.add(t.id);
      const total = Number(body.meta?.totalPages ?? 0);
      if (!total || page >= total) {
        listed = true;
        break;
      }
    }
    const all = [...ids];
    for (let i = 0; i < all.length; i += DELETE_CHUNK) {
      const res = await fetchFn(`${base}/api/public/traces`, {
        method: 'DELETE',
        headers,
        body: JSON.stringify({ traceIds: all.slice(i, i + DELETE_CHUNK) }),
        signal: AbortSignal.timeout(5_000),
      });
      if (!res.ok) return { status: 'failed', code: `langfuse_delete_http_${res.status}` };
    }
    // What was found is deleted either way; only a finished listing may claim the session is clean.
    return listed ? { status: 'deleted', count: all.length } : { status: 'partial', count: all.length, code: 'langfuse_listing_incomplete' };
  } catch (err) {
    return { status: 'failed', code: flushFailureCode(err) };
  }
}
