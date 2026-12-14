// web_research (agent only; plan 12.7, card C1 section 1).
//
// validateEndpointUrl() is a PORT of Amazon-B2B
// services/crm_api/src/crm_api/supplier_recovery_connectors.py validate_endpoint_url() (lines 78-110:
// https only, no credentials in the URL, port 443 only, no localhost/.local/.localhost/.internal,
// no IP literals, host must be on the allowlist), rule for rule. NEW on top of it (nothing in any
// repo does these; reuse map item 18):
//  - every redirect hop is re-validated (redirect: 'manual', at most 5 hops);
//  - the host's DNS answers are checked: private, loopback, link-local, CGNAT, documentation,
//    multicast and reserved ranges (IPv4 and IPv6, v4-mapped included) are refused;
//  - 2 MB body cap (Content-Length and a streamed byte count) and ONE 10 s deadline over DNS,
//    every redirect hop and the body;
//  - the connection is pinned to the validated address (node:https lookup override, TLS servername
//    = the hostname), so there is no second resolution and no rebinding window;
//  - text/html and text/plain only (PDF refused: no bounded parser to reuse);
//  - sanitising: tags, scripts, styles and comments stripped, then yousell's
//    evaluatePromptInjection() (src/lib/security/prompt-injection-guardrail.ts, reused): a BLOCK or
//    REJECT verdict drops the page; otherwise its sanitised text is used, always marked untrusted;
//  - the outbound query is built by the graph from catalogue fields only, and is refused if
//    yousell's redactText() (src/lib/safety/data-classifier.ts) would change it: no customer
//    identifier (email, phone, card, IP) can leave in a query.
import { lookup as dnsLookup } from 'node:dns/promises';
import { request as httpsRequest } from 'node:https';
import { BlockList, isIP } from 'node:net';
import { evaluatePromptInjection } from '@/lib/security/prompt-injection-guardrail';
import { redactText } from '@/lib/safety/data-classifier';
import type { WebResearchSource } from '../config';

export class WebResearchRefused extends Error {
  constructor(readonly code: string) {
    super(`web_research_refused:${code}`);
    this.name = 'WebResearchRefused';
  }
}

const BLOCKED_HOST_SUFFIXES = ['.local', '.localhost', '.internal'];

/** Port of validate_endpoint_url (supplier_recovery_connectors.py). Returns the host. */
export function validateEndpointUrl(url: string, allowedHosts: readonly string[]): string {
  let parts: URL;
  try {
    parts = new URL(url);
  } catch {
    throw new WebResearchRefused('bad_url');
  }
  if (parts.protocol !== 'https:') throw new WebResearchRefused('https_only');
  if (parts.username || parts.password) throw new WebResearchRefused('credentials_in_url');
  const host = parts.hostname.toLowerCase().replace(/\.$/, '').replace(/^\[|\]$/g, '');
  if (!host) throw new WebResearchRefused('host_missing');
  if (parts.port !== '' && parts.port !== '443') throw new WebResearchRefused('port');
  if (host === 'localhost' || BLOCKED_HOST_SUFFIXES.some((s) => host.endsWith(s))) throw new WebResearchRefused('local_host');
  if (isIP(host)) throw new WebResearchRefused('ip_literal');
  if (!allowedHosts.map((h) => h.toLowerCase()).includes(host)) throw new WebResearchRefused('not_allowlisted');
  return host;
}

const BLOCKED = new BlockList();
for (const [net, prefix] of [
  ['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8], ['169.254.0.0', 16], ['172.16.0.0', 12],
  ['192.0.0.0', 24], ['192.0.2.0', 24], ['192.168.0.0', 16], ['198.18.0.0', 15], ['198.51.100.0', 24], ['203.0.113.0', 24],
  ['224.0.0.0', 4], ['240.0.0.0', 4],
] as const) BLOCKED.addSubnet(net, prefix, 'ipv4');
for (const [net, prefix] of [
  ['::', 128], ['::1', 128], ['fc00::', 7], ['fe80::', 10], ['ff00::', 8], ['64:ff9b::', 96], ['2001:db8::', 32], ['100::', 64],
] as const) BLOCKED.addSubnet(net, prefix, 'ipv6');

/** True for any address the research fetch must never reach. */
export function isBlockedAddress(address: string): boolean {
  const v = isIP(address);
  if (v === 4) return BLOCKED.check(address, 'ipv4');
  if (v === 6) {
    const mapped = /^::ffff:(\d+\.\d+\.\d+\.\d+)$/i.exec(address);
    if (mapped) return BLOCKED.check(mapped[1], 'ipv4');
    if (/^::ffff:/i.test(address)) return true;
    return BLOCKED.check(address, 'ipv6');
  }
  return true;
}

export type LookupFn = (host: string) => Promise<ReadonlyArray<{ address: string; family?: number }>>;
const defaultLookup: LookupFn = (host) => dnsLookup(host, { all: true, verbatim: true });

/** text/html and text/plain only (Codex C1 R1 #16): no bounded PDF parser exists in yousell
 *  (searched pdf-parse, pdfjs, pdf-lib, unpdf), so a PDF is refused rather than accepted empty. */
const ALLOWED_TYPES = ['text/html', 'text/plain'] as const;

export interface FetchedDoc {
  readonly url: string;
  readonly contentType: (typeof ALLOWED_TYPES)[number];
  readonly text: string;
}

/** One HTTP response from the pinned transport. */
export interface PinnedResponse {
  readonly status: number;
  header(name: string): string | undefined;
  readonly body: AsyncIterable<Uint8Array>;
  destroy(): void;
}

/**
 * Connects to `url` at the ALREADY VALIDATED `address` (no second DNS resolution), keeping the URL's
 * hostname as the TLS server name, so certificate verification is against the real host.
 */
export type PinnedTransport = (url: URL, address: { address: string; family: 4 | 6 }, signal: AbortSignal) => Promise<PinnedResponse>;

type RequestFn = typeof httpsRequest;

/**
 * Codex C1 R1 #4: node:https with a `lookup` that returns the validated address and `servername`
 * set to the hostname (SNI + certificate hostname check). undici is not installed in this service
 * (only undici-types), so the built-in https client is used.
 */
export function httpsPinnedTransport(request: RequestFn = httpsRequest): PinnedTransport {
  return (url, pinned, signal) =>
    new Promise<PinnedResponse>((resolveRes, reject) => {
      const lookup = (_host: string, opts: unknown, cb: (...a: unknown[]) => void) => {
        if (typeof opts === 'function') return (opts as (...a: unknown[]) => void)(null, pinned.address, pinned.family);
        if ((opts as { all?: boolean } | undefined)?.all) return cb(null, [{ address: pinned.address, family: pinned.family }]);
        return cb(null, pinned.address, pinned.family);
      };
      const req = request(
        {
          protocol: 'https:',
          hostname: url.hostname,
          servername: url.hostname,
          port: 443,
          method: 'GET',
          path: `${url.pathname}${url.search}`,
          headers: { accept: ALLOWED_TYPES.join(', '), host: url.host },
          lookup: lookup as never,
          signal,
          rejectUnauthorized: true,
        },
        (res) =>
          resolveRes({
            status: res.statusCode ?? 0,
            header: (n) => {
              const v = res.headers[n.toLowerCase()];
              return Array.isArray(v) ? v[0] : v;
            },
            body: res as AsyncIterable<Uint8Array>,
            destroy: () => res.destroy(),
          }),
      );
      req.on('error', reject);
      req.end();
    });
}

/** Rejects as soon as `signal` aborts (DNS has no signal of its own). */
function withSignal<T>(p: Promise<T>, signal: AbortSignal): Promise<T> {
  if (signal.aborted) return Promise.reject(new WebResearchRefused('timeout'));
  return new Promise<T>((res, rej) => {
    const onAbort = () => rej(new WebResearchRefused('timeout'));
    signal.addEventListener('abort', onAbort, { once: true });
    p.then(
      (v) => {
        signal.removeEventListener('abort', onAbort);
        res(v);
      },
      (e) => {
        signal.removeEventListener('abort', onAbort);
        rej(e);
      },
    );
  });
}

async function readCapped(res: PinnedResponse, maxBytes: number, signal: AbortSignal): Promise<Uint8Array> {
  const chunks: Uint8Array[] = [];
  let total = 0;
  for await (const value of res.body) {
    if (signal.aborted) {
      res.destroy();
      throw new WebResearchRefused('timeout');
    }
    total += value.byteLength;
    if (total > maxBytes) {
      res.destroy();
      throw new WebResearchRefused('too_large');
    }
    chunks.push(value);
  }
  const out = new Uint8Array(total);
  let o = 0;
  for (const c of chunks) {
    out.set(c, o);
    o += c.byteLength;
  }
  return out;
}

/**
 * Fetches an allow-listed page. ONE deadline (timeoutMs) covers every DNS lookup, every redirect hop
 * and the body (Codex C1 R1 #13). Each hop: URL validated, host resolved once, every address
 * checked, then the connection is pinned to a checked address (no rebinding window, R1 #4).
 */
export async function safeFetch(
  url: string,
  opts: { allowedHosts: readonly string[]; maxBytes: number; timeoutMs: number; transport?: PinnedTransport; lookup?: LookupFn; maxRedirects?: number },
): Promise<FetchedDoc> {
  const transport = opts.transport ?? httpsPinnedTransport();
  const lookup = opts.lookup ?? defaultLookup;
  const signal = AbortSignal.timeout(opts.timeoutMs);
  let current = url;
  for (let hop = 0; hop <= (opts.maxRedirects ?? 5); hop++) {
    const host = validateEndpointUrl(current, opts.allowedHosts);
    let addrs: ReadonlyArray<{ address: string; family?: number }>;
    try {
      addrs = await withSignal(lookup(host), signal);
    } catch (err) {
      throw err instanceof WebResearchRefused ? err : new WebResearchRefused('dns_failed');
    }
    if (addrs.length === 0 || addrs.some((a) => isBlockedAddress(a.address))) throw new WebResearchRefused('blocked_address');
    const pinned = { address: addrs[0].address, family: (isIP(addrs[0].address) === 6 ? 6 : 4) as 4 | 6 };
    let res: PinnedResponse;
    try {
      res = await withSignal(transport(new URL(current), pinned, signal), signal);
    } catch (err) {
      throw err instanceof WebResearchRefused ? err : new WebResearchRefused(signal.aborted ? 'timeout' : 'fetch_failed');
    }
    if (res.status >= 300 && res.status < 400) {
      res.destroy();
      const loc = res.header('location');
      if (!loc) throw new WebResearchRefused('redirect_without_location');
      current = new URL(loc, current).href; // re-validated, re-resolved and re-pinned at the top
      continue;
    }
    if (res.status < 200 || res.status >= 300) {
      res.destroy();
      throw new WebResearchRefused(`http_${res.status}`);
    }
    const type = (res.header('content-type') ?? '').split(';')[0].trim().toLowerCase();
    const allowed = ALLOWED_TYPES.find((t) => t === type);
    if (!allowed) {
      res.destroy();
      throw new WebResearchRefused('content_type');
    }
    const declared = Number(res.header('content-length') ?? '0');
    if (declared > opts.maxBytes) {
      res.destroy();
      throw new WebResearchRefused('too_large');
    }
    const bytes = await readCapped(res, opts.maxBytes, signal);
    return { url: current, contentType: allowed, text: new TextDecoder('utf-8', { fatal: false }).decode(bytes) };
  }
  throw new WebResearchRefused('too_many_redirects');
}

const NAMED: Readonly<Record<string, string>> = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

/** HTML to plain text: scripts, styles, comments and tags removed, a few entities decoded. */
export function htmlToText(html: string): string {
  return html
    .replace(/<!--[\s\S]*?-->/g, ' ')
    .replace(/<(script|style|noscript|template|iframe|svg)\b[\s\S]*?<\/\1\s*>/gi, ' ')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&(#\d+|#x[0-9a-f]+|[a-z]+);/gi, (m, e: string) => {
      if (e[0] === '#') {
        const n = e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
        return Number.isFinite(n) && n > 31 && n < 0x110000 ? String.fromCodePoint(n) : ' ';
      }
      return NAMED[e.toLowerCase()] ?? ' ';
    })
    .replace(/[\u0000-\u0008\u000b-\u001f\u007f\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

export type Sanitised = { readonly ok: true; readonly text: string; readonly policy: string } | { readonly ok: false; readonly reason: string };

/** Untrusted page text through yousell's prompt-injection guardrail. */
export function sanitiseUntrusted(text: string, maxChars = 4000): Sanitised {
  const d = evaluatePromptInjection(text.slice(0, 20_000), { surface: 'product_description_input', maxInputLength: maxChars });
  if (!d.allowed) return { ok: false, reason: `injection_${d.policy.toLowerCase()}` };
  return { ok: true, text: d.sanitizedInput.slice(0, maxChars), policy: d.policy };
}

/** The outbound query: catalogue fields only, refused if it would carry a customer identifier. */
export function researchQuery(fields: { brand?: string; mpn?: string }): string | null {
  const q = [fields.brand, fields.mpn].filter((x): x is string => Boolean(x && x.trim())).join(' ').trim().slice(0, 120);
  if (!q || !fields.mpn) return null;
  const r = redactText(q);
  if (!r.ok || r.text !== q) return null;
  return q;
}

export interface WebResearch {
  readonly enabled: boolean;
  research(fields: { brand?: string; mpn?: string }): Promise<{ status: 'ok'; url: string; text: string } | { status: 'skipped' | 'refused'; reason: string }>;
}

export function createWebResearch(cfg: {
  sources: readonly WebResearchSource[];
  maxBytes: number;
  timeoutMs: number;
  transport?: PinnedTransport;
  lookup?: LookupFn;
}): WebResearch {
  const allowed = cfg.sources.map((s) => s.host);
  return {
    enabled: cfg.sources.length > 0,
    async research(fields) {
      if (cfg.sources.length === 0) return { status: 'skipped', reason: 'disabled' };
      const q = researchQuery(fields);
      if (!q) return { status: 'skipped', reason: 'no_safe_query' };
      const src = cfg.sources[0];
      try {
        const doc = await safeFetch(src.urlTemplate.replace('{q}', encodeURIComponent(q)), {
          allowedHosts: allowed,
          maxBytes: cfg.maxBytes,
          timeoutMs: cfg.timeoutMs,
          transport: cfg.transport,
          lookup: cfg.lookup,
        });
        // Plain text goes through the same stripper: any markup in it is removed, never rendered.
        const plain = htmlToText(doc.text);
        if (!plain) return { status: 'refused', reason: 'no_text' };
        const s = sanitiseUntrusted(plain);
        if (!s.ok) return { status: 'refused', reason: s.reason };
        return { status: 'ok', url: doc.url, text: s.text };
      } catch (err) {
        return { status: 'refused', reason: err instanceof WebResearchRefused ? err.code : 'fetch_failed' };
      }
    },
  };
}
