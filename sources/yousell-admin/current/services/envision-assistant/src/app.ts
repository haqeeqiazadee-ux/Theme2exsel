// envision-assistant HTTP service. Loaded by bootstrap.mjs AFTER host bindings narrowed env and
// installed the egress allowlist.
//   GET  /health            liveness + readiness flags (presence only, no secret values)
//   POST /assistant/turn    WP-signed assertion required (X-T2X-Assertion)
//   POST /search            WP-signed assertion required; returns the plan 12.3 result contract
//   POST /internal/ingest   Bearer INTERNAL_INGEST_TOKEN; nightly catalogue / policy / image ingestion,
//                           one run per tenant and collection at a time (Redis ingest lease)
//   POST /assistant/forget  WP-signed assertion required; erases this session (plan 12.2)
import { timingSafeEqual } from 'node:crypto';
import express, { type NextFunction, type Request, type Response } from 'express';
import { z } from 'zod';
import { routeRequest } from '@/lib/ai/multi-llm-router';
import { getAllCircuitBreakerStats } from '@/lib/circuit-breaker';
import { createInMemoryRateStore, keyFor, type RateStore } from '@/lib/core/guardrails/rate-limiter';
import { rrfFuse } from '@/lib/ai/rag/hybrid';
import { jaccardScorer, selectLeanReranker } from '@/lib/ai/rag/reranker';
import { recordedDbCalls } from '@/lib/supabase';
import { describeConfig, loadConfig, type ServiceConfig } from './config';
import { bindCostStore } from './cost-store';
import { buildGraph, type GraphDeps, type PolicyHit, type PolicySearchResult } from './graph';
import { selectGuard } from './guard';
import { createRedisNonceStore, verifyAssertion, type NonceStore } from './http/assertion';
import { policyQueryText } from './knowledge/chunker';
import { createCatalogueClient, type CatalogueClient } from './knowledge/catalogue-client';
import { createEnvisionEmbedders, type EnvisionEmbedders } from './knowledge/embedder';
import { createRetrievalFunding, fundedCall, type RetrievalFunding } from './knowledge/funding';
import { ingestCatalogue, ingestImages, ingestPolicies } from './knowledge/ingest';
import { ingestLeaseName, withIngestLease, type IngestGuard } from './knowledge/ingest-lease';
import { IngestStageError, type IngestAttempts } from './knowledge/ingest-retry';
import { runImageSearch } from './knowledge/image-search';
import { createVoyageMultimodalEmbedder, type ImageEmbedder } from './knowledge/multimodal-embedder';
import { createPacer, DOCUMENT_BACKOFF, pacedImageEmbedder, QUERY_BACKOFF } from './knowledge/voyage-pacing';
import { collectionSpecs, getProduct, searchDense, searchSparse, type QdrantContext } from './knowledge/qdrant';
import { SearchFilters } from './knowledge/result-contract';
import { runSearch, type SearchDeps } from './knowledge/search';
import { forgetSession, type ForgetDeps } from './lifecycle/forget';
import { errorCode, installSafeConsole } from './logging';
import { createCheckpointer, saverTtlMinutes } from './redis/checkpointer';
import { fenceCheckpointer } from './redis/fenced-saver';
import { createRedis, StoreUnavailableError, type RedisClient } from './redis/client';
import { createRedisBudgetLedger } from './redis/budget-ledger';
import { createRedisCostCircuitBreaker } from './redis/cost-breaker';
import { createRedisCostStore } from './redis/cost-store';
import { createRedisRateStore } from './redis/rate-store';
import { createSemaphores, type Semaphores } from './redis/semaphore';
import { createSessionIndex, type SessionIndex } from './redis/session-index';
import { createSessionLog, type SessionLog } from './redis/session-log';
import { createSpendReservations, type SpendReservations } from './redis/spend-reservation';
import { worstCaseForEmbed } from './spend';
import { createLangSmithWriter, type LangSmithWriter } from './tracing/langsmith';
import { createLiveFactsReader } from './tools/live-facts';
import { createWebResearch } from './tools/web-research';
import { runTurn } from './turn';
import type { MediaDeps } from './media';
import { countingProviderCalls } from './provider-calls';
import { runInTurnContext } from './turn-context';
export { createMediaDeps } from './media';

export const SERVICE_NAME = 'envision-assistant';

export interface ServiceDeps {
  readonly media?: MediaDeps | null;
  readonly cfg: ServiceConfig;
  readonly redis: RedisClient | null;
  readonly rate: RateStore;
  readonly spend: SpendReservations | null;
  readonly sessionLog: SessionLog | null;
  /** Per-session turn lease (expiring semaphore, limit 1). */
  readonly semaphores: Semaphores | null;
  readonly nonces: NonceStore | null;
  readonly graph: ReturnType<typeof buildGraph> | null;
  readonly langsmith: LangSmithWriter;
  readonly searchDeps: SearchDeps;
  readonly qdrant: QdrantContext | null;
  readonly embedders: EnvisionEmbedders | null;
  readonly checkpointerKind: string;
  readonly guardReason: string;
  readonly fetchFn?: typeof fetch;
  /** Absolute session TTL + erasure index (card C1); absent without Redis. */
  readonly sessionIndex?: SessionIndex | null;
  /** /assistant/forget dependencies; absent without Redis (the route then answers 503). */
  readonly forget?: ForgetDeps | null;
  /** voyage-multimodal-3 document embedder for the image index (ingest target 'images'). */
  readonly imageEmbedder?: ImageEmbedder | null;
}

const ProductId = z.string().regex(/^[1-9]\d{0,11}$/);

/** Typed widget actions (plan 12.1): the visitor's click. A message can never produce one. */
export const TurnAction = z.discriminatedUnion('tool', [
  z.object({ tool: z.literal('live_facts'), product_ids: z.array(ProductId).min(1).max(20) }).strict(),
  z.object({ tool: z.literal('add_to_cart'), product_id: ProductId, qty: z.number().int().min(1).max(9999) }).strict(),
  z.object({ tool: z.literal('request_quote'), product_id: ProductId, qty: z.number().int().min(1).max(999) }).strict(),
  z.object({ tool: z.literal('order_status') }).strict(),
  z.object({ tool: z.literal('contact'), reason: z.enum(['lead', 'handoff']) }).strict(),
]);

/**
 * Image route input. The WP /turn body is capped at 64 KB (card C2), so a photo arrives as a small
 * downscaled data URL (<= 60,000 chars); barcodes and OCR text are decoded in the widget.
 */
export const TurnImage = z
  .object({
    barcodes: z.array(z.string().regex(/^[0-9 -]{8,20}$/)).max(5).optional(),
    ocr_text: z.string().max(2000).optional(),
    image_b64: z.string().max(60_000).regex(/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/).optional(),
  })
  .strict()
  .refine((i) => Boolean(i.barcodes?.length || i.ocr_text?.trim() || i.image_b64), { message: 'image needs barcodes, ocr_text or image_b64' });

const TurnBody = z
  .object({
    message: z.string().trim().max(4000).default(''),
    event_id: z.string().regex(/^[A-Za-z0-9_.:-]{1,128}$/).optional(),
    tab_id: z.string().regex(/^[A-Za-z0-9_.:-]{1,128}$/).optional(),
    last_seen_seq: z.number().int().nonnegative().optional(),
    filters: SearchFilters.optional(),
    has_image: z.boolean().optional(),
    action: TurnAction.optional(),
    image: TurnImage.optional(),
  })
  .strict()
  .refine((b) => b.message.length > 0 || b.action !== undefined || b.image !== undefined, { message: 'message, action or image is required', path: ['message'] });

const SearchBody = z
  .object({ query: z.string().trim().min(1).max(500), filters: SearchFilters.default({}), limit: z.number().int().min(1).max(50).default(20) })
  .strict();

const PolicyPage = z.object({ url: z.string().url(), title: z.string().max(300), text: z.string().min(1).max(200_000), updated_at: z.string() }).strict();
const IngestBody = z
  .object({
    target: z.enum(['products', 'policies', 'images']),
    pages: z.array(PolicyPage).max(200).optional(),
    max_pages: z.number().int().min(1).max(1000).optional(),
    per_page: z.number().int().min(1).max(200).optional(),
    /** false: upsert only, never delete older generations (e.g. a single-page policy refresh). */
    reconcile: z.boolean().optional(),
  })
  .strict();

function bearerOk(header: string | undefined, token: string): boolean {
  if (!token || !header?.startsWith('Bearer ')) return false;
  const a = Buffer.from(header.slice(7));
  const b = Buffer.from(token);
  return a.length === b.length && timingSafeEqual(a, b);
}

function storeDown(res: Response): void {
  res.status(503).json({ error: 'ai_unavailable', fallback: 'plain_search' });
}

async function authorise(deps: ServiceDeps, req: Request, res: Response) {
  if (!deps.nonces) {
    storeDown(res);
    return null;
  }
  const v = await verifyAssertion(req.header('x-t2x-assertion'), deps.cfg.assertionSecret, deps.nonces);
  if (!v.ok) {
    if (v.error === 'store_unavailable') storeDown(res);
    else res.status(401).json({ error: 'assertion_rejected', reason: v.error });
    return null;
  }
  return v.claims;
}

export function createServer(deps: ServiceDeps) {
  const app = express();
  app.disable('x-powered-by');
  // Only this exact route consumes the larger body; all other routes retain the 256 KB parser.
  app.post('/assistant/media', express.json({ limit: '2mb' }), async (req, res) => {
    const claims = await authorise(deps, req, res);
    if (!claims) return;
    const body = z.object({
      kind: z.literal('audio'),
      mime: z.string().transform((s) => s.split(';')[0].trim().toLowerCase()).pipe(z.enum(['audio/webm', 'audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav'])),
      data_b64: z.string().min(1).max(1_400_000).regex(/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/),
    }).strict().safeParse(req.body);
    if (!body.success) { res.status(400).json({ error: 'invalid_body' }); return; }
    const audio = Buffer.from(body.data.data_b64, 'base64');
    if (!audio.length || audio.length > 1_000_000 || audio.toString('base64') !== body.data.data_b64) {
      res.status(400).json({ error: 'invalid_body' }); return;
    }
    if (!deps.media || !deps.cfg.media.enabled) { res.status(503).json({ error: 'media_unavailable' }); return; }
    try {
      for (const [key, caps] of [
        [keyFor(SERVICE_NAME, `media:${claims.sid}`), { perMinute: deps.cfg.media.perMinute, perHour: deps.cfg.media.perHour }],
        // Whisper is billed per audio second, not tokens: use existing daily request counters.
        [keyFor(SERVICE_NAME, `turns:${claims.sid}`), { perDay: deps.cfg.session.turnsPerSession }],
      ] as const) {
        const r = await deps.rate.check(key, caps);
        if (!r.allowed) { res.setHeader('Retry-After', String(r.retryAfterSec ?? 60)).status(429).json({ error: 'rate_limited', reason: r.reason ?? 'rate' }); return; }
      }
    } catch { storeDown(res); return; }
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      const deadline = new Promise<never>((_, reject) => {
        timer = setTimeout(() => { controller.abort(); reject(new Error('media_deadline')); }, 20_000);
      });
      const result = await Promise.race([
        runInTurnContext({ signal: controller.signal, fence: async () => {} }, () =>
          countingProviderCalls(() => deps.media!.transcribe(audio, body.data.mime))),
        deadline,
      ]);
      // Transcript is NOT screened or sent to another model here. It returns to the browser;
      // if submitted as a question later, it passes through the normal turn guard.
      // Neither audio nor transcript enters Redis, session state, logs, LangSmith or Langfuse.
      res.json({ kind: 'audio', text: result.value.text.replace(/\s+/g, ' ').trim().slice(0, 500) });
    } catch (err) {
      const timeout = controller.signal.aborted || errorCode(err) === 'timeout';
      console.warn(`[${SERVICE_NAME}] media failed`, `code=${timeout ? 'timeout' : errorCode(err)}`);
      res.status(timeout ? 504 : 502).json({ error: timeout ? 'media_timeout' : 'media_failed' });
    } finally { if (timer) clearTimeout(timer); }
  });
  // Express's default parser error handler can print fragments of malformed JSON. Withhold it
  // for media so even a malformed upload cannot leak audio bytes through a syntax-error log.
  app.use('/assistant/media', (err: unknown, _req: Request, res: Response, _next: NextFunction) => {
    const tooLarge = (err as { type?: string })?.type === 'entity.too.large';
    res.status(tooLarge ? 413 : 400).json({ error: 'invalid_body' });
  });
  app.use(express.json({ limit: '256kb' }));

  app.get('/health', async (_req, res) => {
    let redis = false;
    try {
      redis = deps.redis ? (await deps.redis.ping()) === 'PONG' : false;
    } catch {
      redis = false;
    }
    res.json({
      ok: true,
      media: Boolean(deps.media && deps.cfg.media.enabled && deps.nonces && deps.cfg.assertionSecret && redis),
      service: SERVICE_NAME,
      ai_ready: Boolean(redis && deps.graph && deps.spend && deps.cfg.assertionSecret),
      redis,
      checkpointer: deps.checkpointerKind,
      guard: deps.guardReason,
      breakers: getAllCircuitBreakerStats().length,
      cost_store_calls: recordedDbCalls.length,
      config: describeConfig(deps.cfg),
    });
  });

  app.post('/assistant/turn', async (req, res) => {
    const claims = await authorise(deps, req, res);
    if (!claims) return;
    const body = TurnBody.safeParse(req.body ?? {});
    if (!body.success) {
      res.status(400).json({ error: 'invalid_body', issues: body.error.issues.map((i) => i.path.join('.')) });
      return;
    }
    if (!deps.graph || !deps.sessionLog || !deps.spend || !deps.semaphores) {
      storeDown(res);
      return;
    }
    try {
      const out = await runTurn(
        {
          cfg: deps.cfg,
          graph: deps.graph,
          rate: deps.rate,
          sessionLog: deps.sessionLog,
          semaphores: deps.semaphores,
          langsmith: deps.langsmith,
          fetchFn: deps.fetchFn,
          sessionIndex: deps.sessionIndex ?? undefined,
        },
        claims,
        body.data,
      );
      if (out.kind === 'rate_limited') {
        res.setHeader('Retry-After', String(out.retryAfterSec)).status(429).json({ error: 'rate_limited', reason: out.reason });
      } else if (out.kind === 'stale') {
        res.status(409).json({ error: 'stale_seq', current_seq: out.currentSeq });
      } else if (out.kind === 'seq_required') {
        res.status(400).json({ error: 'last_seen_seq_required' });
      } else if (out.kind === 'busy') {
        res.setHeader('Retry-After', '1').status(409).json({ error: 'session_busy' });
      } else if (out.kind === 'lease_lost') {
        res.setHeader('Retry-After', '1').status(503).json({ error: 'turn_interrupted' });
      } else if (out.kind === 'timeout') {
        res.status(504).json({ error: 'turn_timeout' });
      } else if (out.kind === 'session_expired') {
        res.status(401).json({ error: 'session_expired', session_reset: true });
      } else {
        res.json(out.body);
      }
    } catch (err) {
      if (err instanceof StoreUnavailableError) storeDown(res);
      else {
        // E1: a failed turn was invisible in the Railway logs. The code is allowlisted (logging.ts):
        // never the exception text.
        console.warn(`[${SERVICE_NAME}] turn failed`, `code=${errorCode(err)}`);
        res.status(502).json({ error: 'turn_failed' });
      }
    }
  });

  app.post('/assistant/forget', async (req, res) => {
    const claims = await authorise(deps, req, res);
    if (!claims) return;
    if (!z.object({}).strict().safeParse(req.body ?? {}).success) {
      res.status(400).json({ error: 'invalid_body' });
      return;
    }
    if (!deps.forget) {
      storeDown(res);
      return;
    }
    try {
      const out = await forgetSession(deps.forget, claims.sid);
      if (out.kind === 'busy') {
        res.setHeader('Retry-After', '2').status(409).json({ error: 'session_busy' });
        return;
      }
      if (out.kind === 'lease_lost') {
        res.setHeader('Retry-After', '2').status(503).json({ error: 'forget_interrupted' });
        return;
      }
      const traces = { langfuse: out.langfuse.status, langsmith: out.langsmith.status };
      if (out.kind === 'trace_pending') {
        // Session state is gone; the trace deletion is retried by calling /forget again.
        res.status(502).json({ error: 'trace_delete_pending', traces });
        return;
      }
      res.json({ forgotten: true, session_reset: true, deleted: { threads: out.threads, keys: out.keys }, traces });
    } catch (err) {
      if (err instanceof StoreUnavailableError) storeDown(res);
      else res.status(502).json({ error: 'forget_failed' });
    }
  });

  app.post('/search', async (req, res) => {
    const claims = await authorise(deps, req, res);
    if (!claims) return;
    const body = SearchBody.safeParse(req.body ?? {});
    if (!body.success) {
      res.status(400).json({ error: 'invalid_body', issues: body.error.issues.map((i) => i.path.join('.')) });
      return;
    }
    try {
      const r = await deps.rate.check(keyFor(SERVICE_NAME, `search:${claims.sid}`), { perHour: deps.cfg.rate.sessionPerHour * 2 });
      if (!r.allowed) {
        res.setHeader('Retry-After', String(r.retryAfterSec ?? 60)).status(429).json({ error: 'rate_limited', reason: r.reason });
        return;
      }
      // The search rate key is session data too: capped at the absolute limit (Codex C1 R1 #8).
      if (deps.sessionIndex) {
        await deps.sessionIndex.admit(claims.sid);
        await deps.sessionIndex.capRetention(claims.sid);
      }
    } catch {
      // Rate store down: plain search keeps working (plan 13.2); only AI calls fail closed.
    }
    const { resultSet, degraded } = await runSearch(deps.searchDeps, body.data.query, body.data.filters, body.data.limit);
    res.json({ ...resultSet, degraded });
  });

  app.post('/internal/ingest', async (req, res) => {
    if (!bearerOk(req.header('authorization'), deps.cfg.ingestToken)) {
      res.status(401).json({ error: 'unauthorised' });
      return;
    }
    const body = IngestBody.safeParse(req.body ?? {});
    if (!body.success) {
      res.status(400).json({ error: 'invalid_body', issues: body.error.issues.map((i) => i.path.join('.')) });
      return;
    }
    if (!deps.qdrant || !deps.embedders) {
      res.status(503).json({ error: 'knowledge_store_unconfigured' });
      return;
    }
    const specs = collectionSpecs(deps.embedders.dim, deps.cfg.imageEmbed.dim);
    const catalogue = deps.searchDeps.catalogue;
    if ((body.data.target === 'products' || body.data.target === 'images') && !catalogue) {
      res.status(503).json({ error: 'catalogue_unconfigured' });
      return;
    }
    if (body.data.target === 'images' && !deps.imageEmbedder) {
      res.status(503).json({ error: 'image_embedder_unconfigured' });
      return;
    }
    if (!deps.semaphores) {
      // BACKLOG item 3: no lock, no ingest (two unserialised runs can delete current points).
      res.status(503).json({ error: 'ingest_lock_unavailable' });
      return;
    }
    const target = body.data.target;
    const spec = target === 'products' ? specs.envision_products : target === 'policies' ? specs.envision_policies : specs.envision_product_images;
    try {
      const run = await withIngestLease(deps.semaphores, ingestLeaseName(deps.cfg.tenantId, spec.name), deps.cfg.ingest.leaseMs, (guard) =>
        runIngest(deps, target, spec, catalogue, body.data, guard),
      );
      if (run.status === 'busy') res.status(409).json({ error: 'ingest_busy', collection: spec.name });
      else if (run.status === 'lease_lost') res.status(503).json({ error: 'ingest_lease_lost', collection: spec.name });
      else {
        const receipt = run.value;
        console.info(`[${SERVICE_NAME}] ingest finished target=${target} points=${receipt.points} pages=${receipt.pages ?? 0} deleted=${receipt.deleted} reconciled=${receipt.reconciled} attempts=${attemptSummary(receipt.attempts)}`);
        res.json(receipt);
      }
    } catch (err) {
      if (err instanceof StoreUnavailableError) res.status(503).json({ error: 'ingest_lock_unavailable' });
      else {
        const stageError = err instanceof IngestStageError ? err : undefined;
        const code = err instanceof Error ? (err as { code?: string | number }).code ?? err.name : 'error';
        console.warn(`[${SERVICE_NAME}] ingest failed target=${target} stage=${stageError?.stage ?? 'ensure_collection'} code=${String(code)} attempts=${stageError?.attempts ?? 1}${stageError?.page === undefined ? '' : ` page=${stageError.page}`}`);
        res.status(502).json({
          error: 'ingest_failed',
          code,
          stage: stageError?.stage ?? 'ensure_collection',
          ...(stageError?.page === undefined ? {} : { page: stageError.page }),
        });
      }
    }
  });

  return app;
}

type IngestTarget = 'products' | 'policies' | 'images';
type IngestRequest = { pages?: Array<{ url: string; title: string; text: string; updated_at: string }>; max_pages?: number; per_page?: number; reconcile?: boolean };

function attemptSummary(attempts: IngestAttempts): string {
  return (['ensure_collection', 'export_page', 'embed', 'upsert', 'reconcile'] as const)
    .filter((stage) => attempts[stage] !== undefined)
    .map((stage) => `${stage}:${attempts[stage]}`)
    .join(',');
}

async function runIngest(
  deps: ServiceDeps,
  target: IngestTarget,
  spec: ReturnType<typeof collectionSpecs>[keyof ReturnType<typeof collectionSpecs>],
  catalogue: CatalogueClient | undefined,
  body: IngestRequest,
  guard: IngestGuard,
) {
  const qdrant = deps.qdrant!;
  const embedders = deps.embedders!;
  if (target === 'images') {
    return ingestImages({
      ctx: qdrant,
      spec,
      catalogue: catalogue!,
      embedder: deps.imageEmbedder!,
      embedModel: deps.cfg.imageEmbed.model,
      imagesPerProduct: deps.cfg.imageEmbed.perProduct,
      guard,
      perPage: body.per_page,
      maxPages: body.max_pages,
      reconcile: body.reconcile,
    });
  }
  if (target === 'products') {
    return ingestCatalogue({
      ctx: qdrant,
      spec,
      catalogue: catalogue!,
      embedder: embedders.document,
      embedModel: embedders.model,
      guard,
      perPage: body.per_page,
      maxPages: body.max_pages,
      reconcile: body.reconcile,
    });
  }
  return ingestPolicies({
    ctx: qdrant,
    spec,
    pages: body.pages ?? [],
    embedder: embedders.document,
    embedModel: embedders.model,
    reconcile: body.reconcile,
    guard,
  });
}

/**
 * Policy knowledge base search: dense + sparse over envision_policies, fused with yousell rrfFuse.
 * The query embedding is a paid call inside a spend reservation; unfunded -> BM25 sparse only.
 */
export function policySearchFor(
  qdrant: QdrantContext | null,
  embedders: EnvisionEmbedders | null,
  dim: number,
  funding?: RetrievalFunding,
  embedPerM = 0.06,
) {
  return async (query: string): Promise<PolicySearchResult> => {
    if (!qdrant || !embedders) throw new Error('policy_kb_unconfigured');
    const spec = collectionSpecs(dim, 768).envision_policies;
    // Reserved for every attempt the query embedder may make (Codex C1 R1 #5).
    const cost = embedders.kind === 'deterministic' ? 0 : worstCaseForEmbed(embedPerM, query) * QUERY_BACKOFF.maxAttempts;
    // D1 (live finding 2026-11-14): a query embedding that fails for ANY reason - Voyage 429 (no
    // payment method: 3 RPM / 10K TPM), deferred Retry-After, query admission budget, network - is
    // treated exactly like unfunded: the dense leg is skipped and BM25 sparse still answers.
    const degraded: string[] = [];
    let vector: number[] | null = null;
    try {
      const v = await fundedCall(funding, cost, () => embedders.query.embed(query));
      if (v.funded) vector = v.value;
      else degraded.push('policy_dense_unavailable');
    } catch {
      degraded.push('policy_dense_unavailable');
    }
    const [dense, sparse] = await Promise.all([vector ? searchDense(qdrant, spec, vector, {}, 8) : Promise.resolve([]), searchSparse(qdrant, spec, policyQueryText(query), {}, 8)]);
    const toHit = (h: (typeof dense)[number]) => ({ id: h.id, text: h.payload.summary, score: h.score, metadata: h.payload });
    const hits: PolicyHit[] = rrfFuse(dense.map(toHit), sparse.map(toHit), { topK: 4 }).map((h) => ({
      url: String(h.metadata?.url ?? ''),
      heading: String((h.metadata?.metadata as Record<string, unknown> | undefined)?.heading ?? ''),
      text: h.text,
    }));
    return { hits, degraded };
  };
}

/**
 * After each settled call: yousell's cost circuit breaker (Redis-backed) records the cents against
 * the tenant's daily envelope and logs once when it trips; yousell's budget meter ledger records
 * the event with its G48 ceiling cost (the same tokens at the full-price ceiling) for margin reporting.
 */
export function usageRecorder(cfg: ServiceConfig, redis: RedisClient) {
  const breaker = createRedisCostCircuitBreaker(redis, () => Math.round(cfg.spend.dailyCeilingUsd * 100), (s) =>
    console.warn(`[${SERVICE_NAME}] cost envelope tripped for ${s.tenantId} on ${s.dayIso}`),
  );
  const ledger = createRedisBudgetLedger(redis, `${cfg.tenantId}:${new Date().toISOString().slice(0, 7)}`);
  return async (call: { provider: string; model: string; tokensIn: number; tokensOut: number }, costUsd: number) => {
    const ceiling = cfg.spend.unknownModelPrice;
    const ceilingUsd = (call.tokensIn * ceiling.inPerM + call.tokensOut * ceiling.outPerM) / 1_000_000;
    await Promise.all([
      breaker.record(cfg.tenantId, costUsd * 100),
      ledger.append({ provider: `${call.provider}:${call.model}`, costUsd, ceilingUsd, ts: Date.now() }),
    ]);
  };
}

export async function buildDefaultDeps(cfg: ServiceConfig = loadConfig()): Promise<ServiceDeps> {
  const guard = selectGuard(cfg.guard.scorer, { model: cfg.guard.model, threshold: cfg.guard.threshold });
  const langsmith = createLangSmithWriter(cfg.langsmith);
  const qdrant: QdrantContext | null = cfg.qdrant.url && cfg.qdrant.apiKey ? { url: cfg.qdrant.url, apiKey: cfg.qdrant.apiKey, tenantId: cfg.tenantId } : null;
  let embedders: EnvisionEmbedders | null = null;
  // One budget for every ingest-side Voyage call (text and image share the account's limits).
  // One window for ingest and customer queries; ingest leaves reservedQueryRpm for queries (D1).
  const voyagePacer = createPacer({ tpm: cfg.embed.tpm, rpm: cfg.embed.rpm, reservedQueryRpm: cfg.embed.queryReservedRpm });
  // Set once Redis exists: ingest embeddings reserve spend per attempt; no Redis -> refused.
  let ingestFunding: RetrievalFunding | undefined;
  try {
    embedders = createEnvisionEmbedders({
      production: cfg.production,
      allowDeterministic: cfg.embed.allowDeterministic,
      model: cfg.embed.model,
      dim: cfg.embed.dim,
      pacer: voyagePacer,
      funding: () => ingestFunding,
      pricePerM: cfg.spend.embedPerM,
      documentBackoff: { ...DOCUMENT_BACKOFF, maxAttempts: 1 },
      queryWaitMs: cfg.embed.queryWaitMs,
    });
  } catch (err) {
    console.warn(`[${SERVICE_NAME}] embeddings disabled: code=${errorCode(err)}`);
  }
  const catalogue = cfg.catalogue.baseUrl && cfg.catalogue.secret ? createCatalogueClient(cfg.catalogue) : undefined;
  const imageEmbedder = process.env.VOYAGE_API_KEY
    ? pacedImageEmbedder(createVoyageMultimodalEmbedder({ model: cfg.imageEmbed.model, dim: cfg.imageEmbed.dim, inputType: 'document' }), {
        pacer: voyagePacer,
        // /internal/ingest owns the bounded three-attempt retry and stage attribution.
        policy: { ...DOCUMENT_BACKOFF, maxAttempts: 1 },
        tokensPerImage: cfg.imageEmbed.tokensPerImage,
        funding: () => ingestFunding,
        pricePerM: cfg.imageEmbed.pricePerM,
      })
    : null;
  const imageQueryEmbedder = process.env.VOYAGE_API_KEY
    ? pacedImageEmbedder(createVoyageMultimodalEmbedder({ model: cfg.imageEmbed.model, dim: cfg.imageEmbed.dim, inputType: 'query' }), {
        policy: QUERY_BACKOFF,
        tokensPerImage: cfg.imageEmbed.tokensPerImage,
        pacer: voyagePacer,
        admission: { maxWaitMs: cfg.embed.queryWaitMs },
      })
    : null;
  const reranker = selectLeanReranker();
  const baseSearchDeps: SearchDeps = {
    catalogue,
    qdrant: qdrant ?? undefined,
    products: collectionSpecs(cfg.embed.dim, 768).envision_products,
    queryEmbedder: embedders?.query,
    reranker: reranker.scorer === jaccardScorer ? undefined : reranker.scorer,
    prices: { embedPerM: cfg.spend.embedPerM, rerankPerM: cfg.spend.rerankPerM },
  };

  if (!cfg.redisUrl) {
    if (cfg.production) console.warn(`[${SERVICE_NAME}] REDIS_URL missing: AI turns fail closed, plain search only`);
    // No Redis: no spend reservation is possible, so search is engine-only (no paid retrieval).
    return {
      cfg, redis: null, rate: createInMemoryRateStore(), spend: null, sessionLog: null, semaphores: null, nonces: null, graph: null, langsmith,
      searchDeps: baseSearchDeps, qdrant, embedders, checkpointerKind: 'none', guardReason: guard.reason,
      sessionIndex: null, forget: null, imageEmbedder,
    };
  }
  const redis = createRedis(cfg.redisUrl);
  bindCostStore(createRedisCostStore(redis));
  const spend = createSpendReservations(redis, { ceilingUsd: cfg.spend.dailyCeilingUsd, reservationTtlSec: cfg.spend.reservationTtlSec });
  const funding = createRetrievalFunding(spend);
  ingestFunding = funding;
  const searchDeps: SearchDeps = { ...baseSearchDeps, funding };
  const checkpointer = await createCheckpointer({
    redisUrl: cfg.redisUrl,
    production: cfg.production,
    idleTtlSec: cfg.session.idleTtlSec,
    turnLeaseMs: cfg.session.turnLeaseMs,
    checkpointTtlSec: cfg.session.checkpointTtlSec,
  });
  const specs = collectionSpecs(cfg.embed.dim, cfg.imageEmbed.dim);
  const search = (q: string, f: SearchFilters) => runSearch(searchDeps, q, f);
  const graphDeps: GraphDeps = {
    cfg,
    guard,
    spend,
    llm: (route, prompt, o) => routeRequest(route, prompt, { ...o, dataSensitivity: 'public' }),
    search,
    policySearch: policySearchFor(qdrant, embedders, cfg.embed.dim, funding, cfg.spend.embedPerM),
    onUsage: usageRecorder(cfg, redis),
    tools: {
      cartSecret: cfg.assertionSecret,
      cartTtlSec: cfg.cart.tokenTtlSec,
      reviewBy: cfg.tools.reviewBy,
      liveFacts: createLiveFactsReader({
        fetchLive: catalogue?.live ? (ids, trade) => catalogue.live!(ids, trade) : undefined,
        maxAgeSec: cfg.liveFacts.maxAgeSec,
        cacheMax: cfg.liveFacts.cacheMax,
      }),
      getProduct: qdrant ? (id) => getProduct(qdrant, specs.envision_products, id) : undefined,
    },
    imageSearch: (q) =>
      runImageSearch(
        {
          search,
          imageIndex: qdrant && imageQueryEmbedder ? { qdrant, spec: specs.envision_product_images, embedder: imageQueryEmbedder, funding } : undefined,
        },
        q,
      ),
    webResearch: createWebResearch(cfg.webResearch),
  };
  const sessionLog = createSessionLog(redis, { idleTtlSec: cfg.session.idleTtlSec, pendingTtlMs: cfg.session.turnLeaseMs });
  const semaphores = createSemaphores(redis);
  const sessionIndex = createSessionIndex(redis, {
    idleTtlSec: cfg.session.idleTtlSec,
    absoluteTtlSec: cfg.session.absoluteTtlSec,
    // A turn's checkpoints live saverTtl (whole minutes) after its last write, plus the turn itself.
    retainSec: saverTtlMinutes(cfg.session.checkpointTtlSec) * 60 + Math.ceil(cfg.session.turnLeaseMs / 1000),
  });
  return {
    cfg,
    redis,
    rate: createRedisRateStore(redis),
    spend,
    sessionLog,
    semaphores,
    sessionIndex,
    imageEmbedder,
    forget: { redis, sessionLog, semaphores, sessionIndex, saver: checkpointer.saver, langsmith, langfuse: cfg.langfuse, leaseMs: cfg.session.turnLeaseMs },
    nonces: createRedisNonceStore(redis),
    graph: buildGraph(graphDeps, fenceCheckpointer(checkpointer.saver)),
    langsmith,
    searchDeps,
    qdrant,
    embedders,
    checkpointerKind: checkpointer.kind,
    guardReason: guard.reason,
  };
}

export async function start(media: MediaDeps | null = null): Promise<void> {
  // Host logging boundary: every console line (reused yousell modules included) is sanitised and
  // exception text is replaced by allowlisted codes (src/logging.ts).
  installSafeConsole();
  const cfg = loadConfig();
  let deps: ServiceDeps;
  try {
    deps = await buildDefaultDeps(cfg);
  } catch (err) {
    // Redis/checkpointer unavailable at boot: serve /health and plain search; AI fails closed.
    console.warn(`[${SERVICE_NAME}] degraded boot: code=${errorCode(err)}`);
    deps = await buildDefaultDeps({ ...cfg, redisUrl: '' });
  }
  const ws = await deps.langsmith.resolveWorkspace().catch(() => null);
  createServer({ ...deps, media }).listen(cfg.port, () => {
    console.log(`[${SERVICE_NAME}] listening on :${cfg.port} checkpointer=${deps.checkpointerKind} langsmith_workspace=${ws ? 'resolved' : 'none'}`);
  });
}
