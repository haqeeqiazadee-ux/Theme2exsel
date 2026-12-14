// Epoch-isolated checkpoint threads (Codex R2b P1). The official RedisSaver stays as it is; no
// checkpoint write is fenced inside it. Instead:
//  - every turn runs the graph on its OWN thread `${sid}#${epoch}`, the epoch being the session
//    lease's fencing token (redis/semaphore.ts, INCR inside the acquire script);
//  - at turn start the new thread is seeded from the session's COMMITTED thread (the pointer
//    `sess:{sid}:ckpt`, session-log.ts) with LangGraph's own API: saver.getTuple on the committed
//    thread, copyCheckpoint (@langchain/langgraph-checkpoint), saver.put into the new thread;
//  - at turn end the pointer moves to the new thread inside the fenced commit script, with the
//    event and the outcome. A turn that lost its lease can still finish writes into its own thread,
//    but nothing points to it; it expires through the saver's TTL (RedisSaver defaultTTL = session
//    idle TTL, redis/checkpointer.ts).
import type { BaseCheckpointSaver } from '@langchain/langgraph';
import { copyCheckpoint, type CheckpointMetadata } from '@langchain/langgraph-checkpoint';

export function epochThreadId(sessionId: string, epoch: number): string {
  if (!Number.isInteger(epoch) || epoch < 1) throw new Error('epoch thread: epoch must be a positive integer');
  return `${sessionId}#${epoch}`;
}

const threadConfig = (threadId: string) => ({ configurable: { thread_id: threadId, checkpoint_ns: '' } });

/** The saver a compiled graph runs on, if any (fake graphs in tests have none). */
export function saverOf(graph: unknown): BaseCheckpointSaver | null {
  const cp = (graph as { checkpointer?: unknown } | null)?.checkpointer;
  return cp && typeof (cp as BaseCheckpointSaver).getTuple === 'function' && typeof (cp as BaseCheckpointSaver).put === 'function'
    ? (cp as BaseCheckpointSaver)
    : null;
}

/**
 * Copies the latest checkpoint of `fromThread` into `toThread`. Returns false when there is
 * nothing to seed from (first turn of a session, or the committed thread has expired).
 */
export async function seedEpochThread(saver: BaseCheckpointSaver, fromThread: string | null, toThread: string): Promise<boolean> {
  if (!fromThread || fromThread === toThread) return false;
  const tuple = await saver.getTuple(threadConfig(fromThread));
  if (!tuple) return false;
  const checkpoint = copyCheckpoint(tuple.checkpoint);
  const metadata = { ...(tuple.metadata ?? {}), parents: {} } as CheckpointMetadata;
  await saver.put(threadConfig(toThread), checkpoint, metadata, checkpoint.channel_versions);
  return true;
}
