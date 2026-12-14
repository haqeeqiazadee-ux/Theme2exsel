// NEW (reuse map item 11: no atomic reservation exists; searched XADD/incrby/eval(/semaphore).
// Atomic worst-case spend reservation against a daily ceiling (plan 13.2):
//  - reserve() books the worst-case cost (full input + max output + every allowed retry and
//    failover) BEFORE a model call, atomically, and refuses when committed + reserved + amount
//    would cross the ceiling. The ceiling therefore holds across every worker.
//  - settle() replaces the booking with the actual cost; outcome 'unknown' (timeout, lost
//    response) settles at the worst case; 'none' releases it (the call never left the process).
//  - A reservation that is never settled expires but its booking stays counted for that day:
//    an unknown outcome is billed at the worst case, never dropped.
//  - Any Redis failure throws StoreUnavailableError: the caller fails closed (no AI call).
// Amounts are integer micro-USD so Lua arithmetic stays exact.
import { randomUUID } from 'node:crypto';
import { guarded, keyPrefix, type RedisClient } from './client';

export const MICROS = 1_000_000;
export const toMicros = (usd: number): number => Math.ceil(usd * MICROS);

const DAY_TTL_SEC = 3 * 24 * 3600;

// KEYS[1] = day hash, KEYS[2] = reservation key; ARGV = amount, ceiling, ttlSec, dayTtlSec
const RESERVE = `
if redis.call('EXISTS', KEYS[2]) == 1 then return {-1, 0, 0} end
local committed = tonumber(redis.call('HGET', KEYS[1], 'committed') or '0')
local reserved = tonumber(redis.call('HGET', KEYS[1], 'reserved') or '0')
local amount = tonumber(ARGV[1])
if committed + reserved + amount > tonumber(ARGV[2]) then return {0, committed, reserved} end
redis.call('HINCRBY', KEYS[1], 'reserved', amount)
redis.call('SET', KEYS[2], amount, 'EX', tonumber(ARGV[3]))
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[4]))
return {1, committed, reserved + amount}
`;

// KEYS[1] = day hash, KEYS[2] = reservation key; ARGV = actual ('-1' = settle at the booked amount)
const SETTLE = `
local amt = redis.call('GET', KEYS[2])
if not amt then return {0, 0, 0} end
amt = tonumber(amt)
local actual = tonumber(ARGV[1])
if actual < 0 then actual = amt end
redis.call('DEL', KEYS[2])
redis.call('HINCRBY', KEYS[1], 'reserved', -amt)
redis.call('HINCRBY', KEYS[1], 'committed', actual)
return {1, amt, actual}
`;

export interface Reservation {
  readonly id: string;
  readonly dayKey: string;
  readonly amountMicros: number;
}

export type ReserveResult =
  | { readonly ok: true; readonly reservation: Reservation; readonly committedMicros: number; readonly reservedMicros: number }
  | { readonly ok: false; readonly reason: 'ceiling_reached' | 'duplicate_id'; readonly committedMicros: number; readonly reservedMicros: number };

export type SettleOutcome = { kind: 'actual'; costUsd: number } | { kind: 'unknown' } | { kind: 'none' };

export interface SpendReservations {
  reserve(worstCaseUsd: number, id?: string): Promise<ReserveResult>;
  settle(reservation: Reservation, outcome: SettleOutcome): Promise<{ settled: boolean; committedMicros: number }>;
  totals(): Promise<{ committedMicros: number; reservedMicros: number; ceilingMicros: number }>;
  reset(): Promise<void>;
}

export function createSpendReservations(
  redis: RedisClient,
  opts: { ceilingUsd: number; reservationTtlSec: number; scope?: string; clock?: () => number },
): SpendReservations {
  const clock = opts.clock ?? (() => Date.now());
  const scope = opts.scope ?? 'global';
  const ceilingMicros = toMicros(opts.ceilingUsd);
  const dayKey = () => `${keyPrefix()}:spend:${scope}:${new Date(clock()).toISOString().slice(0, 10)}`;
  const resKey = (id: string) => `${keyPrefix()}:spend:res:${id}`;
  return {
    reserve: (worstCaseUsd, id = randomUUID()) =>
      guarded('spend.reserve', async () => {
        if (!Number.isFinite(worstCaseUsd) || worstCaseUsd < 0) throw new Error('worstCaseUsd must be finite and >= 0');
        const amount = toMicros(worstCaseUsd);
        const day = dayKey();
        const [status, committed, reserved] = (await redis.eval(
          RESERVE,
          2,
          day,
          resKey(id),
          String(amount),
          String(ceilingMicros),
          String(opts.reservationTtlSec),
          String(DAY_TTL_SEC),
        )) as [number, number, number];
        if (Number(status) === 1) {
          return { ok: true, reservation: { id, dayKey: day, amountMicros: amount }, committedMicros: Number(committed), reservedMicros: Number(reserved) };
        }
        return {
          ok: false,
          reason: Number(status) === -1 ? 'duplicate_id' : 'ceiling_reached',
          committedMicros: Number(committed),
          reservedMicros: Number(reserved),
        };
      }),
    settle: (reservation, outcome) =>
      guarded('spend.settle', async () => {
        const actual = outcome.kind === 'actual' ? toMicros(outcome.costUsd) : outcome.kind === 'none' ? 0 : -1;
        const [ok, , committedAdded] = (await redis.eval(SETTLE, 2, reservation.dayKey, resKey(reservation.id), String(actual))) as [number, number, number];
        return { settled: Number(ok) === 1, committedMicros: Number(committedAdded) };
      }),
    totals: () =>
      guarded('spend.totals', async () => {
        const h = await redis.hgetall(dayKey());
        return { committedMicros: Number(h.committed ?? 0), reservedMicros: Number(h.reserved ?? 0), ceilingMicros };
      }),
    reset: () =>
      guarded('spend.reset', async () => {
        await redis.del(dayKey());
      }),
  };
}
