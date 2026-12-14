// NEW thin CLI for the nightly refresh (card C1 section 6; railway.ingest.toml, 02:30 UTC). It runs
// the EXISTING ingestion by calling the assistant's own POST /internal/ingest (Bearer
// INTERNAL_INGEST_TOKEN) once per target, in order, and prints one JSON receipt line per target.
// The assistant serialises each collection with its Redis ingest lease, so a run that overlaps a
// manual ingest gets 409 ingest_busy instead of corrupting the generation reconciliation.
// Env (names only; values live in Railway):
//   INGEST_BASE_URL           the assistant's PRIVATE base URL, e.g. http://assistant.railway.internal:8787
//                             (ENVISION_INGEST_URL is accepted as an alias). Only *.railway.internal or
//                             localhost hosts are accepted unless the CLI is run with --allow-public
//                             (Codex C1 R1 #15): a paced full run takes hours and must not cross a
//                             public proxy, and the bearer token must not leave the private network
//   INTERNAL_INGEST_TOKEN     shared with the assistant
//   ENVISION_INGEST_TARGETS   comma list, default "products" (images: opt in; see railway.ingest.toml)
//   ENVISION_INGEST_TIMEOUT_MS  per target, default 6 h
// Exit 0 when every target answered 2xx, 1 otherwise. The token is never printed.

import { request as httpRequest, type ClientRequest, type IncomingMessage, type RequestOptions } from 'node:http';
import { request as httpsRequest } from 'node:https';

export interface CliResult {
  readonly target: string;
  readonly status: number;
  readonly ok: boolean;
  readonly body: Record<string, unknown>;
}

const TARGETS = new Set(['products', 'policies', 'images']);

type RequestFn = (options: RequestOptions, callback: (response: IncomingMessage) => void) => ClientRequest;

/**
 * Fetch-compatible transport for the long-running ingest request. Node's global fetch has a
 * 300-second response-header deadline; node:http(s) has no such deadline. The caller's abort
 * signal is therefore the only client-side time limit.
 */
export function nodeHttpFetch(
  input: string | URL | Request,
  init: RequestInit = {},
  requestFns: { readonly http: RequestFn; readonly https: RequestFn } = { http: httpRequest, https: httpsRequest },
): Promise<Response> {
  const url = new URL(input instanceof Request ? input.url : input);
  const request = url.protocol === 'https:' ? requestFns.https : requestFns.http;
  const signal = init.signal;

  return new Promise<Response>((resolve, reject) => {
    let settled = false;
    const finish = (fn: () => void) => {
      if (settled) return;
      settled = true;
      signal?.removeEventListener('abort', onAbort);
      fn();
    };
    const fail = (error: unknown) => finish(() => reject(signal?.aborted ? signal.reason : error));
    const req = request(
      {
        protocol: url.protocol,
        hostname: url.hostname,
        port: url.port || undefined,
        method: init.method ?? 'GET',
        path: `${url.pathname}${url.search}`,
        headers: Object.fromEntries(new Headers(init.headers).entries()),
      },
      (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (chunk: Buffer | Uint8Array | string) => chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk)));
        res.on('error', fail);
        res.on('end', () => {
          const headers = new Headers();
          for (const [name, value] of Object.entries(res.headers)) {
            if (Array.isArray(value)) for (const item of value) headers.append(name, item);
            else if (value !== undefined) headers.set(name, String(value));
          }
          const status = res.statusCode ?? 0;
          finish(() => resolve(new Response(status === 204 || status === 304 ? null : Buffer.concat(chunks), { status, headers })));
        });
      },
    );
    // Be explicit: no socket/header timeout. AbortSignal.timeout below owns the whole deadline.
    req.setTimeout(0);
    const onAbort = () => {
      req.destroy();
      fail(signal?.reason ?? new DOMException('The operation was aborted', 'AbortError'));
    };
    if (signal?.aborted) onAbort();
    else signal?.addEventListener('abort', onAbort, { once: true });
    req.on('error', fail);
    if (init.body !== undefined && init.body !== null) req.write(init.body);
    req.end();
  });
}

/** True for a host the CLI may send the ingest token to without --allow-public. */
export function isPrivateIngestHost(host: string): boolean {
  const h = host.toLowerCase().replace(/^\[|\]$/g, '');
  return h.endsWith('.railway.internal') || h === 'localhost' || h === '127.0.0.1' || h === '::1';
}

export async function runIngestCli(
  env: NodeJS.ProcessEnv = process.env,
  fetchFn: typeof fetch = nodeHttpFetch as typeof fetch,
  log: (line: string) => void = console.log,
  argv: readonly string[] = process.argv.slice(2),
): Promise<number> {
  const base = (env.INGEST_BASE_URL ?? env.ENVISION_INGEST_URL ?? '').replace(/\/+$/, '');
  const token = env.INTERNAL_INGEST_TOKEN ?? '';
  let host = '';
  try {
    const u = new URL(base);
    if (u.protocol === 'http:' || u.protocol === 'https:') host = u.hostname;
  } catch {
    host = '';
  }
  if (!host || !token) {
    log(JSON.stringify({ ok: false, error: 'INGEST_BASE_URL and INTERNAL_INGEST_TOKEN are required' }));
    return 1;
  }
  if (!isPrivateIngestHost(host) && !argv.includes('--allow-public')) {
    log(JSON.stringify({ ok: false, error: 'INGEST_BASE_URL must be a *.railway.internal or localhost host (or pass --allow-public)' }));
    return 1;
  }
  const targets = (env.ENVISION_INGEST_TARGETS ?? 'products').split(',').map((t) => t.trim()).filter(Boolean);
  if (targets.length === 0 || targets.some((t) => !TARGETS.has(t))) {
    log(JSON.stringify({ ok: false, error: 'ENVISION_INGEST_TARGETS must list products, policies or images' }));
    return 1;
  }
  const timeoutMs = Number(env.ENVISION_INGEST_TIMEOUT_MS ?? 6 * 3600 * 1000);
  let failed = 0;
  for (const target of targets) {
    const started = Date.now();
    let r: CliResult;
    try {
      const res = await fetchFn(`${base}/internal/ingest`, {
        method: 'POST',
        headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
        body: JSON.stringify({ target }),
        signal: AbortSignal.timeout(timeoutMs),
      });
      const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
      r = { target, status: res.status, ok: res.ok, body };
    } catch (err) {
      r = { target, status: 0, ok: false, body: { error: err instanceof Error && err.name === 'TimeoutError' ? 'timeout' : 'transport_error' } };
    }
    if (!r.ok) failed++;
    log(JSON.stringify({ ...r, ms: Date.now() - started }));
  }
  return failed ? 1 : 0;
}

const isMain = typeof process !== 'undefined' && process.argv[1] && /ingest-cli\.(m?js|ts)$/.test(process.argv[1]);
if (isMain) {
  runIngestCli().then((code) => process.exit(code));
}
