// Card C1 section 1: tools in the graph behind the plan 12.1 permission matrix.
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import { buildGraph, ruleTool, turnInput, type GraphDeps, type LlmFn, type ToolAction, type TurnStateT, type Viewer } from '../src/graph';
import { buildResultSet } from '../src/knowledge/result-contract';
import type { ProductRef } from '../src/knowledge/qdrant';
import { createSpendReservations } from '../src/redis/spend-reservation';
import type { RedisClient } from '../src/redis/client';
import { CART_TOKEN_MAX_TTL_SEC, issueCartToken, verifyCartToken } from '../src/tools/cart-token';
import { createLiveFactsReader, recordDisagrees, type LiveRecord } from '../src/tools/live-facts';
import { authoriseTool, NEVER, TOOL_NAMES, toolManifests } from '../src/tools/permissions';
import { escapeHtml, quoteEan, UiAction } from '../src/tools/ui-actions';
import { mockRedis, testConfig } from './helpers';

const SECRET = 'test-assertion-secret';
const NOW = Date.parse('2026-11-14T12:00:00Z');
const iso = (ms: number) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');

export function liveRecord(over: Partial<LiveRecord> = {}): LiveRecord {
  return {
    id: 101,
    purchasable: true,
    price_display: { amount: '12.50', currency: 'GBP', incl_vat: false, label: '£12.50 excl. VAT' },
    price_on_enquiry: false,
    stock_status: 'instock',
    in_stock_qty_band: 'ok',
    moq: 5,
    checked_at: iso(NOW),
    ...over,
  };
}

export function liveBody(items: LiveRecord[], viewer: 'trade' | 'guest' = 'trade', missing: number[] = []) {
  return { viewer, checked_at: iso(NOW), items, missing };
}

const PRODUCTS: Record<string, ProductRef> = {
  '101': { product_id: '101', title: 'HP 62XL <b>Black</b> Ink', gtin14: '00888793184417', global_unique_id: '888793184417', brand: 'HP', mpn: 'C2P05AE' },
  '102': { product_id: '102', title: 'No EAN product' },
};

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

function deps(over: Partial<GraphDeps> = {}, live?: (ids: readonly string[], trade: string | null) => Promise<unknown>): GraphDeps {
  const llm = vi.fn<LlmFn>(async () => {
    throw new Error('no llm in tool tests');
  });
  return {
    cfg: testConfig(),
    guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
    llm,
    spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
    search: async (q, f) => ({
      resultSet: buildResultSet(q, f, [{ product_id: '101', match_type: 'identifier', evidence: { matched_identifier: 'sku_or_mpn' } }]),
      degraded: [],
      texts: new Map([['101', 'HP 62XL Black Ink']]),
    }),
    policySearch: async () => [],
    tools: {
      cartSecret: SECRET,
      cartTtlSec: 600,
      clock: () => NOW,
      liveFacts: createLiveFactsReader({ fetchLive: live ?? (async (_ids, trade) => liveBody([liveRecord()], trade ? 'trade' : 'guest')), maxAgeSec: 300, clock: () => NOW }),
      getProduct: async (id) => PRODUCTS[id] ?? null,
    },
    ...over,
  };
}

async function run(d: GraphDeps, message: string, viewer: Viewer, action?: ToolAction): Promise<TurnStateT> {
  const g = buildGraph(d, new MemorySaver());
  return (await g.invoke(turnInput('corr-t', message, { viewer, action }), { configurable: { thread_id: `t-${Math.random()}` } })) as TurnStateT;
}

const TRADE: Viewer = { sid: 'sess_trade_0123456789', trade_customer_id: '42' };
const GUEST: Viewer = { sid: 'sess_guest_0123456789', trade_customer_id: null };

describe('permission matrix (plan 12.1) through yousell scopeGate', () => {
  const m = toolManifests('2099-01-01');
  it('guest: session tools yes, add_to_cart and web_research no; trade: add_to_cart yes', () => {
    for (const t of ['catalogue_search', 'live_facts', 'order_status', 'capture_lead', 'handoff_human'] as const) {
      expect(authoriseTool(m, t, 'guest', t === 'catalogue_search' ? 'rules' : t === 'live_facts' ? 'action' : 'action').allowed).toBe(true);
    }
    expect(authoriseTool(m, 'add_to_cart', 'guest', 'action')).toMatchObject({ allowed: false, reason: expect.stringContaining('forbidden') });
    expect(authoriseTool(m, 'add_to_cart', 'trade', 'action').allowed).toBe(true);
    expect(authoriseTool(m, 'web_research', 'guest', 'graph').allowed).toBe(false);
    expect(authoriseTool(m, 'web_research', 'trade', 'graph').allowed).toBe(false);
    expect(authoriseTool(m, 'web_research', 'agent', 'graph').allowed).toBe(true);
  });
  it('triggers: a cart or quote line needs a click; rules can never choose them', () => {
    expect(authoriseTool(m, 'add_to_cart', 'trade', 'rules').allowed).toBe(false);
    expect(authoriseTool(m, 'request_quote', 'guest', 'rules').allowed).toBe(false);
    expect(authoriseTool(m, 'web_research', 'agent', 'action').allowed).toBe(false);
  });
  it('never available: price, refund, order edit, payment data, order routes, direct cart add; unknown tools denied', () => {
    for (const caller of ['guest', 'trade', 'agent'] as const) {
      for (const n of NEVER) expect(authoriseTool(m, n.action, caller, 'action').allowed).toBe(false);
      expect(authoriseTool(m, 'delete_everything', caller, 'action').allowed).toBe(false);
    }
    expect(TOOL_NAMES).not.toContain('order_routes');
  });
  it('after the review date only read tools pass', () => {
    const old = toolManifests('2020-01-01');
    expect(authoriseTool(old, 'live_facts', 'guest', 'action').allowed).toBe(true);
    expect(authoriseTool(old, 'add_to_cart', 'trade', 'action').allowed).toBe(false);
  });
});

describe('cart confirmation token (card C2 format)', () => {
  const line = { sid: TRADE.sid, product_id: 101, qty: 5, price_shown: '12.50' };
  it('v1.<base64url(json)>.<hex hmac over the payload>, claims in contract order, exp = now + 600', () => {
    const { token, claims } = issueCartToken(SECRET, line, { nowMs: NOW, jti: 'jti_abcdefghijklmnop' });
    const [v, p, sig] = token.split('.');
    expect(v).toBe('v1');
    expect(sig).toMatch(/^[0-9a-f]{64}$/);
    expect(Object.keys(JSON.parse(Buffer.from(p, 'base64url').toString()))).toEqual(['sid', 'product_id', 'qty', 'price_shown', 'exp', 'jti']);
    expect(claims.exp).toBe(NOW / 1000 + CART_TOKEN_MAX_TTL_SEC);
    expect(p).not.toContain('=');
  });
  it('reference verifier mirrors WP: signature, expiry, wrong sid, replay', () => {
    const seen = new Set<string>();
    const claim = (j: string) => (seen.has(j) ? false : (seen.add(j), true));
    const { token } = issueCartToken(SECRET, line, { nowMs: NOW });
    const now = NOW / 1000 + 10;
    expect(verifyCartToken(token, SECRET, 'sess_other_0123456789', now, claim)).toEqual({ ok: false, problem: 'wrong_session' });
    expect(verifyCartToken(token, 'another-secret', TRADE.sid, now, claim)).toEqual({ ok: false, problem: 'bad_signature' });
    expect(verifyCartToken(token, SECRET, TRADE.sid, NOW / 1000 + 601, claim)).toEqual({ ok: false, problem: 'expired' });
    expect(verifyCartToken(token, SECRET, TRADE.sid, now, claim).ok).toBe(true);
    expect(verifyCartToken(token, SECRET, TRADE.sid, now, claim)).toEqual({ ok: false, problem: 'replayed' });
    const tampered = token.replace(/\.(.)/, '.X');
    expect(verifyCartToken(tampered, SECRET, TRADE.sid, now, () => true).ok).toBe(false);
  });
  it('refuses bad lines and a ttl above 600 s', () => {
    expect(() => issueCartToken(SECRET, { ...line, qty: 0 })).toThrow();
    expect(() => issueCartToken(SECRET, { ...line, price_shown: '12,50' })).toThrow();
    expect(issueCartToken(SECRET, line, { nowMs: NOW, ttlSec: 9999 }).claims.exp).toBe(NOW / 1000 + 600);
  });
});

describe('live facts (plan 12.5)', () => {
  it('strict C2 shape: an extra field (a cost, a count) is never relayed', async () => {
    const r = createLiveFactsReader({ fetchLive: async () => liveBody([{ ...liveRecord(), cost: '3.10' } as LiveRecord]), maxAgeSec: 300, clock: () => NOW });
    expect(await r.get(['101'], '42')).toEqual({ status: 'cannot_confirm', reason: 'invalid' });
  });
  it('sources disagreeing, a viewer mismatch, a missing id or a failed call -> cannot confirm', async () => {
    expect(recordDisagrees(liveRecord({ price_on_enquiry: true }))).toBe(true);
    expect(recordDisagrees(liveRecord({ stock_status: 'outofstock', purchasable: false }))).toBe(true);
    const mk = (body: unknown) => createLiveFactsReader({ fetchLive: async () => body, maxAgeSec: 300, clock: () => NOW });
    expect((await mk(liveBody([liveRecord({ price_on_enquiry: true })])).get(['101'], '42')).status).toBe('cannot_confirm');
    expect(await mk(liveBody([liveRecord()], 'guest')).get(['101'], '42')).toEqual({ status: 'cannot_confirm', reason: 'disagree' });
    expect(await mk(liveBody([], 'trade', [101])).get(['101'], '42')).toEqual({ status: 'cannot_confirm', reason: 'missing' });
    const failing = createLiveFactsReader({ fetchLive: async () => { throw new Error('catalogue_http_503'); }, maxAgeSec: 300, clock: () => NOW });
    expect(await failing.get(['101'], null)).toEqual({ status: 'cannot_confirm', reason: 'unavailable' });
    expect(await createLiveFactsReader({ maxAgeSec: 300 }).get(['101'], null)).toEqual({ status: 'cannot_confirm', reason: 'unconfigured' });
  });
  it('values older than 5 minutes are refetched; a still-stale answer is not shown', async () => {
    let now = NOW;
    const fetchLive = vi.fn(async () => liveBody([liveRecord({ checked_at: iso(now) })], 'guest'));
    const r = createLiveFactsReader({ fetchLive, maxAgeSec: 300, clock: () => now });
    expect((await r.get(['101'], null)).status).toBe('ok');
    now += 200_000;
    expect((await r.get(['101'], null)).status).toBe('ok');
    expect(fetchLive).toHaveBeenCalledTimes(1); // 3m20s old: served from cache with its checked_at
    now += 200_000;
    await r.get(['101'], null);
    expect(fetchLive).toHaveBeenCalledTimes(2); // 6m40s old: refetched
    const stale = createLiveFactsReader({ fetchLive: async () => liveBody([liveRecord({ checked_at: iso(NOW - 400_000) })]), maxAgeSec: 300, clock: () => NOW });
    expect(await stale.get(['101'], '42')).toEqual({ status: 'cannot_confirm', reason: 'stale' });
  });
});

describe('tool node', () => {
  it('live_facts (click): figures only from the live record, with the time checked; never quoted from search data', async () => {
    const s = await run(deps(), '', GUEST, { tool: 'live_facts', product_ids: ['101'] });
    expect(s.route_decision).toEqual({ kind: 'tool', via: 'action' });
    expect(s.final).toContain('£12.50 excl. VAT');
    expect(s.final).toContain('minimum order 5');
    expect(s.final).toContain('checked 12:00 UTC');
    expect(s.ui_actions).toEqual([]);
  });
  it("live facts unavailable -> says it can't confirm and offers the quote list", async () => {
    const s = await run(deps({}, async () => { throw new Error('down'); }), '', GUEST, { tool: 'live_facts', product_ids: ['101'] });
    expect(s.final).toMatch(/can't confirm/);
    expect(s.ui_actions[0]).toMatchObject({ type: 'add_to_quote', items: [{ ean: '888793184417', qty: 1 }] });
  });
  it('rules: a price question naming an exact identifier reads live facts for that product', async () => {
    expect(ruleTool('price of C2P05AE?')).toEqual({ tool: 'live_facts_by_query' });
    expect(ruleTool('where is my order')).toEqual({ tool: 'order_status' });
    expect(ruleTool('can I speak to a human')).toEqual({ tool: 'contact', reason: 'handoff' });
    expect(ruleTool('add C2P05AE to my basket')).toBeNull();
    const s = await run(deps(), 'price of C2P05AE?', GUEST);
    expect(s.route_decision).toEqual({ kind: 'tool', via: 'rules' });
    expect(s.final).toContain('£12.50');
  });
  it('add_to_cart (trade, click): proposes only - one confirm_cart action with a token WP will accept; MOQ applied', async () => {
    const s = await run(deps(), '', TRADE, { tool: 'add_to_cart', product_id: '101', qty: 2 });
    expect(s.ui_actions).toHaveLength(1);
    const a = UiAction.parse(s.ui_actions[0]);
    expect(a).toMatchObject({ type: 'confirm_cart', product_id: 101, qty: 5, price_shown: '12.50' });
    if (a.type !== 'confirm_cart') throw new Error('type');
    expect(a.title).toBe(escapeHtml('HP 62XL <b>Black</b> Ink'));
    const v = verifyCartToken(a.token, SECRET, TRADE.sid, NOW / 1000 + 5, () => true);
    expect(v).toMatchObject({ ok: true, claims: { sid: TRADE.sid, product_id: 101, qty: 5, price_shown: '12.50' } });
    expect(s.final).toMatch(/Nothing is added until you click/);
    expect(s.final).toMatch(/minimum order is 5/);
  });
  it('add_to_cart for a guest: never a cart line, a quote line instead (D6)', async () => {
    const s = await run(deps(), '', GUEST, { tool: 'add_to_cart', product_id: '101', qty: 3 });
    expect(s.ui_actions.map((a) => a.type)).toEqual(['add_to_quote']);
    expect(s.tool_calls[0]).toMatchObject({ tool: 'add_to_cart', allowed: false, status: 'guest_quote_only' });
  });
  it('add_to_cart when not purchasable or price on enquiry: no token', async () => {
    const s = await run(deps({}, async () => liveBody([liveRecord({ purchasable: false, price_display: null, price_on_enquiry: true })])), '', TRADE, {
      tool: 'add_to_cart',
      product_id: '101',
      qty: 5,
    });
    expect(s.ui_actions.map((a) => a.type)).toEqual(['add_to_quote']);
  });
  it("request_quote writes the theme's ff_quote_list shape; unknown EAN falls back to the enquiry form", async () => {
    const s = await run(deps(), '', GUEST, { tool: 'request_quote', product_id: '101', qty: 1200 });
    const a = s.ui_actions[0];
    expect(a).toMatchObject({ type: 'add_to_quote', items: [{ ean: '888793184417', qty: 999 }] });
    if (a.type === 'add_to_quote') for (const it of a.items) expect(/^\d{8,14}$/.test(it.ean) && it.title.length <= 200).toBe(true);
    const s2 = await run(deps(), '', GUEST, { tool: 'request_quote', product_id: '102', qty: 1 });
    expect(s2.ui_actions[0]).toMatchObject({ type: 'contact_form', reason: 'quote', stub: true });
  });
  it('order_status: a form the widget runs against WP; the service sends nothing', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch');
    const s = await run(deps(), 'where is my order 12345 for jo@example.com', GUEST);
    expect(s.ui_actions).toEqual([
      { type: 'order_lookup', request_code: '/wp-json/t2x-assistant/v1/order/request-code', verify: '/wp-json/t2x-assistant/v1/order/verify' },
    ]);
    expect(s.final).not.toContain('12345');
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });
  it('capture_lead / handoff_human: P4 stub pointing at the enquiry form, no CRM write', async () => {
    const s = await run(deps(), '', GUEST, { tool: 'contact', reason: 'lead' });
    expect(s.ui_actions).toEqual([{ type: 'contact_form', reason: 'lead', form: 'envision_enquiry', stub: true }]);
  });
  it('no tool deps -> unavailable, no actions', async () => {
    const s = await run(deps({ tools: undefined }), '', TRADE, { tool: 'add_to_cart', product_id: '101', qty: 1 });
    expect(s.ui_actions).toEqual([]);
    expect(s.degraded).toContain('tools_unconfigured');
  });
});

describe('quote EAN (theme2exsel_product_gtin rule)', () => {
  it('raw _global_unique_id first, else the GTIN-14 without its padding', () => {
    expect(quoteEan('5012345678900', '05012345678900')).toBe('5012345678900');
    expect(quoteEan(undefined, '05012345678900')).toBe('5012345678900');
    expect(quoteEan(undefined, '00012345678905')).toBe('0012345678905');
    expect(quoteEan(undefined, '00000096385074')).toBe('96385074');
    expect(quoteEan('ABC', undefined)).toBeNull();
  });
});
