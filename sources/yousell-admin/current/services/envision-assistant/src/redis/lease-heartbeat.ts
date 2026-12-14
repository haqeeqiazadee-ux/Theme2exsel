// Lease heartbeat shared by every lease holder (MOVED here from turn.ts, Codex C1 R1 #1-#3, so the
// turn, the ingest run and /assistant/forget use the same helper): renews the lease every TTL/3
// through the semaphore's OWNER-CHECKED renew(); a failed or refused renewal marks it lost and
// aborts the signal; an optional hard deadline aborts it too. assertOwner() is the fence a holder
// runs before each write: it throws LeaseLostError unless the lease is still live in Redis.
import type { SemaphoreLease, Semaphores } from './semaphore';
import { errorCode } from '../logging';
import { LeaseLostError, TurnDeadlineError } from '../turn-context';

/** The lease a turn holds: renewed by heartbeat, lost on a refused renewal, bounded by the deadline. */
export interface HeldLease {
  readonly signal: AbortSignal;
  readonly lost: () => boolean;
  current(): SemaphoreLease;
  /** Owner check in Redis; throws LeaseLostError when the lease is no longer held. */
  assertOwner(): Promise<void>;
  stop(): void;
}

export function holdLease(semaphores: Semaphores, lease: SemaphoreLease, leaseMs: number, deadlineMs?: number): HeldLease {
  let current = lease;
  let lost = false;
  const ctl = new AbortController();
  const loseLease = () => {
    lost = true;
    ctl.abort(new LeaseLostError());
  };
  const beat = setInterval(() => {
    semaphores
      .renew(current, leaseMs)
      .then((r) => (r ? (current = r) : loseLease()))
      .catch((err) => {
        console.warn('[envision-assistant] lease renewal failed', errorCode(err));
        loseLease();
      });
  }, Math.max(1, Math.floor(leaseMs / 3)));
  beat.unref?.();
  const deadline = deadlineMs === undefined ? null : setTimeout(() => ctl.abort(new TurnDeadlineError()), deadlineMs);
  deadline?.unref?.();
  return {
    signal: ctl.signal,
    lost: () => lost,
    current: () => current,
    assertOwner: async () => {
      if (lost || !(await semaphores.held(current))) throw new LeaseLostError();
    },
    stop: () => {
      clearInterval(beat);
      if (deadline) clearTimeout(deadline);
    },
  };
}

