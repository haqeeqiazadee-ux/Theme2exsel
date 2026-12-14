// Worst-case spend sizing for the Redis reservation (plan 13.2). The chain of providers a call may
// touch comes from yousell's OWN routing decision (decideRouteSync - the same function
// routeRequest() delegates to) and its retry counts from DEFAULT_ROUTES, so every failover the
// router can take is inside the reservation. Unknown models are priced at the G48 ceiling.
//
// Execution layers inside ONE router attempt (Codex R1 finding 7):
//  - the AI SDK's generateText() retries a retryable error AI_SDK_DEFAULT_RETRIES (2) more times.
//    yousell's router passes no `maxRetries`, RouteRequestOptions has no field for it, and ai@6 has
//    no global override (dist: `maxRetries = 2` default only). Setting it to 0 would need a yousell
//    source edit, so every router attempt is sized as (1 + 2) HTTP requests instead;
//  - every request carries an explicit output cap (router: options.maxTokens -> maxOutputTokens;
//    prompt guard: max_tokens = GUARD_MAX_OUTPUT_TOKENS in the request body).
//
// TOKEN UPPER BOUND (documented): tokens <= UTF-8 bytes + TEMPLATE_OVERHEAD_TOKENS.
//  The chain's models use byte-level BPE (gpt-oss: o200k_harmony; Llama-family fallbacks:
//  tiktoken-style BPE) or SentencePiece with byte fallback (prompt-guard-2, mDeBERTa). In both,
//  every token covers at least one byte of input, so the token count cannot exceed the byte count.
//  The chat template (role markers, system/user wrappers, harmony headers) adds a bounded number of
//  special tokens, covered by TEMPLATE_OVERHEAD_TOKENS. No tokenizer is in the dependency tree, and
//  one would give the typical count rather than a bound, so the byte bound is used. It over-books
//  ASCII text by about 4x; at Groq prices that is fractions of a cent per call.
import { DEFAULT_ROUTES, type TaskRoute } from '@/lib/ai/multi-llm-router';
import { decideRouteSync, legacyRouteToTask } from '@/lib/ai/routing/decide';
import { priceFor, type ServiceConfig } from './config';

export const AI_SDK_DEFAULT_RETRIES = 2;
export const TEMPLATE_OVERHEAD_TOKENS = 64;
export const GUARD_MAX_OUTPUT_TOKENS = 16;
export const GUARD_MAX_INPUT_CHARS = 4000;

/** Upper bound on the tokens of `texts` (see TOKEN UPPER BOUND above). */
export function tokenUpperBound(...texts: string[]): number {
  return texts.reduce((n, t) => n + Buffer.byteLength(t ?? '', 'utf8'), 0) + TEMPLATE_OVERHEAD_TOKENS;
}

export interface ChainStep {
  readonly provider: string;
  readonly model: string;
}

export function routeChain(route: TaskRoute): ChainStep[] {
  const d = decideRouteSync({ task: legacyRouteToTask(route), dataSensitivity: 'public' });
  return [d.primary, ...d.fallbacks].map((a) => ({ provider: a.provider, model: a.model }));
}

export interface WorstCase {
  readonly usd: number;
  /** Router attempts (provider x retry); each may hide AI_SDK_DEFAULT_RETRIES more requests. */
  readonly attempts: number;
  /** HTTP requests the reservation covers: attempts x (1 + SDK retries). */
  readonly requests: number;
  readonly chain: readonly ChainStep[];
}

export function worstCaseForRoute(cfg: ServiceConfig, route: TaskRoute, system: string, prompt: string, maxOutputTokens: number): WorstCase {
  const chain = routeChain(route);
  const perProviderAttempts = DEFAULT_ROUTES[route].retries + 1;
  const requestsPerAttempt = 1 + AI_SDK_DEFAULT_RETRIES;
  const inTokens = tokenUpperBound(system, prompt);
  let usd = 0;
  for (const step of chain) {
    const p = priceFor(cfg, step.model);
    usd += perProviderAttempts * requestsPerAttempt * ((inTokens * p.inPerM + maxOutputTokens * p.outPerM) / 1_000_000);
  }
  const attempts = perProviderAttempts * chain.length;
  return { usd, attempts, requests: attempts * requestsPerAttempt, chain };
}

/** Prompt-guard calls: one direct request per guarded input (no SDK, no retries), output capped. */
export function worstCaseForGuard(cfg: ServiceConfig, content: string): number {
  if (cfg.guard.scorer !== 'prompt-guard') return 0;
  const p = priceFor(cfg, cfg.guard.model);
  return (tokenUpperBound(content.slice(0, GUARD_MAX_INPUT_CHARS)) * p.inPerM + GUARD_MAX_OUTPUT_TOKENS * p.outPerM) / 1_000_000;
}

/** Paid retrieval: a query embedding (Voyage), input tokens only. */
export function worstCaseForEmbed(embedPerM: number, text: string): number {
  return (tokenUpperBound(text) * embedPerM) / 1_000_000;
}

/** Paid retrieval: a remote rerank pass. Cross-encoders read (query + doc) per candidate. */
export function worstCaseForRerank(rerankPerM: number, query: string, docs: readonly string[]): number {
  const tokens = docs.reduce((n, d) => n + tokenUpperBound(query, d), 0);
  return (tokens * rerankPerM) / 1_000_000;
}
