// Sanitised logging at the host boundary (Codex R1 finding 11).
//
// yousell's router logs provider failures straight to console (multi-llm-router.ts:435,
// `console.warn('[Multi-LLM Router] <provider>/<model> attempt N failed:', lastError.message)`) and
// exposes no logger injection, so the service wraps console itself instead of editing it:
//  - the FIRST argument (the log line's own prefix / template) is kept, after secret scrubbing and
//    yousell's redaction (src/tracing/redact.ts -> data-classifier redactText);
//  - every further string argument and every Error is replaced by an ALLOWLISTED code
//    (e.g. `http_401`, `timeout`, `network`); raw exception text never reaches the log;
//  - numbers and booleans pass through; any other object becomes `[object]`.
// The service's own log lines pass codes, never exception messages.
import { redactForTrace } from './tracing/redact';

export const LOG_ERROR_CODES = [
  'timeout',
  'aborted',
  'network',
  'egress_blocked',
  'circuit_open',
  'rate_limited',
  'store_unavailable',
  'unauthorised',
  'invalid_config',
  'checkpoint_missing',
  'lease_lost',
  'turn_deadline',
  'type_error',
  'range_error',
  'validation',
  'graph_error',
  'error',
] as const;
export type LogErrorCode = (typeof LOG_ERROR_CODES)[number] | `http_${number}` | `guard_http_${number}`;

/** Maps an error or message to an allowlisted code. Never returns any of the input text. */
export function errorCode(err: unknown): LogErrorCode {
  const name = err instanceof Error ? err.name : '';
  const code = err && typeof err === 'object' ? String((err as { code?: unknown }).code ?? '') : '';
  const msg = err instanceof Error ? err.message : typeof err === 'string' ? err : '';
  if (name === 'StoreUnavailableError' || code === 'store_unavailable') return 'store_unavailable';
  if (name === 'CircuitOpenError' || /circuit/i.test(msg)) return 'circuit_open';
  if (/egress_blocked/.test(msg)) return 'egress_blocked';
  // E1: the guard model's own HTTP failures are named as such (prompt_guard_http_<n>).
  const guard = /prompt_guard_http_([45]\d{2})/.exec(msg);
  if (guard) return `guard_http_${Number(guard[1])}`;
  if (name === 'TimeoutError' || /time(d)?\s?out|ETIMEDOUT/i.test(msg)) return 'timeout';
  if (name === 'AbortError' || /aborted/i.test(msg)) return 'aborted';
  if (/ECONNREFUSED|ENOTFOUND|ECONNRESET|EAI_AGAIN|fetch failed|socket/i.test(msg) || /^E[A-Z]+$/.test(code)) return 'network';
  const status = msg.match(/\b([45]\d{2})\b/);
  if (status) {
    const n = Number(status[1]);
    if (n === 429) return 'rate_limited';
    return `http_${n}`;
  }
  if (/config/i.test(msg) || /config/i.test(code)) return 'invalid_config';
  if (/unauthori[sz]ed|forbidden|api key/i.test(msg)) return 'unauthorised';
  if (name === 'ZodError') return 'validation';
  if (name === 'GraphRecursionError' || name === 'InvalidUpdateError' || name === 'EmptyChannelError' || /^Graph/.test(name)) return 'graph_error';
  if (name === 'TypeError') return 'type_error';
  if (name === 'RangeError') return 'range_error';
  return 'error';
}

const SECRET_PATTERNS: readonly RegExp[] = [
  /\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}/gi,
  /\b(?:gsk|sk|pk|pa|lsv2|sk-lf|pk-lf|xai|jina)[-_][A-Za-z0-9_-]{8,}/gi,
  /\b[a-z][a-z0-9+.-]*:\/\/[^\s:/@]*:[^\s@/]+@/gi, // user:password@ in connection strings
  /([?&](?:key|token|secret|signature|sig|apikey|api_key|password)=)[^&\s]+/gi,
  /\b[A-Fa-f0-9]{40,}\b/g, // long hex (HMACs, raw keys)
];

/** Removes credential-shaped substrings, then applies yousell's redaction (PII). */
export function sanitiseLogText(text: string): string {
  let out = text;
  for (const re of SECRET_PATTERNS) out = out.replace(re, (m, p1?: string) => (typeof p1 === 'string' && m.startsWith(p1) ? `${p1}[REDACTED]` : '[REDACTED]'));
  return redactForTrace(out);
}

const ALLOWED = new Set<string>(LOG_ERROR_CODES);
const isAllowedCode = (s: string) => ALLOWED.has(s) || /^(guard_)?http_[45]\d{2}$/.test(s);

/** A code the service already chose (`lease_lost` or `code=lease_lost`) passes through unchanged. */
function allowlistedCode(arg: string): string | null {
  const c = arg.startsWith('code=') ? arg.slice(5) : arg;
  return isAllowedCode(c) ? `code=${c}` : null;
}

function sanitiseArg(arg: unknown, index: number): unknown {
  if (arg instanceof Error) return `code=${errorCode(arg)}`;
  if (typeof arg === 'string') return index === 0 ? sanitiseLogText(arg) : (allowlistedCode(arg) ?? `code=${errorCode(arg)}`);
  if (typeof arg === 'number' || typeof arg === 'boolean' || arg === null || arg === undefined) return arg;
  return '[object]';
}

export function sanitiseLogArgs(args: readonly unknown[]): unknown[] {
  return args.map(sanitiseArg);
}

type ConsoleLike = Pick<Console, 'log' | 'info' | 'warn' | 'error' | 'debug'>;
const INSTALLED = Symbol.for('envision-assistant.safe-console');

/** Wraps console.log/info/warn/error/debug once. Returns the target for tests. */
export function installSafeConsole(target: ConsoleLike = console): ConsoleLike {
  const t = target as ConsoleLike & { [INSTALLED]?: boolean };
  if (t[INSTALLED]) return target;
  for (const level of ['log', 'info', 'warn', 'error', 'debug'] as const) {
    const original = target[level].bind(target);
    target[level] = (...args: unknown[]) => original(...sanitiseLogArgs(args));
  }
  t[INSTALLED] = true;
  return target;
}
