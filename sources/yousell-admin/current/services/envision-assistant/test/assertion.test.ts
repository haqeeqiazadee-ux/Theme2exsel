import { createHmac } from 'node:crypto';
import { describe, expect, it } from 'vitest';
import { createMemoryNonceStore, createRedisNonceStore, signAssertion, verifyAssertion, type AssertionClaims } from '../src/http/assertion';
import { deadRedis, mockRedis } from './helpers';

const SECRET = 'assert-secret-for-tests';
const NOW = Date.parse('2026-11-14T12:00:00Z');
const claims = (over: Partial<AssertionClaims> = {}): AssertionClaims => ({
  sid: 'sess_0123456789abcdef',
  consent: 'functional',
  trade_customer_id: null,
  exp: Math.floor(NOW / 1000) + 60,
  nonce: 'nonce_abcdef012345',
  ...over,
});

describe('WP-signed assertion verification', () => {
  it('accepts a valid assertion once, then rejects the replay', async () => {
    const nonces = createRedisNonceStore(await mockRedis());
    const header = signAssertion(SECRET, claims());
    const first = await verifyAssertion(header, SECRET, nonces, NOW);
    expect(first).toEqual({ ok: true, claims: claims() });
    expect(await verifyAssertion(header, SECRET, nonces, NOW + 1000)).toEqual({ ok: false, error: 'replayed' });
  });

  it('rejects an expired assertion', async () => {
    const header = signAssertion(SECRET, claims({ exp: Math.floor(NOW / 1000) - 1 }));
    expect(await verifyAssertion(header, SECRET, createMemoryNonceStore(), NOW)).toEqual({ ok: false, error: 'expired' });
  });

  it('rejects an assertion minted too far ahead (a 60 s token cannot live for hours)', async () => {
    const header = signAssertion(SECRET, claims({ exp: Math.floor(NOW / 1000) + 3600 }));
    expect(await verifyAssertion(header, SECRET, createMemoryNonceStore(), NOW)).toEqual({ ok: false, error: 'exp_too_far' });
  });

  it('rejects a bad signature, a wrong secret and a tampered payload', async () => {
    const good = signAssertion(SECRET, claims());
    const [v, p, s] = good.split('.');
    const flipped = `${v}.${p}.${s.slice(0, -1)}${s.endsWith('0') ? '1' : '0'}`;
    expect(await verifyAssertion(flipped, SECRET, createMemoryNonceStore(), NOW)).toEqual({ ok: false, error: 'bad_signature' });
    expect(await verifyAssertion(good, 'other-secret', createMemoryNonceStore(), NOW)).toEqual({ ok: false, error: 'bad_signature' });
    const tampered = Buffer.from(JSON.stringify(claims({ trade_customer_id: '42' }))).toString('base64url');
    expect(await verifyAssertion(`v1.${tampered}.${s}`, SECRET, createMemoryNonceStore(), NOW)).toEqual({ ok: false, error: 'bad_signature' });
  });

  it('rejects missing, malformed, wrong-version and bad-claims headers', async () => {
    const n = createMemoryNonceStore();
    expect(await verifyAssertion(undefined, SECRET, n, NOW)).toEqual({ ok: false, error: 'missing' });
    expect(await verifyAssertion('garbage', SECRET, n, NOW)).toEqual({ ok: false, error: 'malformed' });
    const payload = Buffer.from(JSON.stringify(claims())).toString('base64url');
    const sig = createHmac('sha256', SECRET).update(payload).digest('hex');
    expect(await verifyAssertion(`v2.${payload}.${sig}`, SECRET, n, NOW)).toEqual({ ok: false, error: 'bad_version' });
    const badClaims = Buffer.from(JSON.stringify({ ...claims(), consent: 'all' })).toString('base64url');
    const badSig = createHmac('sha256', SECRET).update(badClaims).digest('hex');
    expect(await verifyAssertion(`v1.${badClaims}.${badSig}`, SECRET, n, NOW)).toEqual({ ok: false, error: 'bad_claims' });
  });

  it('accepts a numeric trade customer id and normalises it to a string', async () => {
    const header = signAssertion(SECRET, { ...claims(), trade_customer_id: 77 as unknown as string });
    const r = await verifyAssertion(header, SECRET, createMemoryNonceStore(), NOW);
    expect(r.ok && r.claims.trade_customer_id).toBe('77');
  });

  it('fails closed when the nonce store is unavailable', async () => {
    const header = signAssertion(SECRET, claims());
    expect(await verifyAssertion(header, SECRET, createRedisNonceStore(deadRedis()), NOW)).toEqual({ ok: false, error: 'store_unavailable' });
  });
});
