// NEW (plan 12.1 TTLs + 12.2 erasure): per-session index of what a session left behind, so
// /assistant/forget can delete it, plus the 24-hour absolute session limit on the service side.
//   <prefix>:sess:<sid>:born     first-turn time (ms), SET NX. It is a TOMBSTONE: it lives for
//                                absoluteTtlSec + TOMBSTONE_SEC, so an expired sid is still refused
//                                for at least 24 h after expiry (Codex C1 R1 #8) instead of being
//                                admitted again as new
//   <prefix>:sess:<sid>:cids     every correlation id this session's turns used (LangSmith run ids,
//                                Langfuse trace ids after toOtelTraceId) - failed turns included
//   <prefix>:sess:<sid>:threads  every checkpoint thread (epoch thread) a turn ran on
// Absolute retention (Codex C1 R1 #8): no retained session key may outlive born + absoluteTtlSec.
//  - capRetention() sets every session key's TTL to min(its TTL, absolute remaining), atomically;
//    the turn runs it after its commit and /search after its rate check;
//  - checkpoints are written by RedisSaver with a fixed TTL, so a turn is admitted only while
//    born + absolute still leaves room for that TTL (retainSec): the last admitted turn's
//    checkpoints expire before the absolute limit. Sessions therefore end retainSec early.
import { keyFor } from '@/lib/core/guardrails/rate-limiter';
import { guarded, keyPrefix, type RedisClient } from './client';

const SAFE = /^[A-Za-z0-9_.:#-]{1,160}$/;
/** An expired sid stays refused for at least this long after its absolute limit. */
export const TOMBSTONE_SEC = 86_400;
const AGENT = 'envision-assistant';

// KEYS[1] = born; ARGV = now ms, admit-until ms (absolute - retain), tombstone ttl sec
const ADMIT = `
local born = redis.call('GET', KEYS[1])
if not born then
  redis.call('SET', KEYS[1], ARGV[1], 'EX', tonumber(ARGV[3]))
  return 1
end
if tonumber(ARGV[1]) - tonumber(born) > tonumber(ARGV[2]) then return 0 end
return 1
`;

// KEYS[1] = born, KEYS[2..] = retained keys; ARGV = now ms, absolute ms.
// remaining = born + absolute - now; each key's TTL becomes min(TTL, remaining); <= 0 deletes it.
const CAP = `
local born = redis.call('GET', KEYS[1])
if not born then return 0 end
local remaining = tonumber(born) + tonumber(ARGV[2]) - tonumber(ARGV[1])
local n = 0
for i = 2, #KEYS do
  if redis.call('EXISTS', KEYS[i]) == 1 then
    if remaining <= 0 then
      redis.call('DEL', KEYS[i])
    else
      local t = redis.call('PTTL', KEYS[i])
      if t < 0 or t > remaining then redis.call('PEXPIRE', KEYS[i], math.floor(remaining)) end
    end
    n = n + 1
  end
end
return n
`;

/** Every rate key a session's requests write (turn.ts and app.ts /search use these names). */
export function sessionRateKeys(sid: string): string[] {
  return [`session:${sid}`, `turns:${sid}`, `search:${sid}`].map((k) => `${keyPrefix()}:rate:${keyFor(AGENT, k)}`);
}

/** Every key a session retains outside the checkpointer (log, claims, outcomes, pointer, rate, epoch, index). */
export function retainedSessionKeys(sid: string): string[] {
  if (!SAFE.test(sid)) throw new Error('invalid session id');
  const base = `${keyPrefix()}:sess:${sid}`;
  return [
    ...['seq', 'log', 'eids', 'out', 'ckpt', 'cids', 'threads'].map((k) => `${base}:${k}`),
    ...sessionRateKeys(sid),
    `${keyPrefix()}:sem:turn:${sid}:epoch`,
  ];
}

export interface SessionIndexContents {
  readonly correlationIds: readonly string[];
  readonly threadIds: readonly string[];
}

export interface SessionIndex {
  /** 'expired' when the session is (or would during its retention become) older than the absolute limit. */
  admit(sid: string): Promise<'ok' | 'expired'>;
  record(sid: string, entry: { correlationId?: string; threadId?: string }): Promise<void>;
  /** Caps every retained session key's TTL at the absolute limit; returns how many keys exist. */
  capRetention(sid: string): Promise<number>;
  read(sid: string): Promise<SessionIndexContents>;
  /** Deletes the index (call only after the traces it names are deleted). The born tombstone stays. */
  erase(sid: string): Promise<void>;
  keys(sid: string): { born: string; cids: string; threads: string };
}

export function createSessionIndex(
  redis: RedisClient,
  opts: { idleTtlSec: number; absoluteTtlSec: number; retainSec?: number; clock?: () => number },
): SessionIndex {
  const clock = opts.clock ?? (() => Date.now());
  const absoluteMs = opts.absoluteTtlSec * 1000;
  const admitUntilMs = Math.max(0, absoluteMs - (opts.retainSec ?? opts.idleTtlSec) * 1000);
  const tombstone = Math.max(1, Math.floor(opts.absoluteTtlSec + TOMBSTONE_SEC));
  const keys = (sid: string) => {
    if (!SAFE.test(sid)) throw new Error('invalid session id');
    const base = `${keyPrefix()}:sess:${sid}`;
    return { born: `${base}:born`, cids: `${base}:cids`, threads: `${base}:threads` };
  };
  const cap = async (sid: string) => {
    const k = keys(sid);
    return Number(await redis.eval(CAP, 1 + retainedSessionKeys(sid).length, k.born, ...retainedSessionKeys(sid), String(clock()), String(absoluteMs)));
  };
  return {
    keys,
    admit: (sid) =>
      guarded('session.admit', async () => {
        const r = await redis.eval(ADMIT, 1, keys(sid).born, String(clock()), String(admitUntilMs), String(tombstone));
        return Number(r) === 1 ? 'ok' : 'expired';
      }),
    record: (sid, entry) =>
      guarded('session.index', async () => {
        const k = keys(sid);
        if (entry.correlationId) {
          if (!SAFE.test(entry.correlationId)) throw new Error('invalid correlation id');
          await redis.sadd(k.cids, entry.correlationId);
        }
        if (entry.threadId) {
          if (!SAFE.test(entry.threadId)) throw new Error('invalid thread id');
          await redis.sadd(k.threads, entry.threadId);
        }
        await cap(sid);
      }),
    capRetention: (sid) => guarded('session.cap', () => cap(sid)),
    read: (sid) =>
      guarded('session.index.read', async () => {
        const k = keys(sid);
        const [cids, threads] = await Promise.all([redis.smembers(k.cids), redis.smembers(k.threads)]);
        return { correlationIds: cids.sort(), threadIds: threads.sort() };
      }),
    erase: (sid) =>
      guarded('session.index.erase', async () => {
        const k = keys(sid);
        await redis.del(k.cids, k.threads);
      }),
  };
}
