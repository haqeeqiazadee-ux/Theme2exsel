// NEW (reuse map item 11). yousell's redis-event-bus is lossy pub/sub. One existing module does
// write Redis Streams: composite-ai-ipaas/domain-packs/ecommerce/reality/pulse-ledger.ts:205
// (XADD of a product reality-pulse event). Its contract cannot serve as a session log: it dedupes
// in a per-process Map (not atomic across workers), assigns no sequence, has no stale-mutation
// check, opens a connection per event and silently falls back to memory when Redis fails, where a
// session log must fail closed. So this log is new; the pulse ledger is left as it is.
// Session event log on Redis Streams with a server-assigned sequence (plan 3 + 12.3):
//  - the SERVER assigns seq atomically per session (INCR inside one Lua script with the XADD);
//  - events are idempotent by event_id (a replayed event returns its original seq);
//  - a mutation based on an out-of-date seq is rejected ('stale'), so the tab refreshes;
//  - keys expire after the idle TTL and are deleted on withdrawal/erasure (plan 12.2);
//  - a turn claims its event_id atomically BEFORE it runs (claimEvent, HSETNX-style Lua); a duplicate
//    gets the stored outcome back without re-running, and an in-flight duplicate is told it is pending.
import { guarded, keyPrefix, type RedisClient } from './client';
import type { Fence } from './semaphore';

export interface SessionEventInput {
  readonly event_id: string;
  readonly tab_id: string;
  readonly type: string;
  readonly payload: unknown;
  readonly result_set_id?: string;
  /** The last seq this tab saw. Required for mutations. */
  readonly last_seen_seq?: number;
  readonly mutation?: boolean;
}

export interface SessionEvent {
  readonly event_id: string;
  readonly seq: number;
  readonly tab_id: string;
  readonly type: string;
  readonly payload: unknown;
  readonly result_set_id?: string;
  readonly stream_id: string;
}

export type AppendResult =
  | { readonly status: 'ok'; readonly seq: number }
  | { readonly status: 'duplicate'; readonly seq: number }
  | { readonly status: 'stale'; readonly currentSeq: number }
  | { readonly status: 'fenced' };

// Ownership fence used by every write below (Codex R2 P1): when a holder is given, the write
// happens only while that holder still owns a live slot in the session-lease zset
// (redis/semaphore.ts), checked inside the same atomic script as the write.
const FENCE_CHECK = (keyRef: string, holderArg: string, nowArg: string) => `
if ${holderArg} ~= '' then
  local fs = redis.call('ZSCORE', ${keyRef}, ${holderArg})
  if (not fs) or tonumber(fs) <= tonumber(${nowArg}) then return {'fenced', '0'} end
end`;

// THE TURN COMMIT (Codex R2b): event + outcome + checkpoint pointer in ONE fenced script.
// The graph runs on its own epoch thread `${sid}#${epoch}` (turn.ts); the session's committed
// checkpoint is whatever `sess:{sid}:ckpt` points at. A turn moves that pointer to its epoch thread
// only here, together with its event and its outcome, and only while it still owns the lease. A
// stale turn may still finish checkpoint writes into its own epoch thread, but nothing ever points
// to that thread, so no later turn loads it (it expires with the saver's TTL).
// KEYS: seq, stream, dedupe hash, outcomes hash, ckpt pointer, fence zset
// ARGV: event_id, last_seen_seq, is_mutation, tab_id, type, payload, result_set_id, ttlSec, maxLen,
//       fence holder ('' = unfenced), now, outcome json ('' = none), thread id ('' = none)
const APPEND = `${FENCE_CHECK('KEYS[6]', 'ARGV[10]', 'ARGV[11]')}
local prior = redis.call('HGET', KEYS[3], ARGV[1])
if prior then return {'duplicate', prior} end
local cur = tonumber(redis.call('GET', KEYS[1]) or '0')
if ARGV[3] == '1' and tonumber(ARGV[2]) < cur then return {'stale', tostring(cur)} end
local seq = redis.call('INCR', KEYS[1])
redis.call('XADD', KEYS[2], 'MAXLEN', '~', ARGV[9], '*', 'seq', seq, 'event_id', ARGV[1], 'tab_id', ARGV[4], 'type', ARGV[5], 'payload', ARGV[6], 'result_set_id', ARGV[7])
redis.call('HSET', KEYS[3], ARGV[1], seq)
if ARGV[12] ~= '' then
  redis.call('HSET', KEYS[4], ARGV[1], string.format('%d', seq) .. '|' .. ARGV[12])
  redis.call('EXPIRE', KEYS[4], tonumber(ARGV[8]))
end
if ARGV[13] ~= '' then
  redis.call('SET', KEYS[5], ARGV[13], 'EX', tonumber(ARGV[8]))
end
for i = 1, 3 do redis.call('EXPIRE', KEYS[i], tonumber(ARGV[8])) end
return {'ok', tostring(seq)}
`;

// KEYS[1] = ckpt pointer, KEYS[2] = lease zset; ARGV = expected thread, fence holder, now.
// Drops the pointer only if it still names the thread whose checkpoint is missing (Codex R2c).
const DROP_POINTER = `${FENCE_CHECK('KEYS[2]', 'ARGV[2]', 'ARGV[3]')}
if redis.call('GET', KEYS[1]) == ARGV[1] then redis.call('DEL', KEYS[1]) return {'ok', '1'} end
return {'ok', '0'}
`;

/** A stored outcome is "<seq>|<json>" when written by the turn commit, or plain JSON (completeEvent). */
function parseOutcome(value: string): unknown {
  const m = /^(\d+)\|/.exec(value);
  if (!m) return JSON.parse(value) as unknown;
  const body = JSON.parse(value.slice(m[0].length)) as Record<string, unknown>;
  return { ...body, seq: Number(m[1]) };
}

export interface TurnCommit {
  /** Outcome body returned to any duplicate of this event (its seq is filled in by the commit). */
  readonly outcome: unknown;
  /** The epoch thread the session's committed checkpoint pointer moves to. */
  readonly threadId: string;
}

// Event claims are OWNER-SCOPED and EXPIRING (Codex R2 P2): a pending claim is
// "__pending__|<lease holder>|<expires at ms>". A pending claim is live only while it is unexpired
// AND (when it names an owner) that owner still holds a live session lease. Otherwise the next
// claimant takes it over: a failed release or a crashed process never strands the event.
const PENDING_PREFIX = '__pending__|';
// KEYS[1] = outcomes hash, KEYS[2] = lease zset; ARGV = event_id, ttlSec, holder, now, pending expiry (ms,
// computed by the caller as an integer string: Lua number formatting differs across Lua runtimes)
const CLAIM = `
local v = redis.call('HGET', KEYS[1], ARGV[1])
if v then
  if string.sub(v, 1, ${PENDING_PREFIX.length}) ~= '${PENDING_PREFIX}' then return {'done', v} end
  local owner, exp = string.match(v, '^__pending__|([^|]*)|(%d+)$')
  local live = exp ~= nil and tonumber(exp) > tonumber(ARGV[4])
  if live and owner ~= '' and KEYS[2] ~= KEYS[1] then
    local s = redis.call('ZSCORE', KEYS[2], owner)
    live = s ~= false and s ~= nil and tonumber(s) > tonumber(ARGV[4])
  end
  if live then return {'pending', ''} end
end
redis.call('HSET', KEYS[1], ARGV[1], '${PENDING_PREFIX}' .. ARGV[3] .. '|' .. ARGV[5])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
return {'claimed', ''}
`;
// KEYS[1] = outcomes hash; ARGV = event_id, holder. Releases only OUR pending claim ('' = any pending).
const RELEASE = `
local v = redis.call('HGET', KEYS[1], ARGV[1])
if not v or string.sub(v, 1, ${PENDING_PREFIX.length}) ~= '${PENDING_PREFIX}' then return 0 end
if ARGV[2] ~= '' and string.match(v, '^__pending__|([^|]*)|') ~= ARGV[2] then return 0 end
redis.call('HDEL', KEYS[1], ARGV[1])
return 1
`;
// KEYS[1] = outcomes hash, KEYS[2] = lease zset; ARGV = event_id, outcome json, ttlSec, holder, now
const COMPLETE = `${FENCE_CHECK('KEYS[2]', 'ARGV[4]', 'ARGV[5]')}
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))
return {'ok', '1'}
`;

export type ClaimResult =
  | { readonly status: 'claimed' }
  | { readonly status: 'pending' }
  | { readonly status: 'done'; readonly outcome: unknown };

const SAFE_ID = /^[A-Za-z0-9_.:-]{1,128}$/;

export interface SessionLog {
  /** With a fence, writes only while that lease holder still owns the session ('fenced' otherwise). */
  append(sessionId: string, event: SessionEventInput, fence?: Fence, commit?: TurnCommit): Promise<AppendResult>;
  /** The thread id the session's committed checkpoint lives on (null before the first commit). */
  committedThread(sessionId: string): Promise<string | null>;
  /** Fenced: deletes the pointer if it still names `threadId`. 'fenced' when the lease is lost. */
  dropPointer(sessionId: string, threadId: string, fence: Fence): Promise<'ok' | 'fenced'>;
  read(sessionId: string, afterSeq?: number): Promise<readonly SessionEvent[]>;
  currentSeq(sessionId: string): Promise<number>;
  /** Atomically claims an event id before the turn runs. */
  claimEvent(sessionId: string, eventId: string, fence?: Fence): Promise<ClaimResult>;
  /** Stores the outcome of a claimed event (returned to any later duplicate); false when fenced. */
  completeEvent(sessionId: string, eventId: string, outcome: unknown, fence?: Fence): Promise<boolean>;
  /** Drops OUR pending claim (turn refused or failed) so a retry may run; a stored outcome is kept. */
  releaseEvent(sessionId: string, eventId: string, fence?: Fence): Promise<void>;
  erase(sessionId: string): Promise<void>;
}

export function createSessionLog(
  redis: RedisClient,
  opts: { idleTtlSec: number; maxLen?: number; pendingTtlMs?: number; clock?: () => number },
): SessionLog {
  const clock = opts.clock ?? (() => Date.now());
  // A pending claim outlives the longest a turn may run (the turn deadline is below the lease).
  const pendingTtlMs = opts.pendingTtlMs ?? 120_000;
  const keys = (sid: string) => {
    if (!SAFE_ID.test(sid)) throw new Error('invalid session id');
    const base = `${keyPrefix()}:sess:${sid}`;
    return [`${base}:seq`, `${base}:log`, `${base}:eids`, `${base}:out`, `${base}:ckpt`] as const;
  };
  const checkEvent = (eventId: string) => {
    if (!SAFE_ID.test(eventId)) throw new Error('invalid event_id');
  };
  return {
    append: (sessionId, e, fence, commit) =>
      guarded('session.append', async () => {
        if (!SAFE_ID.test(e.event_id) || !SAFE_ID.test(e.tab_id)) throw new Error('invalid event_id or tab_id');
        if (e.mutation && (e.last_seen_seq === undefined || !Number.isInteger(e.last_seen_seq))) {
          throw new Error('mutation requires last_seen_seq');
        }
        const [k1, k2, k3, k4, k5] = keys(sessionId);
        const [status, value] = (await redis.eval(
          APPEND,
          6,
          k1,
          k2,
          k3,
          k4,
          k5,
          fence?.key ?? k1,
          e.event_id,
          String(e.last_seen_seq ?? 0),
          e.mutation ? '1' : '0',
          e.tab_id,
          e.type,
          JSON.stringify(e.payload ?? null),
          e.result_set_id ?? '',
          String(opts.idleTtlSec),
          String(opts.maxLen ?? 1000),
          fence?.holder ?? '',
          String(fence?.now ?? clock()),
          commit ? JSON.stringify(commit.outcome ?? null) : '',
          commit?.threadId ?? '',
        )) as [string, string];
        if (status === 'fenced') return { status: 'fenced' };
        if (status === 'stale') return { status: 'stale', currentSeq: Number(value) };
        return { status: status === 'duplicate' ? 'duplicate' : 'ok', seq: Number(value) };
      }),
    read: (sessionId, afterSeq = 0) =>
      guarded('session.read', async () => {
        const [, stream] = keys(sessionId);
        const entries = await redis.xrange(stream, '-', '+');
        return entries
          .map(([streamId, fields]) => {
            const f: Record<string, string> = {};
            for (let i = 0; i < fields.length; i += 2) f[fields[i]] = fields[i + 1];
            return {
              event_id: f.event_id,
              seq: Number(f.seq),
              tab_id: f.tab_id,
              type: f.type,
              payload: JSON.parse(f.payload ?? 'null') as unknown,
              ...(f.result_set_id ? { result_set_id: f.result_set_id } : {}),
              stream_id: streamId,
            };
          })
          .filter((ev) => ev.seq > afterSeq)
          .sort((a, b) => a.seq - b.seq);
      }),
    committedThread: (sessionId) => guarded('session.ckpt', async () => (await redis.get(keys(sessionId)[4])) ?? null),
    dropPointer: (sessionId, threadId, fence) =>
      guarded('session.ckpt.drop', async () => {
        const [status] = (await redis.eval(DROP_POINTER, 2, keys(sessionId)[4], fence.key, threadId, fence.holder, String(fence.now))) as [string, string];
        return status === 'fenced' ? 'fenced' : 'ok';
      }),
    currentSeq: (sessionId) =>
      guarded('session.seq', async () => Number((await redis.get(keys(sessionId)[0])) ?? 0)),
    claimEvent: (sessionId, eventId, fence) =>
      guarded('session.claim', async () => {
        checkEvent(eventId);
        const out = keys(sessionId)[3];
        const now = Math.floor(fence?.now ?? clock());
        const [status, value] = (await redis.eval(
          CLAIM,
          2,
          out,
          fence?.key ?? out,
          eventId,
          String(opts.idleTtlSec),
          fence?.holder ?? '',
          String(now),
          String(Math.floor(now + pendingTtlMs)),
        )) as [string, string];
        if (status === 'done') return { status: 'done', outcome: parseOutcome(value) };
        return { status: status === 'pending' ? 'pending' : 'claimed' };
      }),
    completeEvent: (sessionId, eventId, outcome, fence) =>
      guarded('session.complete', async () => {
        checkEvent(eventId);
        const out = keys(sessionId)[3];
        const [status] = (await redis.eval(
          COMPLETE,
          2,
          out,
          fence?.key ?? out,
          eventId,
          JSON.stringify(outcome ?? null),
          String(opts.idleTtlSec),
          fence?.holder ?? '',
          String(fence?.now ?? clock()),
        )) as [string, string];
        return status === 'ok';
      }),
    releaseEvent: (sessionId, eventId, fence) =>
      guarded('session.release', async () => {
        checkEvent(eventId);
        await redis.eval(RELEASE, 1, keys(sessionId)[3], eventId, fence?.holder ?? '');
      }),
    erase: (sessionId) =>
      guarded('session.erase', async () => {
        await redis.del(...keys(sessionId));
      }),
  };
}
