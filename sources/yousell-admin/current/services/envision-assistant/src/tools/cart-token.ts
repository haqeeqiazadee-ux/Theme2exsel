// Cart confirmation tokens (plan 12.1 "cart confirmation binding"), in exactly the format the WP
// bridge checks (card C2 section 3; envision-assistant-bridge.php t2x_bridge_cart_token_check):
//   v1.<P>.<hex HMAC-SHA256(ENVISION_ASSERTION_SECRET, P)>
//   P = base64url (no padding) of JSON {"sid","product_id":int,"qty":int,"price_shown":"<amount as
//       /live gave it>","exp":<unix, at most now+600>,"jti":<16-64 of [A-Za-z0-9_-]>}
// The MAC input is the ASCII payload P, the same composition as the WP assertion this service
// verifies (src/http/assertion.ts signAssertion); only the claim set is new. The service only
// ISSUES tokens; WordPress verifies them when the visitor clicks, claims the jti once and re-checks
// the price against the live trade price. verifyCartToken() below is the reference mirror of the WP
// check, used by the contract tests (like signAssertion is for the assertion).
import { createHmac, randomBytes, timingSafeEqual } from 'node:crypto';

export interface CartClaims {
  readonly sid: string;
  readonly product_id: number;
  readonly qty: number;
  readonly price_shown: string;
  readonly exp: number;
  readonly jti: string;
}

export const CART_TOKEN_MAX_TTL_SEC = 600;
const JTI = /^[A-Za-z0-9_-]{16,64}$/;
const MAX_QTY = 9999;

export function newJti(): string {
  return randomBytes(18).toString('base64url'); // 24 chars of [A-Za-z0-9_-]
}

export function issueCartToken(
  secret: string,
  line: { sid: string; product_id: number; qty: number; price_shown: string },
  opts: { nowMs?: number; ttlSec?: number; jti?: string } = {},
): { token: string; claims: CartClaims } {
  if (!secret) throw new Error('cart_token_secret_missing');
  const ttl = Math.min(CART_TOKEN_MAX_TTL_SEC, Math.max(1, Math.floor(opts.ttlSec ?? CART_TOKEN_MAX_TTL_SEC)));
  if (!Number.isInteger(line.product_id) || line.product_id <= 0) throw new Error('cart_token_bad_product');
  if (!Number.isInteger(line.qty) || line.qty < 1 || line.qty > MAX_QTY) throw new Error('cart_token_bad_qty');
  if (!/^\d+(\.\d+)?$/.test(line.price_shown)) throw new Error('cart_token_bad_price');
  const jti = opts.jti ?? newJti();
  if (!JTI.test(jti)) throw new Error('cart_token_bad_jti');
  // Key order is the C2 contract order.
  const claims: CartClaims = {
    sid: line.sid,
    product_id: line.product_id,
    qty: line.qty,
    price_shown: line.price_shown,
    exp: Math.floor((opts.nowMs ?? Date.now()) / 1000) + ttl,
    jti,
  };
  const payload = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const sig = createHmac('sha256', secret).update(payload).digest('hex');
  return { token: `v1.${payload}.${sig}`, claims };
}

export type CartTokenProblem = 'malformed' | 'bad_signature' | 'claims' | 'expired' | 'exp_too_far' | 'wrong_session' | 'replayed';

/** Reference mirror of the WP check (order of checks as in t2x_bridge_cart_token_check). */
export function verifyCartToken(
  token: string,
  secret: string,
  sid: string,
  nowSec: number,
  claimJti: (jti: string) => boolean,
): { ok: true; claims: CartClaims } | { ok: false; problem: CartTokenProblem } {
  const m = token.length <= 1024 ? /^v1\.([A-Za-z0-9_-]+)\.([a-f0-9]{64})$/.exec(token) : null;
  if (!m) return { ok: false, problem: 'malformed' };
  const expected = createHmac('sha256', secret).update(m[1]).digest();
  const given = Buffer.from(m[2], 'hex');
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return { ok: false, problem: 'bad_signature' };
  let c: Record<string, unknown>;
  try {
    c = JSON.parse(Buffer.from(m[1], 'base64url').toString('utf8')) as Record<string, unknown>;
  } catch {
    return { ok: false, problem: 'claims' };
  }
  const intIn = (v: unknown, lo: number, hi: number) => Number.isInteger(v) && (v as number) >= lo && (v as number) <= hi;
  if (
    typeof c.sid !== 'string' ||
    !intIn(c.product_id, 1, Number.MAX_SAFE_INTEGER) ||
    !intIn(c.qty, 1, MAX_QTY) ||
    !Number.isInteger(c.exp) ||
    !(typeof c.price_shown === 'string' || typeof c.price_shown === 'number') ||
    !/^\d+(\.\d+)?$/.test(String(c.price_shown)) ||
    typeof c.jti !== 'string' ||
    !JTI.test(c.jti)
  ) {
    return { ok: false, problem: 'claims' };
  }
  const exp = c.exp as number;
  if (exp < nowSec) return { ok: false, problem: 'expired' };
  if (exp > nowSec + CART_TOKEN_MAX_TTL_SEC) return { ok: false, problem: 'exp_too_far' };
  const a = Buffer.from(sid);
  const b = Buffer.from(c.sid);
  if (!sid || a.length !== b.length || !timingSafeEqual(a, b)) return { ok: false, problem: 'wrong_session' };
  if (!claimJti(`cart|${c.jti}`)) return { ok: false, problem: 'replayed' };
  return { ok: true, claims: c as unknown as CartClaims };
}
