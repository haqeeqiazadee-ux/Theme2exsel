export type IngestStage = 'export_page' | 'embed' | 'upsert' | 'reconcile' | 'ensure_collection';
export type Sleep = (ms: number) => Promise<void>;

export interface IngestRetryOptions {
  readonly maxAttempts?: number;
  readonly baseMs?: number;
  readonly sleep?: Sleep;
}

export type IngestAttempts = Partial<Record<IngestStage, number>>;

const realSleep: Sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Load-path error classification (producer -> code -> disposition):
 * - voyage-pacing / yousell Voyage: voyage_429, voyage_timeout, voyage_transport and
 *   voyage_http_429/5xx are transient; voyage_http_other, voyage_not_configured,
 *   voyage_request_exceeds_tpm, voyage_429_deferred, voyage_query_budget and voyage_unfunded
 *   are permanent. deterministic_embedder_blocked and uncoded embedder configuration/shape
 *   errors are permanent. lease_lost and turn_deadline are permanent control signals.
 * - product-evidence-store: qdrant_unreachable is transient (the store emits it only when a
 *   Qdrant fetch rejects); collection_probe_failed, collection_create_failed,
 *   payload_index_failed, upsert_failed, delete_failed, search_failed and scroll_failed are
 *   transient only for HTTP 429/5xx (or a preserved timeout/network cause), and permanent for
 *   other HTTP statuses. missing_qdrant_url, missing_qdrant_api_key, invalid_args,
 *   invalid_point and invalid_vector_dim are permanent.
 * - catalogue-client: catalogue_http_429/5xx are transient; catalogue_http_other and
 *   catalogue_not_configured are permanent.
 * - fetch TypeError: transient only when its message/cause identifies a request/network failure;
 *   malformed-response and programming TypeErrors are permanent.
 */

const NETWORK_CAUSE_CODES = /^(?:ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|ENETUNREACH|EHOSTUNREACH|UND_ERR_[A-Z0-9_]+)$/i;
const NETWORK_TYPE_ERROR_MESSAGE = /^(?:fetch failed|failed to fetch|networkerror(?: when attempting to fetch resource\.)?|load failed)$/i;

function errorCause(err: unknown): unknown {
  return err instanceof Error ? (err as Error & { cause?: unknown }).cause : undefined;
}

function isTimeoutOrAbort(err: unknown): boolean {
  if (!(err instanceof Error)) return false;
  return err.name === 'TimeoutError' || err.name === 'AbortError' || isTimeoutOrAbort(errorCause(err));
}

function isNetworkTypeError(err: unknown): boolean {
  if (!(err instanceof TypeError)) return false;
  if (NETWORK_TYPE_ERROR_MESSAGE.test(err.message.trim())) return true;
  const cause = errorCause(err);
  if (cause && typeof cause === 'object') {
    const code = String((cause as { code?: unknown }).code ?? '');
    if (NETWORK_CAUSE_CODES.test(code)) return true;
  }
  return isNetworkTypeError(cause);
}

function httpStatus(err: Error, code: string): number | undefined {
  const text = `${code} ${err.message}`;
  const match = /(?:http_|status\D*|->\s*)(\d{3})\b/i.exec(text);
  return match ? Number(match[1]) : undefined;
}

function errorCode(err: unknown): string | number {
  if (err instanceof Error) return (err as Error & { code?: string | number }).code ?? err.name;
  return 'error';
}

export function isTransientIngestError(err: unknown): boolean {
  if (!(err instanceof Error)) return false;
  const code = String((err as Error & { code?: string | number }).code ?? '');
  if (isTimeoutOrAbort(err) || isNetworkTypeError(err)) return true;
  if (code === 'lease_lost' || code === 'turn_deadline' || code === 'invalid_args') return false;
  if (code === 'voyage_429' || code === 'voyage_timeout' || code === 'voyage_transport') return true;
  if (code === 'voyage_429_deferred' || code === 'voyage_query_budget' || code === 'voyage_unfunded'
    || code === 'voyage_not_configured' || code === 'voyage_request_exceeds_tpm') return false;
  if (code === 'qdrant_unreachable') return true;
  const status = httpStatus(err, code);
  return status === 429 || (status !== undefined && status >= 500);
}

export class IngestStageError extends Error {
  readonly code: string | number;
  constructor(
    readonly stage: IngestStage,
    readonly attempts: number,
    readonly page: number | undefined,
    readonly cause: unknown,
  ) {
    super(`ingest ${stage} failed`);
    this.name = 'IngestStageError';
    this.code = errorCode(cause);
  }
}

export async function withIngestRetry<T>(
  stage: IngestStage,
  operation: () => Promise<T>,
  attempts: IngestAttempts,
  opts: IngestRetryOptions = {},
  page?: number,
): Promise<T> {
  const maxAttempts = opts.maxAttempts ?? 3;
  const sleep = opts.sleep ?? realSleep;
  let requestAttempts = 0;
  for (;;) {
    requestAttempts++;
    attempts[stage] = (attempts[stage] ?? 0) + 1;
    try {
      return await operation();
    } catch (err) {
      if (String((err as { code?: unknown } | null)?.code ?? '') === 'lease_lost') throw err;
      if (!isTransientIngestError(err) || requestAttempts >= maxAttempts) {
        throw new IngestStageError(stage, requestAttempts, page, err);
      }
      await sleep((opts.baseMs ?? 100) * 2 ** (requestAttempts - 1));
    }
  }
}
