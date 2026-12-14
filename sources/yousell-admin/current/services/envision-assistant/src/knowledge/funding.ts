// Spend reservations for PAID retrieval calls (Codex R1 finding 6): the Voyage query embedding and a
// remote rerank pass go through the same atomic reserve -> call -> settle path as model calls
// (src/redis/spend-reservation.ts). The providers report no usage back to this service, so a funded
// call always settles at its reserved worst case (outcome 'unknown').
//
// No funding object (no Redis), a refused reservation (ceiling reached) or a store error all mean
// "unfunded": the caller makes NO paid call and degrades to engine-only search.
import type { SpendReservations } from '../redis/spend-reservation';

export type Funded<T> = { readonly funded: true; readonly value: T } | { readonly funded: false; readonly reason: 'ceiling_reached' | 'store_unavailable' | 'unfunded' };

export interface RetrievalFunding {
  run<T>(worstCaseUsd: number, fn: () => Promise<T>): Promise<Funded<T>>;
}

export function createRetrievalFunding(spend: SpendReservations): RetrievalFunding {
  return {
    async run(worstCaseUsd, fn) {
      let r;
      try {
        r = await spend.reserve(worstCaseUsd);
      } catch {
        return { funded: false, reason: 'store_unavailable' };
      }
      if (!r.ok) return { funded: false, reason: 'ceiling_reached' };
      try {
        const value = await fn();
        await spend.settle(r.reservation, { kind: 'unknown' }).catch(() => undefined);
        return { funded: true, value };
      } catch (err) {
        await spend.settle(r.reservation, { kind: 'unknown' }).catch(() => undefined);
        throw err;
      }
    },
  };
}

/** Runs fn only when funded; a zero-cost call (deterministic embedder) needs no funding. */
export async function fundedCall<T>(funding: RetrievalFunding | undefined, worstCaseUsd: number, fn: () => Promise<T>): Promise<Funded<T>> {
  if (worstCaseUsd <= 0) return { funded: true, value: await fn() };
  if (!funding) return { funded: false, reason: 'unfunded' };
  return funding.run(worstCaseUsd, fn);
}
