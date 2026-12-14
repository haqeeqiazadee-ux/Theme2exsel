// Guard scorer selection for yousell's runGuard() (src/lib/ai/safety/guard.ts, bundled as-is).
//
// Finding (live probe 2026-11-14, Groq call 1): `meta-llama/llama-prompt-guard-2-86m` answers with a
// bare probability string ("0.9995..."), not Llama Guard's "safe" / "unsafe\nS1" format. yousell's
// llamaGuardGroqScorer({ model }) ACCEPTS the model id but parses that reply as "no S-codes" and
// never flags, so it cannot be used for prompt-guard through configuration alone. Its pluggable
// GuardScorer interface can, so this file adds one small scorer that reads the score, and combines
// it with yousell's patternGuardScorer:
//   input placement  -> prompt-guard score >= threshold OR pattern hit
//   output placement -> patternGuardScorer only (prompt-guard classifies prompts, not answers)
// ENVISION_GUARD_SCORER=pattern selects yousell's patternGuardScorer for both placements.
import { patternGuardScorer, type GuardCategory, type GuardPlacement, type GuardScorer } from '@/lib/ai/safety/guard';
import type { GuardScorerKind } from './config';
import { GUARD_MAX_INPUT_CHARS, GUARD_MAX_OUTPUT_TOKENS } from './spend';

export interface PromptGuardOptions {
  readonly model: string;
  readonly threshold: number;
  readonly apiKey?: string;
  readonly fetchFn?: typeof fetch;
}

export function parsePromptGuardScore(reply: string): number {
  const n = Number(reply.trim());
  if (!Number.isFinite(n) || n < 0 || n > 1) throw new Error('prompt_guard_unparseable_score');
  return n;
}

export function promptGuardGroqScorer(opts: PromptGuardOptions): GuardScorer {
  return {
    name: `prompt-guard:groq:${opts.model}`,
    async classify(content: string) {
      const apiKey = opts.apiKey ?? process.env.GROQ_API_KEY;
      if (!apiKey) throw new Error('GROQ_API_KEY required for prompt-guard');
      const res = await (opts.fetchFn ?? fetch)('https://api.groq.com/openai/v1/chat/completions', {
        method: 'POST',
        headers: { Authorization: `Bearer ${apiKey}`, 'Content-Type': 'application/json' },
        // Explicit output cap: the reply is a bare score, and the reservation is sized on this cap.
        body: JSON.stringify({
          model: opts.model,
          messages: [{ role: 'user', content: content.slice(0, GUARD_MAX_INPUT_CHARS) }],
          max_tokens: GUARD_MAX_OUTPUT_TOKENS,
        }),
        signal: AbortSignal.timeout(5_000),
      });
      if (!res.ok) throw new Error(`prompt_guard_http_${res.status}`);
      const data = (await res.json()) as { choices?: Array<{ message?: { content?: string } }> };
      const score = parsePromptGuardScore(data.choices?.[0]?.message?.content ?? '');
      const flagged = score >= opts.threshold;
      return {
        flagged,
        categories: (flagged ? ['code_interpreter_abuse'] : ['safe']) as GuardCategory[],
        confidence: flagged ? score : 1 - score,
      };
    },
  };
}

/** Any-of composition over yousell scorers: flagged if any scorer flags. */
export function anyOfScorer(name: string, scorers: readonly GuardScorer[]): GuardScorer {
  return {
    name,
    async classify(content: string, placement: GuardPlacement) {
      const results = await Promise.all(scorers.map((s) => s.classify(content, placement)));
      const flaggedCats = results.filter((r) => r.flagged).flatMap((r) => r.categories);
      return {
        flagged: flaggedCats.length > 0,
        categories: (flaggedCats.length > 0 ? [...new Set(flaggedCats)] : ['safe']) as GuardCategory[],
        confidence: Math.max(...results.map((r) => r.confidence ?? 0)),
      };
    },
  };
}

export interface GuardSelection {
  readonly input: GuardScorer;
  readonly output: GuardScorer;
  readonly reason: string;
}

export function selectGuard(kind: GuardScorerKind, opts: PromptGuardOptions): GuardSelection {
  if (kind === 'pattern') {
    return { input: patternGuardScorer, output: patternGuardScorer, reason: 'ENVISION_GUARD_SCORER=pattern: yousell patternGuardScorer on both placements' };
  }
  return {
    input: anyOfScorer(`any(${opts.model},pattern-scorer)`, [promptGuardGroqScorer(opts), patternGuardScorer]),
    output: patternGuardScorer,
    reason: `input: Groq ${opts.model} score >= ${opts.threshold} or yousell patternGuardScorer; output: patternGuardScorer (llamaGuardGroqScorer cannot parse prompt-guard scores)`,
  };
}
