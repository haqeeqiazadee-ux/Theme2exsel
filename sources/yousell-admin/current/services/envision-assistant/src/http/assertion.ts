// Verifier for the WordPress-signed assertion (Card B section 2, plan 12.1 "browser to the
// assistant service"): the browser never calls this service with its own credentials; the WP
// session endpoint forwards each turn with
//   X-T2X-Assertion: v1.<base64url(json{sid, consent, trade_customer_id|null, exp, nonce})>.<hex hmac-sha256(secret, <base64url segment>)>
// Checks: version, constant-time HMAC, JSON shape, expiry (exp in the past = rejected; exp more
// than 120 s ahead = rejected, a 60 s assertion cannot be minted further out), and replay (the
// nonce is claimed once in Redis until the assertion expires). A Redis outage rejects the
// request (fail closed). Signing pattern ported from Amazon-B2B crm_sync.js signatureHeader /
// envision_dhl_signature; only the composition is new.
import { createHmac, timingSafeEqual } from 'node:crypto';
import { guarded, keyPrefix, type RedisClient } from '../redis/client';

export interface AssertionClaims {
  readonly sid: string;
  readonly consent: 'functional' | 'essential';
  readonly trade_customer_id: string | null;
  readonly exp: number;
  readonly nonce: string;
}

export type AssertionError =
  | 'missing'
  | 'malformed'
  | 'bad_version'
  | 'bad_signature'
  | 'bad_claims'
  | 'expired'
  | 'exp_too_far'
  | 'replayed'
  | 'store_unavailable';

export type AssertionResult = { ok: true; claims: AssertionClaims } | { ok: false; error: AssertionError };

export interface NonceStore {
  /** Returns true the first time a nonce is claimed, false on replay. */
  claim(nonce: string, ttlSec: number): Promise<boolean>;
}

export function createRedisNonceStore(redis: RedisClient): NonceStore {
  return {
    claim: (nonce, ttlSec) =>
      guarded('assertion.nonce', async () => (await redis.set(`${keyPrefix()}:nonce:${nonce}`, '1', 'EX', Math.max(1, ttlSec), 'NX')) === 'OK'),
  };
}

export function createMemoryNonceStore(clock: () => number = () => Date.now()): NonceStore {
  const seen = new Map<string, number>();
  return {
    async claim(nonce, ttlSec) {
      const now = clock();
      for (const [k, until] of seen) if (until <= now) seen.delete(k);
      if (seen.has(nonce)) return false;
      seen.set(nonce, now + ttlSec * 1000);
      return true;
    },
  };
}

const B64URL = /^[A-Za-z0-9_-]+$/;
const SAFE = /^[A-Za-z0-9_.:-]{8,128}$/;
const MAX_AHEAD_SEC = 120;

/** Reference signer (tests and the WP contract round trip). */
export function signAssertion(secret: string, claims: AssertionClaims): string {
  const payload = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const sig = createHmac('sha256', secret).update(payload).digest('hex');
  return `v1.${payload}.${sig}`;
}

function parseClaims(raw: unknown): AssertionClaims | null {
  if (!raw || typeof raw !== 'object') return null;
  const c = raw as Record<string, unknown>;
  if (typeof c.sid !== 'string' || !SAFE.test(c.sid)) return null;
  if (c.consent !== 'functional' && c.consent !== 'essential') return null;
  if (!(c.trade_customer_id === null || typeof c.trade_customer_id === 'string' || typeof c.trade_customer_id === 'number')) return null;
  if (typeof c.exp !== 'number' || !Number.isInteger(c.exp)) return null;
  if (typeof c.nonce !== 'string' || !SAFE.test(c.nonce)) return null;
  return {
    sid: c.sid,
    consent: c.consent,
    trade_customer_id: c.trade_customer_id === null ? null : String(c.trade_customer_id),
    exp: c.exp,
    nonce: c.nonce,
  };
}

export async function verifyAssertion(
  header: string | undefined,
  secret: string,
  nonces: NonceStore,
  nowMs: number = Date.now(),
): Promise<AssertionResult> {
  if (!header) return { ok: false, error: 'missing' };
  if (!secret) return { ok: false, error: 'bad_signature' };
  const parts = header.trim().split('.');
  if (parts.length !== 3) return { ok: false, error: 'malformed' };
  const [version, payload, sig] = parts;
  if (version !== 'v1') return { ok: false, error: 'bad_version' };
  if (!B64URL.test(payload) || !/^[0-9a-f]{64}$/i.test(sig)) return { ok: false, error: 'malformed' };
  const expected = createHmac('sha256', secret).update(payload).digest();
  const given = Buffer.from(sig, 'hex');
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return { ok: false, error: 'bad_signature' };
  let claims: AssertionClaims | null;
  try {
    claims = parseClaims(JSON.parse(Buffer.from(payload, 'base64url').toString('utf8')));
  } catch {
    claims = null;
  }
  if (!claims) return { ok: false, error: 'bad_claims' };
  const now = Math.floor(nowMs / 1000);
  if (claims.exp <= now) return { ok: false, error: 'expired' };
  if (claims.exp > now + MAX_AHEAD_SEC) return { ok: false, error: 'exp_too_far' };
  try {
    if (!(await nonces.claim(claims.nonce, claims.exp - now + 5))) return { ok: false, error: 'replayed' };
  } catch {
    return { ok: false, error: 'store_unavailable' };
  }
  return { ok: true, claims };
}
