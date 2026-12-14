// NEW: LangSmith run writer (reuse map item 23: yousell has only READ probes -
// core/a2a/langsmith-learning-evidence.ts and scripts/oneshot/verify_langsmith_access_r6.ts).
//  - Sends the workspace header `X-Tenant-Id` (the spike's 403 fix) on every call.
//  - Workspace from LANGSMITH_WORKSPACE_ID, else resolved ONCE from GET /api/v1/workspaces
//    (the same endpoint the yousell probe uses) and memoised; ambiguous (several) -> not resolved.
//  - LANGSMITH_TRACING is read case-insensitively (config.isTruthyFlag).
//  - One turn = one root run whose id IS the correlation id, plus one child run per graph node,
//    written with POST /runs/batch (trace_id + dotted_order set, so children nest under the root).
//  - Bounded (5 s), never throws into the turn; the API key never appears in a returned message.
//  - Erasure (card C1, plan 12.2 "deleted by correlation id, including child runs"): NEW minimal
//    deleteTraces(). Every run of a turn shares trace_id = the correlation id (buildRunBatch), so
//    deleting by trace id removes the root and every child run. The project id is resolved once
//    from GET /api/v1/sessions?name=<project>; the delete is POST /api/v1/runs/delete
//    {session_id, trace_ids}. Not exercised live in this card (mocked in test/forget.test.ts).
import { createHash } from 'node:crypto';

export interface LangSmithSettings {
  readonly tracing: boolean;
  readonly apiKey: string;
  readonly endpoint: string;
  readonly project: string;
  readonly workspaceId: string;
}

export interface NodeSpan {
  readonly name: string;
  readonly start: number;
  readonly end: number;
  readonly runType?: 'chain' | 'llm' | 'tool';
  readonly outputs?: Record<string, unknown>;
}

export interface LangSmithTurn {
  readonly correlationId: string;
  readonly sessionId: string;
  readonly startMs: number;
  readonly endMs: number;
  /** Already redacted by the caller. */
  readonly inputs: Record<string, unknown>;
  readonly outputs: Record<string, unknown>;
  readonly error?: string;
  readonly nodes: readonly NodeSpan[];
  readonly metadata: Record<string, unknown>;
}

export type WriteStatus = { status: 'sent'; runId: string; httpStatus: number } | { status: 'skipped'; reason: string } | { status: 'failed'; runId: string; code: string };

/** LangSmith dotted_order timestamp: YYYYMMDDTHHMMSSffffffZ (microseconds). */
export function dottedTime(ms: number, microOffset = 0): string {
  const d = new Date(ms);
  const p = (n: number, w = 2) => String(n).padStart(w, '0');
  const micros = d.getUTCMilliseconds() * 1000 + microOffset;
  return `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}T${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}${p(micros, 6)}Z`;
}

/** Deterministic child run id from the correlation id and node name (UUID-shaped). */
export function childRunId(correlationId: string, node: string): string {
  const h = createHash('sha256').update(`${correlationId}:${node}`).digest('hex');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-8${h.slice(17, 20)}-${h.slice(20, 32)}`;
}

export function buildRunBatch(project: string, turn: LangSmithTurn): { post: Array<Record<string, unknown>>; patch: [] } {
  const rootDotted = `${dottedTime(turn.startMs)}${turn.correlationId}`;
  const root = {
    id: turn.correlationId,
    trace_id: turn.correlationId,
    dotted_order: rootDotted,
    name: 'envision-assistant-turn',
    run_type: 'chain',
    session_name: project,
    start_time: new Date(turn.startMs).toISOString(),
    end_time: new Date(turn.endMs).toISOString(),
    inputs: turn.inputs,
    outputs: turn.outputs,
    ...(turn.error ? { error: turn.error } : {}),
    extra: { metadata: { correlation_id: turn.correlationId, session_id: turn.sessionId, ...turn.metadata } },
    tags: ['envision-assistant'],
  };
  const children = turn.nodes.map((n, i) => {
    const id = childRunId(turn.correlationId, n.name);
    return {
      id,
      trace_id: turn.correlationId,
      parent_run_id: turn.correlationId,
      dotted_order: `${rootDotted}.${dottedTime(Math.max(n.start, turn.startMs), i + 1)}${id}`,
      name: n.name,
      run_type: n.runType ?? 'chain',
      session_name: project,
      start_time: new Date(n.start).toISOString(),
      end_time: new Date(n.end).toISOString(),
      inputs: {},
      outputs: n.outputs ?? {},
      extra: { metadata: { correlation_id: turn.correlationId } },
    };
  });
  return { post: [root, ...children], patch: [] };
}

export type DeleteRunsStatus = { status: 'deleted'; count: number } | { status: 'skipped'; reason: string } | { status: 'failed'; code: string };

export interface LangSmithWriter {
  readonly enabled: boolean;
  resolveWorkspace(): Promise<string | null>;
  writeTurn(turn: LangSmithTurn): Promise<WriteStatus>;
  /** Deletes every run of these traces (trace id = correlation id), children included. */
  deleteTraces(traceIds: readonly string[]): Promise<DeleteRunsStatus>;
}

export function createLangSmithWriter(settings: LangSmithSettings, fetchFn: typeof fetch = fetch): LangSmithWriter {
  const enabled = settings.tracing && Boolean(settings.apiKey);
  let workspace: Promise<string | null> | null = null;
  const headers = (ws: string | null): Record<string, string> => ({
    'x-api-key': settings.apiKey,
    'content-type': 'application/json',
    ...(ws ? { 'X-Tenant-Id': ws } : {}),
  });
  const resolveWorkspace = () => {
    workspace ??= (async () => {
      if (settings.workspaceId) return settings.workspaceId;
      try {
        const res = await fetchFn(`${settings.endpoint}/api/v1/workspaces`, { headers: headers(null), signal: AbortSignal.timeout(5_000) });
        if (!res.ok) return null;
        const list = (await res.json()) as Array<{ id?: string }>;
        return Array.isArray(list) && list.length === 1 && list[0].id ? list[0].id : null;
      } catch {
        return null;
      }
    })();
    return workspace;
  };
  let projectId: Promise<string | null> | null = null;
  const resolveProject = () => {
    projectId ??= (async () => {
      const ws = await resolveWorkspace();
      const res = await fetchFn(`${settings.endpoint}/api/v1/sessions?name=${encodeURIComponent(settings.project)}`, {
        headers: headers(ws),
        signal: AbortSignal.timeout(5_000),
      });
      if (!res.ok) throw new Error(`langsmith_sessions_http_${res.status}`);
      const list = (await res.json()) as Array<{ id?: string; name?: string }>;
      const hit = Array.isArray(list) ? list.find((p) => p.name === settings.project && p.id) : undefined;
      return hit?.id ?? null;
    })().catch((err) => {
      projectId = null; // retry on the next erasure
      throw err;
    });
    return projectId;
  };
  return {
    enabled,
    resolveWorkspace,
    async deleteTraces(traceIds) {
      // Deletion runs whenever a key is configured, even with tracing switched off now: runs written
      // while it was on must still be erasable.
      if (!settings.apiKey) return { status: 'skipped', reason: 'LANGSMITH_API_KEY missing' };
      const ids = [...new Set(traceIds)].filter((id) => /^[0-9a-f-]{36}$/i.test(id));
      if (ids.length === 0) return { status: 'deleted', count: 0 };
      try {
        const project = await resolveProject();
        if (!project) return { status: 'deleted', count: 0 }; // no project: nothing was ever written there
        const ws = await resolveWorkspace();
        const res = await fetchFn(`${settings.endpoint}/api/v1/runs/delete`, {
          method: 'POST',
          headers: headers(ws),
          body: JSON.stringify({ session_id: project, trace_ids: ids }),
          signal: AbortSignal.timeout(5_000),
        });
        if (!res.ok) return { status: 'failed', code: `langsmith_delete_http_${res.status}` };
        return { status: 'deleted', count: ids.length };
      } catch (err) {
        const msg = err instanceof Error ? err.message : '';
        return { status: 'failed', code: /^langsmith_[a-z_0-9]+$/.test(msg) ? msg : 'langsmith_transport_error' };
      }
    },
    async writeTurn(turn) {
      if (!enabled) return { status: 'skipped', reason: settings.apiKey ? 'LANGSMITH_TRACING is not true' : 'LANGSMITH_API_KEY missing' };
      const ws = await resolveWorkspace();
      try {
        const res = await fetchFn(`${settings.endpoint}/runs/batch`, {
          method: 'POST',
          headers: headers(ws),
          body: JSON.stringify(buildRunBatch(settings.project, turn)),
          signal: AbortSignal.timeout(5_000),
        });
        if (!res.ok) return { status: 'failed', runId: turn.correlationId, code: `langsmith_http_${res.status}${ws ? '' : '_no_workspace'}` };
        return { status: 'sent', runId: turn.correlationId, httpStatus: res.status };
      } catch {
        return { status: 'failed', runId: turn.correlationId, code: 'langsmith_transport_error' };
      }
    },
  };
}
