// Host bindings for running yousell-admin src/lib modules outside Next.js.
// Seeded from the 2026-11-14 P2 spike (S:/q/spike/opt1/src/host-bindings.ts, option 1 winner),
// which follows digital-marketing-agency/packages/ecommerce-runtime-adapters/src/host-bindings.ts:
// an explicit spec table naming each yousell source path and how this host binds it, plus the
// runtime bindings themselves.
//
// This module must not import any yousell code: bootstrap.ts runs it BEFORE the app bundle,
// because yousell's provider.ts reads the policy flag and keys at module load.
import { markProviderCallHookInstalled, noteProviderCall } from './provider-calls';
import { hostTimeouts, requestSignal } from './turn-context';
import { noteVoyageRetryAfter } from './knowledge/voyage-pacing';

export type BindingKind = 'as-is' | 'host-binding' | 'build-remap';

export interface YousellModuleBindingSpec {
  readonly sourcePath: string; // relative to the yousell-admin root
  readonly binding: BindingKind;
  readonly via?: string;
  readonly reason: string;
}

export const YOUSELL_MODULE_BINDINGS: readonly YousellModuleBindingSpec[] = [
  { sourcePath: 'src/lib/ai/multi-llm-router.ts', binding: 'as-is', reason: 'routeRequest() for route + answer nodes' },
  { sourcePath: 'src/lib/ai/provider.ts', binding: 'as-is', reason: 'transitive; paid-proprietary flag forced OFF (D2: Groq only)' },
  { sourcePath: 'src/lib/ai/routing/decide.ts', binding: 'build-remap', via: 'config/model-remap.json', reason: 'retired Groq ids remapped at bundle time; decideRouteSync() also sizes the spend reservation' },
  { sourcePath: 'src/lib/ai/cost-monitor.ts', binding: 'as-is', reason: 'trackApiUsage(); DB bound to the injected cost store' },
  { sourcePath: 'src/lib/ai/cost-monitor-internals.ts', binding: 'as-is', reason: 'monthly spend + threshold; DB bound to the injected cost store' },
  { sourcePath: 'src/lib/circuit-breaker.ts', binding: 'as-is', reason: 'per-provider breakers used by the router' },
  { sourcePath: 'src/lib/ai/safety/guard.ts', binding: 'as-is', reason: 'runGuard + patternGuardScorer; scorer chosen by config' },
  { sourcePath: 'src/lib/telemetry/langfuse-otlp.ts', binding: 'as-is', reason: 'OTLP body, URL and auth for the per-turn Langfuse trace' },
  { sourcePath: 'src/lib/telemetry/agent-telemetry.ts', binding: 'as-is', reason: 'flushFailureCode() for redacted export errors' },
  { sourcePath: 'src/lib/langfuse-client.ts', binding: 'as-is', reason: 'scoreTrace() for the guard score' },
  { sourcePath: 'src/lib/ai/rag/hybrid.ts', binding: 'as-is', reason: 'rrfFuse() for engine + semantic fusion' },
  { sourcePath: 'src/lib/ai/rag/reranker.ts', binding: 'as-is', reason: 'rerank() + selectLeanReranker()' },
  { sourcePath: 'src/lib/ai/rag/embeddings.ts', binding: 'as-is', reason: 'bm25Sparse/tokenize for the Qdrant sparse vector' },
  { sourcePath: 'src/lib/ai/rag/embedders/voyage.ts', binding: 'as-is', reason: 'voyage-3.5-lite, 1024 dims' },
  { sourcePath: 'src/lib/ai/rag/embedders/index.ts', binding: 'as-is', reason: 'selectLeanEmbedder() kind check for the production block' },
  { sourcePath: 'src/lib/composite-ai-ipaas/domain-packs/ecommerce/rag/product-evidence-store.ts', binding: 'as-is', reason: 'Qdrant collections via its options (fetchFn wrapper adds sparse + filters)' },
  { sourcePath: 'src/lib/core/guardrails/rate-limiter.ts', binding: 'as-is', reason: 'RateStore interface; Redis implementation in this service' },
  { sourcePath: 'src/lib/core/guardrails/cost-circuit-breaker.ts', binding: 'as-is', reason: 'CostCircuitBreaker interface; Redis implementation in this service' },
  { sourcePath: 'src/lib/ops/modal-budget-meter.ts', binding: 'as-is', reason: 'BudgetStore contract + checkBudget/enforceBudget over a Redis ledger' },
  { sourcePath: 'src/lib/security/prompt-injection-guardrail.ts', binding: 'as-is', reason: 'evaluatePromptInjection() sanitises OCR text and web pages (card C1)' },
  { sourcePath: 'src/lib/safety/data-classifier.ts', binding: 'as-is', reason: 'redactText() for traces and the web-research query check' },
  { sourcePath: 'packages/exsel-scope-manifest/src/scope-gate.ts', binding: 'as-is', reason: 'scopeGate() default-deny tool permission matrix (card C1)' },
  { sourcePath: 'src/lib/eval/exsel-eval.ts', binding: 'as-is', via: 'eval/run-eval.ts (dev CLI only)', reason: 'runEvalSuite() for the 50 text + 20 image eval sets' },
  { sourcePath: 'src/lib/supabase.ts', binding: 'host-binding', via: 'src/shims/supabase.ts', reason: 'cost monitor DB calls go to the injected cost store' },
  { sourcePath: 'node_modules/server-only', binding: 'host-binding', via: 'src/shims/server-only.ts', reason: 'Next-only marker package' },
  { sourcePath: '@/* tsconfig alias', binding: 'host-binding', via: 'build.mjs yousellHostBindings', reason: 'Next path alias resolved at bundle time' },
] as const;

// ---------------------------------------------------------------------------
// Environment binding
// ---------------------------------------------------------------------------

/** Secrets the service keeps; every other secret-shaped variable is dropped at boot. */
export const SECRET_ALLOWLIST: ReadonlySet<string> = new Set([
  'GROQ_API_KEY',
  'VOYAGE_API_KEY',
  'QDRANT_URL',
  'QDRANT_API_KEY',
  'REDIS_URL',
  'LANGFUSE_HOST',
  'LANGFUSE_BASE_URL',
  'LANGFUSE_PUBLIC_KEY',
  'LANGFUSE_SECRET_KEY',
  'LANGSMITH_API_KEY',
  'LANGSMITH_ENDPOINT',
  'ENVISION_ASSERTION_SECRET',
  'INTERNAL_INGEST_TOKEN',
  'T2X_CATALOGUE_URL',
  'T2X_CATALOGUE_SECRET',
  'JINA_API_KEY',
]);
const SECRET_NAME = /(KEY|SECRET|TOKEN|PASS|DSN|_URL$|_URI$|DATABASE|REDIS|SUPABASE|UPSTASH|COOKIE|WEBHOOK)/i;
const QUOTED_PASSTHROUGH = ['PORT', 'ENVISION_PORT', 'LANGSMITH_PROJECT', 'LANGSMITH_TRACING', 'LANGSMITH_WORKSPACE_ID'];

export interface HostEnvironmentReport {
  readonly droppedSecretNames: number;
  readonly keptSecretNames: readonly string[];
  readonly paidProprietaryOptIn: boolean;
}

function unquote(v: string | undefined): string | undefined {
  if (v && v.length >= 2 && (v[0] === '"' || v[0] === "'") && v[v.length - 1] === v[0]) return v.slice(1, -1);
  return v;
}

/**
 * Narrows the process environment to what the assistant needs and pins yousell's policy flags.
 * Values are never printed; only names and counts are reported.
 */
export function applyHostEnvironment(env: NodeJS.ProcessEnv = process.env): HostEnvironmentReport {
  let dropped = 0;
  for (const name of Object.keys(env)) {
    if (SECRET_ALLOWLIST.has(name)) continue;
    if (SECRET_NAME.test(name) && !name.startsWith('ENVISION_')) {
      delete env[name];
      dropped++;
    }
  }
  // `docker run --env-file` keeps the quotes that yousell's .env.local puts on values.
  for (const name of [...SECRET_ALLOWLIST, ...QUOTED_PASSTHROUGH]) {
    const v = unquote(env[name]);
    if (v !== undefined) env[name] = v;
  }
  // D2: the customer-facing assistant runs on Groq through the router; the paid-proprietary
  // path stays OFF until the founder sets it (G48 LEAN-first). Forced here, not inherited.
  delete env.EXSEL_ALLOW_PAID_PROPRIETARY_AI;
  delete env.FOUNDER_APPROVED_PAID_PROPRIETARY_AI;
  delete env.DEEPSEEK_API_KEY;
  env.NODE_ENV = env.NODE_ENV ?? 'production';
  return {
    droppedSecretNames: dropped,
    keptSecretNames: [...SECRET_ALLOWLIST].filter((n) => Boolean(env[n])),
    paidProprietaryOptIn: false,
  };
}

// ---------------------------------------------------------------------------
// Egress binding: host allowlist for every fetch (the router's failover chain included)
// ---------------------------------------------------------------------------

function hostOf(url: string | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).host;
  } catch {
    return null;
  }
}

export function allowedEgressHosts(env: NodeJS.ProcessEnv = process.env): string[] {
  const hosts = new Set<string>(['api.groq.com', 'api.voyageai.com']);
  for (const h of [
    hostOf(env.QDRANT_URL),
    hostOf(env.LANGFUSE_HOST ?? env.LANGFUSE_BASE_URL),
    hostOf(env.LANGSMITH_ENDPOINT ?? 'https://api.smith.langchain.com'),
    hostOf(env.T2X_CATALOGUE_URL),
    env.JINA_API_KEY ? 'api.jina.ai' : null,
  ]) {
    if (h) hosts.add(h);
  }
  // Agent-only web research sources (plan 12.7); the tool re-validates every hop itself.
  try {
    const sources = JSON.parse(env.ENVISION_WEB_RESEARCH_SOURCES || '[]') as Array<{ host?: unknown }>;
    if (Array.isArray(sources)) for (const s of sources) if (typeof s?.host === 'string' && s.host) hosts.add(s.host.toLowerCase());
  } catch {
    // config.ts refuses a malformed value at load; nothing is added here.
  }
  for (const extra of (env.ENVISION_EGRESS_EXTRA_HOSTS ?? '').split(',').map((s) => s.trim()).filter(Boolean)) {
    hosts.add(extra);
  }
  return [...hosts];
}

/**
 * Blocks any fetch to a host outside the allowlist. The router's LEAN failover chain
 * (cerebras, openrouter, gemini) therefore cannot leave the process; those attempts fail
 * fast and are still covered by the worst-case spend reservation.
 */
export function installEgressGuard(env: NodeJS.ProcessEnv = process.env): { allowedHosts: string[] } {
  const allowed = new Set(allowedEgressHosts(env));
  const timeouts = hostTimeouts(env);
  const realFetch = globalThis.fetch.bind(globalThis);
  globalThis.fetch = (async (input: Parameters<typeof fetch>[0], init?: RequestInit) => {
    const url = new URL(typeof input === 'string' ? input : input instanceof URL ? input.href : input.url);
    if (!allowed.has(url.host)) throw new Error(`egress_blocked:${url.host}`);
    noteProviderCall(); // per-model-call request count for spend settlement (provider-calls.ts)
    // The current turn's abort signal (lease lost / deadline) and a per-host timeout (Voyage has
    // none of its own) ride on every request (turn-context.ts).
    const own = init?.signal ?? (input instanceof Request ? input.signal : undefined);
    const signal = requestSignal(url.host, own, timeouts);
    const res = await realFetch(input, signal ? { ...init, signal } : init);
    // yousell voyage.ts never exposes its response; its Retry-After feeds the service's backoff.
    if (res.status === 429 && url.host === 'api.voyageai.com') noteVoyageRetryAfter(res.headers.get('retry-after'));
    return res;
  }) as typeof fetch;
  markProviderCallHookInstalled();
  return { allowedHosts: [...allowed] };
}
