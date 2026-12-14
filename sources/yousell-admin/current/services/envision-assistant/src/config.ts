import { assertRetentionInvariant, minCheckpointTtlSec } from './redis/checkpointer';

// Service configuration. Every knob is env-driven so Railway variables change behaviour without a
// rebuild; model ids for the router itself are fixed at build time by config/model-remap.json.
// Secrets are read here but NEVER logged: describeConfig() reports presence only.

export type GuardScorerKind = 'prompt-guard' | 'pattern';

export interface ModelPrice {
  /** USD per 1M input tokens */
  readonly inPerM: number;
  /** USD per 1M output tokens */
  readonly outPerM: number;
}

export interface ServiceConfig {
  readonly media: { readonly enabled: boolean; readonly model: string; readonly perMinute: number; readonly perHour: number };
  readonly production: boolean;
  readonly port: number;
  readonly tenantId: string;
  readonly redisUrl: string;
  readonly assertionSecret: string;
  readonly ingestToken: string;
  readonly catalogue: { readonly baseUrl: string; readonly secret: string; readonly timeoutMs: number; readonly ingestTimeoutMs: number };
  readonly qdrant: { readonly url: string; readonly apiKey: string };
  readonly models: { readonly chat: string; readonly router: string };
  readonly maxOutputTokens: { readonly chat: number; readonly router: number };
  readonly maxInputTokens: number;
  readonly guard: { readonly scorer: GuardScorerKind; readonly model: string; readonly threshold: number };
  readonly spend: {
    readonly dailyCeilingUsd: number;
    readonly reservationTtlSec: number;
    readonly prices: Readonly<Record<string, ModelPrice>>;
    readonly unknownModelPrice: ModelPrice;
    /** USD per 1M input tokens for a query embedding (Voyage voyage-3.5-lite list price is 0.02). */
    readonly embedPerM: number;
    /** USD per 1M (query + document) tokens for a remote rerank pass (Jina / Cloudflare BGE). */
    readonly rerankPerM: number;
  };
  readonly rate: { readonly ipPerMinute: number; readonly sessionPerHour: number };
  /** tpm / rpm: the Voyage budgets ingest paces itself by (live finding: default limits ~3 RPM, 10K TPM). */
  readonly embed: {
    readonly model: string;
    readonly dim: number;
    readonly allowDeterministic: boolean;
    readonly tpm: number;
    readonly rpm: number;
    /** Longest a customer query embedding may wait for the shared Voyage window (ms). */
    readonly queryWaitMs: number;
    /** Requests per minute the ingest lane leaves for customer queries. */
    readonly queryReservedRpm: number;
  };
  readonly session: { readonly idleTtlSec: number; readonly absoluteTtlSec: number; readonly turnsPerSession: number; readonly turnLeaseMs: number; readonly turnDeadlineMs: number; readonly checkpointTtlSec: number };
  readonly langsmith: {
    readonly tracing: boolean;
    readonly apiKey: string;
    readonly endpoint: string;
    readonly project: string;
    readonly workspaceId: string;
  };
  readonly langfuse: { readonly host: string; readonly publicKey: string; readonly secretKey: string };
  /** Live facts (plan 12.5): values older than maxAgeSec are refetched, never shown. */
  readonly liveFacts: { readonly maxAgeSec: number; readonly cacheMax: number };
  /** Cart confirmation tokens (plan 12.1, card C2 format): lifetime in seconds (at most 600). */
  readonly cart: { readonly tokenTtlSec: number };
  /** P1 image index: voyage-multimodal-3 (1024 dims) for envision_product_images. */
  readonly imageEmbed: {
    readonly model: string;
    readonly dim: number;
    /** Conservative Voyage tokens per image, for pacing and spend (Voyage counts ~560 px per token). */
    readonly tokensPerImage: number;
    readonly pricePerM: number;
    readonly perProduct: number;
  };
  /** Agent-only web research (plan 12.7): empty sources = tool disabled. */
  readonly webResearch: { readonly sources: readonly WebResearchSource[]; readonly maxBytes: number; readonly timeoutMs: number };
  /** Tool permission manifest (exsel-scope-manifest): after this date only read tools pass. */
  readonly tools: { readonly reviewBy: string };
  /** Policy answers: minimum words of the verified quotation that must support an answer (E1 R1). */
  readonly policy: { readonly minQuoteWords: number };
  /** Ingest lease (one ingest per tenant and collection at a time, BACKLOG item 3). */
  readonly ingest: { readonly leaseMs: number };
}

/** One allow-listed web research source: the host and an https URL template with a {q} slot. */
export interface WebResearchSource {
  readonly host: string;
  readonly urlTemplate: string;
}

/** ENVISION_WEB_RESEARCH_SOURCES: JSON [{host, url_template}], https only, template host == host. */
export function parseWebResearchSources(raw: string | undefined): WebResearchSource[] {
  if (!raw || !raw.trim()) return [];
  const list = JSON.parse(raw) as unknown;
  if (!Array.isArray(list)) throw new Error('config: ENVISION_WEB_RESEARCH_SOURCES must be a JSON array');
  return list.map((e) => {
    const o = (e ?? {}) as Record<string, unknown>;
    const host = String(o.host ?? '').trim().toLowerCase();
    const urlTemplate = String(o.url_template ?? '').trim();
    let u: URL;
    try {
      u = new URL(urlTemplate.replace('{q}', 'x'));
    } catch {
      throw new Error('config: ENVISION_WEB_RESEARCH_SOURCES url_template is not a URL');
    }
    if (u.protocol !== 'https:' || u.hostname.toLowerCase() !== host || !urlTemplate.includes('{q}')) {
      throw new Error('config: ENVISION_WEB_RESEARCH_SOURCES entries need https, a matching host and a {q} slot');
    }
    return { host, urlTemplate };
  });
}

type Env = Readonly<Record<string, string | undefined>>;

function num(env: Env, name: string, dflt: number): number {
  const raw = env[name];
  if (raw === undefined || raw === '') return dflt;
  const n = Number(raw);
  if (!Number.isFinite(n)) throw new Error(`config: ${name} must be a number`);
  return n;
}

function str(env: Env, name: string, dflt = ''): string {
  return (env[name] ?? dflt).trim();
}

/** LANGSMITH_TRACING is read case-insensitively ("true", "TRUE", "True", "1"). */
export function isTruthyFlag(raw: string | undefined): boolean {
  return ['true', '1', 'yes', 'on'].includes((raw ?? '').trim().toLowerCase());
}

// Groq list prices (USD / 1M tokens) at the time of writing; they only size the worst-case
// reservation, so they err high. Unknown models are priced at the G48 full-price ceiling.
const DEFAULT_PRICES: Record<string, ModelPrice> = {
  'openai/gpt-oss-120b': { inPerM: 0.15, outPerM: 0.75 },
  'openai/gpt-oss-20b': { inPerM: 0.1, outPerM: 0.5 },
  'meta-llama/llama-prompt-guard-2-86m': { inPerM: 0.04, outPerM: 0.04 },
};
const CEILING_PRICE: ModelPrice = { inPerM: 3, outPerM: 15 };

function prices(env: Env): Record<string, ModelPrice> {
  const raw = env.ENVISION_MODEL_PRICES_JSON;
  if (!raw) return DEFAULT_PRICES;
  const parsed = JSON.parse(raw) as Record<string, ModelPrice>;
  return { ...DEFAULT_PRICES, ...parsed };
}

export function loadConfig(env: Env = process.env): ServiceConfig {
  const production = str(env, 'NODE_ENV') === 'production';
  const guardScorer = str(env, 'ENVISION_GUARD_SCORER', 'prompt-guard');
  if (guardScorer !== 'prompt-guard' && guardScorer !== 'pattern') {
    throw new Error('config: ENVISION_GUARD_SCORER must be prompt-guard or pattern');
  }
  const turnLeaseMs = num(env, 'ENVISION_TURN_LEASE_MS', 120_000);
  const turnDeadlineMs = num(env, 'ENVISION_TURN_DEADLINE_MS', Math.floor(turnLeaseMs * 0.75));
  if (!(turnDeadlineMs > 0 && turnDeadlineMs < turnLeaseMs)) {
    throw new Error('config: ENVISION_TURN_DEADLINE_MS must be > 0 and below ENVISION_TURN_LEASE_MS');
  }
  const idleTtlSec = num(env, 'ENVISION_SESSION_IDLE_SEC', 1800);
  // Checkpoints outlive the committed pointer (redis/checkpointer.ts retention invariant).
  const checkpointTtlSec = num(env, 'ENVISION_CHECKPOINT_TTL_SEC', minCheckpointTtlSec(idleTtlSec, turnLeaseMs));
  assertRetentionInvariant({ idleTtlSec, turnLeaseMs, checkpointTtlSec });
  return {
    media: {
      enabled: str(env, 'ENVISION_MEDIA_ENABLED', 'true').toLowerCase() !== 'false',
      model: str(env, 'ENVISION_MEDIA_STT_MODEL', 'whisper-large-v3-turbo'),
      perMinute: num(env, 'ENVISION_MEDIA_PER_MIN', 6),
      perHour: num(env, 'ENVISION_MEDIA_PER_HOUR', 30),
    },
    production,
    port: num(env, 'ENVISION_PORT', num(env, 'PORT', 8787)),
    tenantId: str(env, 'ENVISION_TENANT_ID', 'envision-connect'),
    redisUrl: str(env, 'REDIS_URL'),
    assertionSecret: str(env, 'ENVISION_ASSERTION_SECRET'),
    ingestToken: str(env, 'INTERNAL_INGEST_TOKEN'),
    catalogue: {
      baseUrl: catalogueOrigin(str(env, 'T2X_CATALOGUE_URL')),
      secret: str(env, 'T2X_CATALOGUE_SECRET'),
      timeoutMs: num(env, 'T2X_CATALOGUE_TIMEOUT_MS', 4000),
      ingestTimeoutMs: num(env, 'T2X_CATALOGUE_INGEST_TIMEOUT_MS', 20_000),
    },
    qdrant: { url: str(env, 'QDRANT_URL'), apiKey: str(env, 'QDRANT_API_KEY') },
    models: {
      chat: str(env, 'ENVISION_CHAT_MODEL', 'openai/gpt-oss-120b'),
      router: str(env, 'ENVISION_ROUTER_MODEL', 'openai/gpt-oss-20b'),
    },
    maxOutputTokens: { chat: num(env, 'ENVISION_CHAT_MAX_OUTPUT', 800), router: num(env, 'ENVISION_ROUTER_MAX_OUTPUT', 400) },
    maxInputTokens: num(env, 'ENVISION_MAX_INPUT_TOKENS', 8000),
    guard: {
      scorer: guardScorer,
      model: str(env, 'ENVISION_GUARD_MODEL', 'meta-llama/llama-prompt-guard-2-86m'),
      threshold: num(env, 'ENVISION_GUARD_THRESHOLD', 0.5),
    },
    spend: {
      dailyCeilingUsd: num(env, 'ENVISION_DAILY_CEILING_USD', 19),
      reservationTtlSec: num(env, 'ENVISION_RESERVATION_TTL_SEC', 300),
      prices: prices(env),
      unknownModelPrice: CEILING_PRICE,
      // Retrieval prices only size reservations; they err high (Voyage list x3, Jina v2 list x2.5).
      embedPerM: num(env, 'ENVISION_EMBED_PRICE_PER_M', 0.06),
      rerankPerM: num(env, 'ENVISION_RERANK_PRICE_PER_M', 0.05),
    },
    rate: { ipPerMinute: num(env, 'ENVISION_RATE_IP_PER_MIN', 30), sessionPerHour: num(env, 'ENVISION_RATE_SESSION_PER_HOUR', 60) },
    embed: {
      model: str(env, 'ENVISION_EMBED_MODEL', 'voyage-3.5-lite'),
      dim: num(env, 'ENVISION_EMBED_DIM', 1024),
      allowDeterministic: isTruthyFlag(env.ENVISION_ALLOW_DETERMINISTIC_EMBEDDER),
      tpm: num(env, 'ENVISION_EMBED_TPM', 9000),
      rpm: num(env, 'ENVISION_EMBED_RPM', 3),
      queryWaitMs: num(env, 'ENVISION_QUERY_EMBED_WAIT_MS', 1500),
      queryReservedRpm: num(env, 'ENVISION_QUERY_RESERVED_RPM', 1),
    },
    session: {
      idleTtlSec,
      absoluteTtlSec: num(env, 'ENVISION_SESSION_ABSOLUTE_SEC', 86400),
      turnsPerSession: num(env, 'ENVISION_TURNS_PER_SESSION', 40),
      // Session lease held for one whole turn (graph + log append); covers the router's timeouts.
      turnLeaseMs,
      // Hard turn deadline, always below the lease TTL (a turn can never outlive its lease).
      turnDeadlineMs,
      checkpointTtlSec,
    },
    langsmith: {
      tracing: isTruthyFlag(env.LANGSMITH_TRACING),
      apiKey: str(env, 'LANGSMITH_API_KEY'),
      endpoint: str(env, 'LANGSMITH_ENDPOINT', 'https://api.smith.langchain.com').replace(/\/$/, ''),
      project: str(env, 'LANGSMITH_PROJECT', 'exsel-stateful-commerce-workflow-os'),
      workspaceId: str(env, 'LANGSMITH_WORKSPACE_ID'),
    },
    langfuse: {
      host: str(env, 'LANGFUSE_HOST', str(env, 'LANGFUSE_BASE_URL')),
      publicKey: str(env, 'LANGFUSE_PUBLIC_KEY'),
      secretKey: str(env, 'LANGFUSE_SECRET_KEY'),
    },
    liveFacts: { maxAgeSec: num(env, 'ENVISION_LIVE_MAX_AGE_SEC', 300), cacheMax: num(env, 'ENVISION_LIVE_CACHE_MAX', 2000) },
    cart: { tokenTtlSec: cartTtl(env) },
    imageEmbed: {
      model: str(env, 'ENVISION_IMAGE_EMBED_MODEL', 'voyage-multimodal-3'),
      dim: num(env, 'ENVISION_IMAGE_DIM', 1024),
      // 1500 tokens covers a ~0.8 MP product image (Voyage: one token per ~560 pixels).
      tokensPerImage: num(env, 'ENVISION_IMAGE_TOKENS_PER_IMAGE', 1500),
      // voyage-multimodal-3 list price is 0.12 USD / 1M tokens; sized high like the text prices.
      pricePerM: num(env, 'ENVISION_IMAGE_EMBED_PRICE_PER_M', 0.36),
      perProduct: num(env, 'ENVISION_IMAGES_PER_PRODUCT', 1),
    },
    webResearch: {
      sources: parseWebResearchSources(env.ENVISION_WEB_RESEARCH_SOURCES),
      maxBytes: num(env, 'ENVISION_WEB_RESEARCH_MAX_BYTES', 2 * 1024 * 1024),
      timeoutMs: num(env, 'ENVISION_WEB_RESEARCH_TIMEOUT_MS', 10_000),
    },
    tools: { reviewBy: str(env, 'ENVISION_TOOL_REVIEW_BY', '2027-05-14') },
    ingest: { leaseMs: num(env, 'ENVISION_INGEST_LEASE_MS', 120_000) },
    policy: { minQuoteWords: num(env, 'ENVISION_POLICY_MIN_QUOTE_WORDS', 3) },
  };
}

/**
 * T2X_CATALOGUE_URL is the store ORIGIN (e.g. https://envision-connect.com): the client appends
 * /wp-json/t2x-catalogue/v1/... itself. A value with /wp-json in it made every call 404 (live
 * finding 2026-11-14), so it is refused at boot.
 */
export function catalogueOrigin(raw: string): string {
  if (!raw) return '';
  if (/\/wp-json\b/i.test(raw)) throw new Error('config: T2X_CATALOGUE_URL must be the store origin (no /wp-json path)');
  let u: URL;
  try {
    u = new URL(raw);
  } catch {
    throw new Error('config: T2X_CATALOGUE_URL is not a URL');
  }
  if (u.protocol !== 'https:' && u.protocol !== 'http:') throw new Error('config: T2X_CATALOGUE_URL must be http(s)');
  return raw.replace(/\/+$/, '');
}

/** Plan 12.1: a cart confirmation lives at most 10 minutes (C2 refuses exp > now + 600). */
function cartTtl(env: Env): number {
  const ttl = num(env, 'ENVISION_CART_TOKEN_TTL_SEC', 600);
  if (!(ttl > 0 && ttl <= 600)) throw new Error('config: ENVISION_CART_TOKEN_TTL_SEC must be 1-600');
  return ttl;
}

export function priceFor(cfg: ServiceConfig, model: string): ModelPrice {
  return cfg.spend.prices[model] ?? cfg.spend.unknownModelPrice;
}

/** Presence-only description for logs and /health. Never includes a secret value. */
export function describeConfig(cfg: ServiceConfig): Record<string, unknown> {
  return {
    production: cfg.production,
    tenant: cfg.tenantId,
    redis: Boolean(cfg.redisUrl),
    qdrant: Boolean(cfg.qdrant.url && cfg.qdrant.apiKey),
    catalogue: Boolean(cfg.catalogue.baseUrl && cfg.catalogue.secret),
    catalogue_timeout_ms: cfg.catalogue.timeoutMs,
    catalogue_ingest_timeout_ms: cfg.catalogue.ingestTimeoutMs,
    assertion_secret: Boolean(cfg.assertionSecret),
    ingest_token: Boolean(cfg.ingestToken),
    models: cfg.models,
    guard: { scorer: cfg.guard.scorer, model: cfg.guard.model },
    embed: { model: cfg.embed.model, dim: cfg.embed.dim, tpm: cfg.embed.tpm, rpm: cfg.embed.rpm, query_wait_ms: cfg.embed.queryWaitMs, query_reserved_rpm: cfg.embed.queryReservedRpm },
    langsmith: { tracing: cfg.langsmith.tracing, key: Boolean(cfg.langsmith.apiKey), workspace: Boolean(cfg.langsmith.workspaceId) },
    langfuse: Boolean(cfg.langfuse.host && cfg.langfuse.publicKey && cfg.langfuse.secretKey),
    daily_ceiling_usd: cfg.spend.dailyCeilingUsd,
    image_embed: cfg.imageEmbed,
    web_research_sources: cfg.webResearch.sources.map((s) => s.host),
    tools_review_by: cfg.tools.reviewBy,
    session_ttl_sec: { idle: cfg.session.idleTtlSec, absolute: cfg.session.absoluteTtlSec },
  };
}
