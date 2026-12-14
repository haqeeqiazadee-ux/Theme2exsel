// LangGraph checkpointer. Uses the OFFICIAL @langchain/langgraph-checkpoint-redis (RedisSaver,
// v1.1.1 on npm) - no custom checkpointer is written. It needs RedisJSON + RediSearch, i.e.
// Redis 8+ or Redis Stack on the Railway EU Redis (P1-2). Outside production, with no REDIS_URL,
// LangGraph's MemorySaver is used for local runs and tests; production without Redis refuses to
// start (fail closed).
//
// Retention invariant (Codex R2c): the committed checkpoint must outlive the session's pointer to
// it. RedisSaver applies `defaultTTL` (minutes) when a checkpoint is WRITTEN; the pointer gets
// `idleTtlSec` later, at the fenced commit, which can be up to one turn lease after the last
// checkpoint write. So the saver TTL is at least idleTtl + lease TTL + a margin
// (checkpointTtlSec(), enforced at config load by assertRetentionInvariant), and `refreshOnRead`
// is on, so seeding a new epoch thread also extends the committed one.
import { MemorySaver, type BaseCheckpointSaver } from '@langchain/langgraph';
import { RedisSaver } from '@langchain/langgraph-checkpoint-redis';

/** Extra seconds the checkpoint outlives the pointer beyond idle TTL + one turn lease. */
export const CHECKPOINT_TTL_MARGIN_SEC = 120;

/** The minimum checkpoint retention for a given idle TTL and turn lease. */
export function minCheckpointTtlSec(idleTtlSec: number, turnLeaseMs: number): number {
  return idleTtlSec + Math.ceil(turnLeaseMs / 1000) + CHECKPOINT_TTL_MARGIN_SEC;
}

/** RedisSaver defaultTTL in whole minutes, rounded UP from the retention in seconds. */
export function saverTtlMinutes(checkpointTtlSec: number): number {
  return Math.max(1, Math.ceil(checkpointTtlSec / 60));
}

/** Throws unless the saver TTL (as RedisSaver will apply it) covers pointer TTL + lease + margin. */
export function assertRetentionInvariant(s: { idleTtlSec: number; turnLeaseMs: number; checkpointTtlSec: number }): void {
  const effective = saverTtlMinutes(s.checkpointTtlSec) * 60;
  const needed = minCheckpointTtlSec(s.idleTtlSec, s.turnLeaseMs);
  if (effective < needed) {
    throw new Error(`config: checkpoint TTL ${effective}s must be >= idle ${s.idleTtlSec}s + lease ${Math.ceil(s.turnLeaseMs / 1000)}s + ${CHECKPOINT_TTL_MARGIN_SEC}s`);
  }
}

export interface CheckpointerChoice {
  readonly saver: BaseCheckpointSaver;
  readonly kind: 'redis' | 'memory';
}

export function saverTtlConfig(checkpointTtlSec: number): { defaultTTL: number; refreshOnRead: boolean } {
  return { defaultTTL: saverTtlMinutes(checkpointTtlSec), refreshOnRead: true };
}

export async function createCheckpointer(opts: {
  redisUrl: string;
  production: boolean;
  idleTtlSec: number;
  turnLeaseMs: number;
  checkpointTtlSec: number;
}): Promise<CheckpointerChoice> {
  assertRetentionInvariant(opts);
  if (!opts.redisUrl) {
    if (opts.production) throw new Error('checkpointer: REDIS_URL is required in production');
    return { saver: new MemorySaver(), kind: 'memory' };
  }
  const saver = await RedisSaver.fromUrl(opts.redisUrl, saverTtlConfig(opts.checkpointTtlSec));
  return { saver, kind: 'redis' };
}
