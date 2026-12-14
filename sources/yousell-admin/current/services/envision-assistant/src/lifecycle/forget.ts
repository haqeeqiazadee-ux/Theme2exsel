// POST /assistant/forget (plan 12.2 erasure; card C1 section 2; the WP bridge's /forget forwards here
// with the visitor's assertion, card C2 section 4). Deletes, for the asserting session only:
//  - every checkpoint thread: the epoch threads in the session index, the committed pointer's
//    thread and `${sid}#1..N` up to the session lease's epoch counter (BaseCheckpointSaver.deleteThread,
//    the official RedisSaver's own delete), then the pointer;
//  - the session log, event claims and outcomes (SessionLog.erase), and the session's rate keys;
//  - Langfuse traces by session id and LangSmith runs by correlation id (children included);
//  - the session index, LAST and only when both trace deletions completed (or were not configured),
//    so a failed or partial trace deletion can be retried: the caller answers 502, WP keeps the session.
// Lease discipline (Codex C1 R1 #2, #3): the session's turn lease is held for the whole erasure
// through the SAME heartbeat helper as a turn (redis/lease-heartbeat.ts holdLease: owner-checked
// renew every TTL/3), every erasure step is fenced by an owner check and the run stops on loss
// ('lease_lost'); the lease is released only by the semaphore's owner-scoped release() - there is
// no unconditional DEL of the lease key, so a successor's lease can never be removed.
import type { BaseCheckpointSaver } from '@langchain/langgraph';
import { keyPrefix, type RedisClient } from '../redis/client';
import { holdLease } from '../redis/lease-heartbeat';
import type { Semaphores } from '../redis/semaphore';
import { sessionRateKeys, type SessionIndex } from '../redis/session-index';
import type { SessionLog } from '../redis/session-log';
import { deleteLangfuseTraces, type DeleteStatus, type LangfuseEnv } from '../tracing/langfuse';
import type { DeleteRunsStatus, LangSmithWriter } from '../tracing/langsmith';
import { LeaseLostError } from '../turn-context';

/** Upper bound on epoch threads probed by number (a session has at most ~40 turns). */
const MAX_EPOCH_PROBE = 500;

export interface ForgetDeps {
  readonly redis: RedisClient;
  readonly sessionLog: SessionLog;
  readonly semaphores: Semaphores;
  readonly sessionIndex: SessionIndex;
  readonly saver: BaseCheckpointSaver | null;
  readonly langsmith: LangSmithWriter;
  readonly langfuse: LangfuseEnv;
  readonly leaseMs: number;
  readonly fetchFn?: typeof fetch;
}

export type ForgetOutcome =
  | { readonly kind: 'busy' }
  | { readonly kind: 'lease_lost' }
  | {
      readonly kind: 'done' | 'trace_pending';
      readonly threads: number;
      readonly keys: number;
      readonly langfuse: DeleteStatus;
      readonly langsmith: DeleteRunsStatus;
    };

export { sessionRateKeys };

export async function forgetSession(deps: ForgetDeps, sid: string): Promise<ForgetOutcome> {
  const leaseName = `turn:${sid}`;
  const lease = await deps.semaphores.acquire(leaseName, 1, deps.leaseMs);
  if (!lease) return { kind: 'busy' };
  const held = holdLease(deps.semaphores, lease, deps.leaseMs);
  const fence = () => held.assertOwner();
  try {
    await fence();
    const index = await deps.sessionIndex.read(sid);
    const committed = await deps.sessionLog.committedThread(sid);
    const epochKey = `${keyPrefix()}:sem:${leaseName}:epoch`;
    const maxEpoch = Math.min(MAX_EPOCH_PROBE, Number((await deps.redis.get(epochKey)) ?? 0) || 0);
    const threads = new Set<string>(index.threadIds);
    if (committed) threads.add(committed);
    for (let e = 1; e <= maxEpoch; e++) threads.add(`${sid}#${e}`);
    if (deps.saver) {
      for (const t of threads) {
        await fence();
        await deps.saver.deleteThread(t);
      }
    }

    await fence();
    await deps.sessionLog.erase(sid);
    // The epoch counter is only read under the lease we hold (semaphore ACQUIRE), never the lease zset.
    const extra = [...sessionRateKeys(sid), epochKey];
    await fence();
    await deps.redis.del(...extra);

    await fence();
    const [langfuse, langsmith] = await Promise.all([
      deleteLangfuseTraces(deps.langfuse, sid, index.correlationIds, deps.fetchFn),
      deps.langsmith.deleteTraces(index.correlationIds),
    ]);
    const tracesOk = (langfuse.status === 'deleted' || langfuse.status === 'skipped') && (langsmith.status === 'deleted' || langsmith.status === 'skipped');
    if (tracesOk) {
      await fence();
      await deps.sessionIndex.erase(sid);
    }
    return { kind: tracesOk ? 'done' : 'trace_pending', threads: deps.saver ? threads.size : 0, keys: extra.length + 5, langfuse, langsmith };
  } catch (err) {
    if (err instanceof LeaseLostError || held.lost()) return { kind: 'lease_lost' };
    throw err;
  } finally {
    held.stop();
    await deps.semaphores.release(held.current()).catch(() => undefined);
  }
}
