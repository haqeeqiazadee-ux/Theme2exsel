// Early-abort checkpointer wrapper. Wraps the official saver (RedisSaver / MemorySaver) without
// changing it: before every checkpoint write (put, putWrites) the current turn's fence runs, an
// owner-checked Lua read of the session lease (redis/semaphore.ts held()), so a turn that has
// visibly lost its lease stops early. This is NOT the safety mechanism: a write already inside the
// saver can still land after the lease is lost (Codex R2b). Safety comes from epoch-isolated
// threads plus the fenced commit pointer (redis/epoch-threads.ts, session-log.ts APPEND).
// Outside a turn context (tests invoking the graph directly) writes pass through.
import type { BaseCheckpointSaver } from '@langchain/langgraph';
import { currentTurnContext } from '../turn-context';

const FENCED = new Set<PropertyKey>(['put', 'putWrites']);

export function fenceCheckpointer<T extends BaseCheckpointSaver>(saver: T): T {
  return new Proxy(saver, {
    get(target, prop, receiver) {
      const value = Reflect.get(target, prop, receiver) as unknown;
      if (typeof value !== 'function') return value;
      const fn = value as (...args: unknown[]) => unknown;
      if (!FENCED.has(prop)) return fn.bind(target);
      return async (...args: unknown[]) => {
        const ctx = currentTurnContext();
        if (ctx) {
          ctx.signal.throwIfAborted();
          await ctx.fence();
        }
        return fn.apply(target, args);
      };
    },
  });
}
