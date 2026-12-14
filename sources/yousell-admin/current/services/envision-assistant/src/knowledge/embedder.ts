// Embeddings for the Envision collections: yousell's Voyage embedder (embedders/voyage.ts, via
// the embedders/index.ts re-export) pinned to voyage-3.5-lite at 1024 dims (D4).
// The deterministic hash embedder (yousell embeddings.ts) is the registry's last-resort fallback;
// it is BLOCKED in production: requesting it throws, whatever the flag. Outside production it is
// allowed only with ENVISION_ALLOW_DETERMINISTIC_EMBEDDER=true (tests, offline runs).
import { deterministicEmbedder, type DenseEmbedder } from '@/lib/ai/rag/embeddings';
import { createVoyageEmbedder, selectLeanEmbedder } from '@/lib/ai/rag/embedders/index';
import { DOCUMENT_BACKOFF, pacedDenseEmbedder, QUERY_BACKOFF, type AttemptFunding, type BackoffPolicy, type Pacer } from './voyage-pacing';

export class DeterministicEmbedderBlockedError extends Error {
  readonly code = 'deterministic_embedder_blocked';
  constructor(reason: string) {
    super(`deterministic embedder refused: ${reason}`);
    this.name = 'DeterministicEmbedderBlockedError';
  }
}

export interface EmbedderPolicy {
  readonly production: boolean;
  readonly allowDeterministic: boolean;
}

export function assertEmbedderAllowed(embedder: DenseEmbedder, policy: EmbedderPolicy): DenseEmbedder {
  if (embedder.name !== deterministicEmbedder.name) return embedder;
  if (policy.production) throw new DeterministicEmbedderBlockedError('NODE_ENV=production');
  if (!policy.allowDeterministic) throw new DeterministicEmbedderBlockedError('ENVISION_ALLOW_DETERMINISTIC_EMBEDDER is not true');
  return embedder;
}

export interface EnvisionEmbedders {
  readonly document: DenseEmbedder;
  readonly query: DenseEmbedder;
  readonly model: string;
  readonly dim: number;
  readonly kind: 'voyage' | 'deterministic';
}

export function createEnvisionEmbedders(
  opts: EmbedderPolicy & {
    model: string;
    dim: number;
    env?: NodeJS.ProcessEnv;
    pacer?: Pacer;
    funding?: () => AttemptFunding | undefined;
    pricePerM?: number;
    /** The load owns retries; production sets this inner HTTP wrapper to one attempt. */
    documentBackoff?: BackoffPolicy;
    /** Query admission budget (ENVISION_QUERY_EMBED_WAIT_MS, default 1500): beyond it, dense is skipped. */
    queryWaitMs?: number;
  },
): EnvisionEmbedders {
  const env = opts.env ?? process.env;
  if (env.VOYAGE_API_KEY) {
    // Wrapped, not edited (voyage-pacing.ts): documents are paced by ENVISION_EMBED_TPM/RPM and
    // retried patiently on 429; queries get one quick retry inside the turn deadline.
    return {
      document: pacedDenseEmbedder(createVoyageEmbedder({ model: opts.model, outputDimension: opts.dim, inputType: 'document' }), {
        pacer: opts.pacer,
        policy: opts.documentBackoff ?? DOCUMENT_BACKOFF,
        // Every ingest attempt reserves its worst case (Codex C1 R1 #5); query embeddings are
        // reserved by their caller for every allowed attempt (QUERY_BACKOFF.maxAttempts).
        funding: opts.funding,
        pricePerM: opts.pricePerM,
      }),
      // D1 / BACKLOG item 6: queries share the account pacer through deadline-aware admission; they
      // never queue behind ingest, and a query that cannot be admitted in time skips the dense leg.
      query: pacedDenseEmbedder(createVoyageEmbedder({ model: opts.model, outputDimension: opts.dim, inputType: 'query' }), {
        policy: QUERY_BACKOFF,
        pacer: opts.pacer,
        admission: { maxWaitMs: opts.queryWaitMs ?? 1500 },
      }),
      model: opts.model,
      dim: opts.dim,
      kind: 'voyage',
    };
  }
  // No Voyage key: the only other registry outcomes are Jina/BGE (different vector spaces from the
  // pinned model, so refused) or the deterministic placeholder (blocked by policy above).
  const fallback = selectLeanEmbedder();
  if (fallback.kind !== 'deterministic') {
    throw new Error(`embedder: VOYAGE_API_KEY missing; refusing ${fallback.kind} (collections are pinned to ${opts.model})`);
  }
  const det = assertEmbedderAllowed(fallback.embedder, opts);
  if (det.dim !== opts.dim) throw new Error(`embedder: deterministic dim ${det.dim} != ${opts.dim}`);
  return { document: det, query: det, model: det.name, dim: det.dim, kind: 'deterministic' };
}
