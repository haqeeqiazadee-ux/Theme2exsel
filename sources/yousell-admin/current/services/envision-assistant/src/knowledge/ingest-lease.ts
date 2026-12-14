// Ingest serialisation (BACKLOG.md item 3, Codex R2: "concurrent ingestion can delete current
// evidence"). One ingest per tenant and collection at a time, held through the service's EXISTING
// expiring semaphore (src/redis/semaphore.ts, limit 1) and the SAME heartbeat helper the turn uses
// (src/redis/lease-heartbeat.ts holdLease: owner-checked renew every TTL/3, abort on loss).
// Codex C1 R1 #1: the run is fenced, not just checked at the end:
//  - the lease's abort signal is carried through the turn context, so every outbound request the
//    run makes (Voyage, Qdrant through the egress guard) is cancelled when the lease is lost;
//  - the ingest calls guard.assertOwner() (an owner check in Redis) before EVERY upsert batch and
//    before reconciliation; on loss it throws, nothing more is written and reconcile never runs.
// A second run while one is live is refused ('busy').
import { holdLease } from '../redis/lease-heartbeat';
import type { Semaphores } from '../redis/semaphore';
import { LeaseLostError, runInTurnContext } from '../turn-context';

export type LeaseRun<T> = { readonly status: 'ok'; readonly value: T } | { readonly status: 'busy' } | { readonly status: 'lease_lost' };

/** Handed to the ingest: the cancellation signal and the per-write ownership fence. */
export interface IngestGuard {
  readonly signal: AbortSignal;
  assertOwner(): Promise<void>;
}

export function ingestLeaseName(tenantId: string, collection: string): string {
  return `ingest:${tenantId}:${collection}`;
}

export async function withIngestLease<T>(semaphores: Semaphores, name: string, leaseMs: number, fn: (guard: IngestGuard) => Promise<T>): Promise<LeaseRun<T>> {
  const lease = await semaphores.acquire(name, 1, leaseMs);
  if (!lease) return { status: 'busy' };
  const held = holdLease(semaphores, lease, leaseMs);
  const guard: IngestGuard = {
    signal: held.signal,
    assertOwner: async () => {
      if (held.signal.aborted) throw new LeaseLostError();
      await held.assertOwner();
    },
  };
  try {
    const value = await runInTurnContext({ signal: held.signal, fence: guard.assertOwner }, () => fn(guard));
    await guard.assertOwner();
    return { status: 'ok', value };
  } catch (err) {
    if (err instanceof LeaseLostError || held.lost() || held.signal.aborted) return { status: 'lease_lost' };
    throw err;
  } finally {
    held.stop();
    await semaphores.release(held.current()).catch(() => undefined);
  }
}
