// Regression tests for the Codex round-1 findings (S:/q/envision-build/codexA/run_r1.log).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';
import type { RouteResult } from '@/lib/ai/multi-llm-router';
import { deterministicEmbedder, type DenseEmbedder } from '@/lib/ai/rag/embeddings';
import type { RerankScorer } from '@/lib/ai/rag/reranker';
import { buildGraph, policyFallback, ruleRoute, turnInput, verifyPolicyAnswer, type GraphDeps, type LlmFn, type TurnStateT } from '../src/graph';
import { promptGuardGroqScorer } from '../src/guard';
import type { AssertionClaims } from '../src/http/assertion';
import { mapCatalogueRow, createCatalogueClient, type CatalogueClient, type CatalogueProduct } from '../src/knowledge/catalogue-client';
import { fuseCandidates, passesFilters, type Candidate } from '../src/knowledge/fusion';
import { createRetrievalFunding } from '../src/knowledge/funding';
import { ingestCatalogue, ingestPolicies } from '../src/knowledge/ingest';
import { policyIntent } from '../src/knowledge/policy-intents';
import { collectionSpecs, type QdrantContext } from '../src/knowledge/qdrant';
import { buildResultSet } from '../src/knowledge/result-contract';
import { fromCatalogue, productText, runSearch } from '../src/knowledge/search';
import { errorCode, installSafeConsole, sanitiseLogArgs } from '../src/logging';
import { markProviderCallHookInstalled, noteProviderCall } from '../src/provider-calls';
import type { RedisClient } from '../src/redis/client';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { AI_SDK_DEFAULT_RETRIES, GUARD_MAX_OUTPUT_TOKENS, tokenUpperBound, worstCaseForGuard, worstCaseForRoute } from '../src/spend';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { runTurn, type TurnDeps } from '../src/turn';
import { deadRedis, jsonResponse, mockRedis, testConfig } from './helpers';

let redis: RedisClient;
beforeEach(async () => {
  redis = await mockRedis();
});

// ---------------------------------------------------------------------------------------------
// Fixtures VERBATIM from the WP export shape in S:/q/envision-build/codexB/pr294.diff:
// test_assistant_bridge.php ($ixdoc + $live -> t2x_bridge_export_doc) and
// test_assistant_bridge_runtime.php (export envelope and record values), keys in
// T2X_BRIDGE_EXPORT_KEYS order.
// ---------------------------------------------------------------------------------------------
const EXPORT_DOC_HP62 = {
  id: 70039,
  title: 'HP 62XL Black Ink',
  sku: 'C2P05AE',
  envision_gtin14: '00190780571855',
  _global_unique_id: '0190780571855',
  brand: 'HP',
  mpn: 'C2P05AE',
  category_ids: [12, 5],
  category_path: [{ id: 5, name: 'Printing' }, { id: 12, name: 'Ink' }],
  short_description: 'Black ink\nUp to 600 pages',
  specs: [{ group: 'Product details', specs: [{ name: 'Colour', value: 'Black' }] }],
  images: ['https://envision-connect.com/wp-content/uploads/2026/06/hp62.jpg'],
  permalink: 'https://envision-connect.com/product/hp-62xl-black/',
  updated_at: '2026-11-13T10:00:00Z',
  price_band: { currency: 'GBP', band: '10-25' },
  in_stock: true,
};
const EXPORT_DOC_BARE = {
  id: 9, title: '', sku: '', envision_gtin14: '', _global_unique_id: '', brand: '', mpn: '', category_ids: [], category_path: [],
  short_description: '', specs: [], images: [], permalink: '', updated_at: '', price_band: null, in_stock: false,
};
const EXPORT_DOC_DS923 = {
  id: 11,
  title: 'Synology DS923+',
  sku: 'DS923+',
  envision_gtin14: '04711174724741',
  _global_unique_id: '4711174724741',
  brand: 'Synology',
  mpn: 'DS923+',
  category_ids: [12, 5],
  category_path: [{ id: 5, name: 'Storage' }, { id: 12, name: 'NAS & drives' }],
  short_description: '4 bays2.5GbE',
  specs: [],
  images: ['https://envision-connect.com/wp-content/uploads/img-501-full.jpg', 'https://envision-connect.com/wp-content/uploads/img-502-full.jpg'],
  permalink: 'https://envision-connect.com/product/ds923/',
  updated_at: '2026-11-14T00:00:00Z',
  price_band: { currency: 'GBP', band: '250-1000' },
  in_stock: true,
};
const EXPORT_PAGE = { page: 1, per_page: 2, total: 3, pages: 2, skipped: 0, index_built: '2026-11-14T03:00:00+00:00', items: [EXPORT_DOC_DS923, EXPORT_DOC_HP62] };

describe('finding 1: WP export structures are mapped explicitly', () => {
  it('category path objects, grouped specs and the {currency, band} price band', () => {
    const p = mapCatalogueRow(EXPORT_DOC_HP62)!;
    expect(p).toMatchObject({
      product_id: '70039',
      gtin14: '00190780571855',
      global_unique_id: '0190780571855',
      category_ids: ['12', '5'],
      category_path: 'Printing > Ink',
      category_trail: [{ id: '5', name: 'Printing' }, { id: '12', name: 'Ink' }],
      specs: { Colour: 'Black' },
      spec_groups: [{ group: 'Product details', specs: [{ name: 'Colour', value: 'Black' }] }],
      price_band: '10-25',
      price_currency: 'GBP',
      in_stock: true,
      url: 'https://envision-connect.com/product/hp-62xl-black/',
    });
    const text = productText(p);
    expect(text).not.toContain('[object Object]');
    expect(text).toContain('Printing > Ink');
    expect(text).toContain('Colour: Black');
    // the band label filters exactly as the WP band does
    expect(passesFilters(fromCatalogue(p), { price_bands: ['10-25'] })).toBe(true);
    expect(passesFilters(fromCatalogue(p), { price_bands: ['25-50'] })).toBe(false);
  });

  it('the bare record keeps the shape: no band, not in stock, no path, no specs', () => {
    const p = mapCatalogueRow(EXPORT_DOC_BARE)!;
    expect(p).toMatchObject({ product_id: '9', in_stock: false, category_ids: [] });
    expect(p.price_band).toBeUndefined();
    expect(p.category_path).toBeUndefined();
    expect(p.specs).toBeUndefined();
    expect(p.url).toBeUndefined();
    expect(JSON.stringify(p)).not.toContain('[object Object]');
  });

  it('a spec name repeated across groups is kept apart; non-scalar values never stringify', () => {
    const p = mapCatalogueRow({
      id: 1,
      specs: [
        { group: 'Drive', specs: [{ name: 'Capacity', value: '8 TB' }, { name: 'Bad', value: { x: 1 } }] },
        { group: 'Cache', specs: [{ name: 'Capacity', value: '256 MB' }] },
      ],
    })!;
    expect(p.specs).toEqual({ 'Drive / Capacity': '8 TB', 'Cache / Capacity': '256 MB' });
  });

  it('exportPage reads the envelope (pages) and maps every item', async () => {
    const fetchFn = vi.fn(async () => jsonResponse(EXPORT_PAGE)) as unknown as typeof fetch;
    const client = createCatalogueClient({ baseUrl: 'https://envision-connect.test', secret: 's', timeoutMs: 1000, fetchFn });
    const r = await client.exportPage(1, 2);
    expect(r.hasMore).toBe(true);
    expect(r.items.map((i) => [i.product_id, i.category_path, i.price_band])).toEqual([
      ['11', 'Storage > NAS & drives', '250-1000'],
      ['70039', 'Printing > Ink', '10-25'],
    ]);
    expect((await client.exportPage(2, 2)).hasMore).toBe(false);
  });
});

const c = (id: string, text: string, extra: Partial<Candidate> = {}): Candidate => ({ product_id: id, text, ...extra });

describe('finding 2: exact numbers bind identifier (pinned) matches too', () => {
  it('WD80EFAX 18TB never returns the WD80EFAX 8TB product', async () => {
    const items = await fuseCandidates({
      query: 'WD80EFAX 18TB',
      filters: {},
      engine: [c('p8', 'WD Red Plus WD80EFAX 8TB NAS drive', { mpn: 'WD80EFAX' }), c('p18', 'WD Red Pro 18TB NAS drive')],
      dense: [],
      sparse: [],
      limit: 10,
    });
    expect(items.map((i) => i.product_id)).toEqual(['p18']);
  });

  it('WD80EFAX 8TB still pins the matching product first', async () => {
    const items = await fuseCandidates({
      query: 'WD80EFAX 8TB',
      filters: {},
      engine: [c('p18', 'WD Red Pro 18TB'), c('p8', 'WD Red Plus WD80EFAX 8TB', { mpn: 'WD80EFAX' })],
      dense: [],
      sparse: [],
      limit: 10,
    });
    expect(items[0]).toMatchObject({ product_id: 'p8', match_type: 'identifier' });
    expect(items.map((i) => i.product_id)).not.toContain('p18');
  });
});

describe('finding 12: the result version covers evidence and source revisions', () => {
  it('same ids and match types, changed evidence -> new version', () => {
    const a = buildResultSet('q', {}, [{ product_id: 'p1', match_type: 'keyword', evidence: { engine_rank: 1, source_revision: '2026-11-13T10:00:00Z' } }]);
    const b = buildResultSet('q', {}, [{ product_id: 'p1', match_type: 'keyword', evidence: { engine_rank: 1, source_revision: '2026-11-14T10:00:00Z' } }]);
    const a2 = buildResultSet('q', {}, [{ product_id: 'p1', match_type: 'keyword', evidence: { source_revision: '2026-11-13T10:00:00Z', engine_rank: 1 } }]);
    expect(a.version).not.toBe(b.version);
    expect(a.version).toBe(a2.version); // key order does not matter
  });

  it('fusion carries the catalogue revision into evidence', async () => {
    const items = await fuseCandidates({ query: 'nas', filters: {}, engine: [fromCatalogue(mapCatalogueRow(EXPORT_DOC_DS923)!)], dense: [], sparse: [], limit: 5 });
    expect(items[0].evidence).toMatchObject({ source_revision: '2026-11-14T00:00:00Z' });
  });
});

// ---------------------------------------------------------------------------------------------
// Finding 3: session lease + atomic event claim + seq required for mutations
// ---------------------------------------------------------------------------------------------
function fakeGraph(impl: () => Promise<Partial<TurnStateT>>) {
  const invoke = vi.fn(async () => ({ final: 'ok', route_decision: { kind: 'search', via: 'rules' }, result_set: null, citations: [], degraded: [], llm_calls: [], timings: {}, ...(await impl()) }));
  return { graph: { invoke } as unknown as TurnDeps['graph'], invoke };
}

function turnDeps(graph: TurnDeps['graph']): TurnDeps {
  const cfg = testConfig();
  return {
    cfg,
    graph,
    rate: {
      check: async () => ({ allowed: true }),
    } as unknown as TurnDeps['rate'],
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800 }),
    semaphores: createSemaphores(redis),
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
  };
}
const claims: AssertionClaims = { sid: 'sess_turn_0001', consent: 'essential', trade_customer_id: null, exp: 0, nonce: 'n' };

describe('finding 3: turns are serialised per session and idempotent by event_id', () => {
  it('a concurrent turn on the same session is refused (busy) without running the graph', async () => {
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const g = fakeGraph(async () => {
      await gate;
      return {};
    });
    const d = turnDeps(g.graph);
    const first = runTurn(d, claims, { message: 'nas', event_id: 'ev_a' });
    await vi.waitFor(() => expect(g.invoke).toHaveBeenCalledTimes(1));
    const second = await runTurn(d, claims, { message: 'switch', event_id: 'ev_b' });
    const sameEvent = await runTurn(d, claims, { message: 'nas', event_id: 'ev_a' });
    expect(second).toEqual({ kind: 'busy' });
    expect(sameEvent).toEqual({ kind: 'busy' });
    release();
    expect((await first).kind).toBe('ok');
    expect(g.invoke).toHaveBeenCalledTimes(1);
    // the lease is released: the next turn runs
    expect((await runTurn(d, claims, { message: 'switch', event_id: 'ev_b' })).kind).toBe('ok');
    expect(g.invoke).toHaveBeenCalledTimes(2);
  });

  it('a duplicate event_id returns the stored outcome without executing', async () => {
    const g = fakeGraph(async () => ({ final: 'first answer' }));
    const d = turnDeps(g.graph);
    const a = await runTurn(d, claims, { message: 'nas', event_id: 'ev_dup' });
    const b = await runTurn(d, claims, { message: 'nas', event_id: 'ev_dup' });
    expect(g.invoke).toHaveBeenCalledTimes(1);
    if (a.kind !== 'ok' || b.kind !== 'ok') throw new Error('expected ok');
    expect(b.body).toMatchObject({ answer: 'first answer', correlation_id: a.body.correlation_id, seq: 1, duplicate: true });
    expect((await d.sessionLog.read(claims.sid)).length).toBe(1);
  });

  it('a failed turn releases its claim so a retry runs', async () => {
    let fail = true;
    const g = fakeGraph(async () => {
      if (fail) throw new Error('boom');
      return {};
    });
    const d = turnDeps(g.graph);
    await expect(runTurn(d, claims, { message: 'nas', event_id: 'ev_retry' })).rejects.toThrow('boom');
    fail = false;
    expect((await runTurn(d, claims, { message: 'nas', event_id: 'ev_retry' })).kind).toBe('ok');
    expect(g.invoke).toHaveBeenCalledTimes(2);
  });

  it('a filter change without last_seen_seq is refused before anything runs', async () => {
    const g = fakeGraph(async () => ({}));
    const d = turnDeps(g.graph);
    expect(await runTurn(d, claims, { message: 'nas', filters: { in_stock: true } })).toEqual({ kind: 'seq_required' });
    expect(g.invoke).not.toHaveBeenCalled();
    expect((await runTurn(d, claims, { message: 'nas', filters: { in_stock: true }, last_seen_seq: 0 })).kind).toBe('ok');
  });

  it('session log claims: claimed -> pending -> done; release drops only a pending claim', async () => {
    const log = createSessionLog(redis, { idleTtlSec: 60 });
    expect(await log.claimEvent('s1', 'e1')).toEqual({ status: 'claimed' });
    expect(await log.claimEvent('s1', 'e1')).toEqual({ status: 'pending' });
    await log.completeEvent('s1', 'e1', { answer: 'x' });
    await log.releaseEvent('s1', 'e1');
    expect(await log.claimEvent('s1', 'e1')).toEqual({ status: 'done', outcome: { answer: 'x' } });
    expect(await log.claimEvent('s1', 'e2')).toEqual({ status: 'claimed' });
    await log.releaseEvent('s1', 'e2');
    expect(await log.claimEvent('s1', 'e2')).toEqual({ status: 'claimed' });
    await log.erase('s1');
    expect(await log.claimEvent('s1', 'e1')).toEqual({ status: 'claimed' });
  });
});

describe('finding 5: semaphore renewal recomputes the key expiry', () => {
  it('a renewed lease keeps its slot after the original expiry', async () => {
    const s = createSemaphores(redis);
    const a = await s.acquire('turn:x', 1, 40, 'holder-a');
    expect(a).not.toBeNull();
    const renewed = await s.acquire('turn:x', 1, 60_000, 'holder-a');
    expect(renewed).not.toBeNull();
    expect(await redis.pttl('ea:sem:turn:x')).toBeGreaterThan(1_000);
    await new Promise((r) => setTimeout(r, 80)); // past the original 40 ms lease
    expect(await s.acquire('turn:x', 1, 60_000, 'holder-b')).toBeNull();
    expect(await s.count('turn:x')).toBe(1);
  });
});

// ---------------------------------------------------------------------------------------------
// Findings 4, 8, 10: graph
// ---------------------------------------------------------------------------------------------
const routeResult = (text: string, model = 'openai/gpt-oss-120b', attempts = 1): RouteResult => ({
  text, provider: 'groq', model, latencyMs: 5, tokensIn: 100, tokensOut: 20, fallbackUsed: false, attempts,
});
const WARRANTY = { url: 'https://envision-connect.com/terms-of-sale/', heading: 'Warranty', text: 'All products carry a one-year manufacturer warranty from the date of delivery.' };

function graphDeps(llm: LlmFn, over: Partial<GraphDeps> = {}): GraphDeps {
  const items = [{ product_id: 'p1', match_type: 'keyword' as const, evidence: {} }];
  return {
    cfg: testConfig(),
    guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 'test' },
    llm,
    spend: createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 }),
    search: async (q, f) => ({ resultSet: buildResultSet(q, f, items), degraded: [], texts: new Map([['p1', 'Netgear 24-port PoE switch']]) }),
    policySearch: async () => [WARRANTY],
    ...over,
  };
}
const runGraph = async (d: GraphDeps, message: string) =>
  (await buildGraph(d, new MemorySaver()).invoke(turnInput('corr', message), { configurable: { thread_id: 't' } })) as TurnStateT;

describe('finding 4: uncited policy answers are withheld', () => {
  it('reproduced case: one-year warranty extract vs an uncited "lifetime warranty" answer', async () => {
    const llm = vi.fn<LlmFn>(async (route) => (route === 'scoring' ? routeResult('policy', 'openai/gpt-oss-20b') : routeResult('All purchases have a lifetime warranty.')));
    const s = await runGraph(graphDeps(llm), 'how long is the warranty on what I buy from you?');
    expect(s.route_decision?.kind).toBe('policy');
    expect(s.final).not.toContain('lifetime');
    expect(s.final).toContain('one-year manufacturer warranty');
    expect(s.citations).toEqual([WARRANTY.url]);
    expect(s.degraded).toContain('policy_unverified');
  });

  it('a cited answer that quotes wording not in the chunk is withheld too', () => {
    expect(verifyPolicyAnswer(`It says "lifetime cover on every item" [${WARRANTY.url}]`, [WARRANTY]).ok).toBe(false);
    expect(verifyPolicyAnswer(`It says "one-year manufacturer warranty" [${WARRANTY.url}]`, [WARRANTY])).toEqual({ ok: true, citations: [WARRANTY.url] });
    expect(verifyPolicyAnswer('One year [https://elsewhere.test/]', [WARRANTY]).ok).toBe(false);
  });

  it('no usable chunk -> handoff message', () => {
    expect(policyFallback([]).citations).toEqual([]);
    expect(policyFallback([]).draft).toMatch(/ask us directly/);
  });
});

describe('finding 10: policy intents are recognised before the short-keyword rule', () => {
  it('returns policy / delivery terms route to policy; product keywords stay search', () => {
    expect(ruleRoute('returns policy', false)).toBe('policy');
    expect(ruleRoute('delivery terms', false)).toBe('policy');
    expect(ruleRoute('warranty', false)).toBe('policy');
    expect(ruleRoute('24 port poe switch', false)).toBe('search');
    expect(ruleRoute('direct attach cable', false)).toBe('search');
    expect(ruleRoute('exchange server licence', false)).toBe('search');
    expect(ruleRoute('WD80EFAX warranty', false)).toBe('search'); // identifiers win
    expect(policyIntent('Returns?')).toBe('returns');
    expect(policyIntent('evaporator')).toBeNull();
  });

  it('a short policy query reaches the policy node with no router call', async () => {
    const llm = vi.fn<LlmFn>(async () => routeResult(`Within one year: "one-year manufacturer warranty" [${WARRANTY.url}]`));
    const s = await runGraph(graphDeps(llm), 'returns policy');
    expect(s.route_decision).toEqual({ kind: 'policy', via: 'rules' });
    expect(llm.mock.calls.map((c) => c[0])).toEqual(['chat']);
    expect(s.citations).toEqual([WARRANTY.url]);
    expect(s.final).toBe(`Our published policy says: "${WARRANTY.text}" [${WARRANTY.url}]`);
  });
});

describe('finding 8: per-turn channels are reset on a checkpointed thread', () => {
  it('turn 2 carries none of turn 1 llm_calls or timings', async () => {
    const llm = vi.fn<LlmFn>(async (route) => (route === 'scoring' ? routeResult('policy', 'openai/gpt-oss-20b') : routeResult(`ok [${WARRANTY.url}]`)));
    const g = buildGraph(graphDeps(llm), new MemorySaver());
    const s1 = (await g.invoke(turnInput('c1', 'how long is the warranty on what I buy from you?'), { configurable: { thread_id: 't' } })) as TurnStateT;
    expect(s1.llm_calls.map((c) => c.node)).toEqual(['route', 'policy']);
    expect(Object.keys(s1.timings)).toContain('policy');
    const s2 = (await g.invoke(turnInput('c2', 'WD80EFAX'), { configurable: { thread_id: 't' } })) as TurnStateT;
    expect(s2.llm_calls).toEqual([]);
    expect(Object.keys(s2.timings).sort()).toEqual(['guard_in', 'guard_out', 'route', 'search']);
  });
});

// ---------------------------------------------------------------------------------------------
// Finding 7: sizing and settlement
// ---------------------------------------------------------------------------------------------
describe('finding 7: worst case covers SDK retries, byte token bound, explicit caps', () => {
  afterEach(() => markProviderCallHookInstalled(false));

  it('every router attempt is sized as 1 + AI SDK default retries requests', () => {
    const w = worstCaseForRoute(testConfig(), 'chat', 'sys', 'x'.repeat(1000), 800);
    expect(w.requests).toBe(w.attempts * (1 + AI_SDK_DEFAULT_RETRIES));
  });

  it('token bound is UTF-8 bytes plus template overhead (never below the byte count)', () => {
    expect(tokenUpperBound('abc')).toBe(3 + 64);
    expect(tokenUpperBound('\u00e9\u00e9')).toBe(4 + 64);
    expect(tokenUpperBound('a', 'b')).toBe(2 + 64);
  });

  it('the guard request carries max_tokens and the reservation is sized on it', async () => {
    let body: Record<string, unknown> = {};
    const fetchFn = (async (_u: unknown, init?: RequestInit) => {
      body = JSON.parse(String(init?.body));
      return jsonResponse({ choices: [{ message: { content: '0.01' } }] });
    }) as typeof fetch;
    await promptGuardGroqScorer({ model: 'meta-llama/llama-prompt-guard-2-86m', threshold: 0.5, apiKey: 'test', fetchFn }).classify('hello', 'input');
    expect(body.max_tokens).toBe(GUARD_MAX_OUTPUT_TOKENS);
    const cfg = testConfig({ ENVISION_GUARD_SCORER: 'prompt-guard' });
    expect(worstCaseForGuard(cfg, 'hello')).toBeCloseTo(((5 + 64) * 0.04 + GUARD_MAX_OUTPUT_TOKENS * 0.04) / 1e6, 12);
  });

  it('hidden SDK retries (more than one HTTP request) settle at the worst case', async () => {
    markProviderCallHookInstalled(true);
    const run = async (requests: number) => {
      await redis.flushall();
      const spend = createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 });
      const llm = vi.fn<LlmFn>(async () => {
        for (let i = 0; i < requests; i++) noteProviderCall();
        return routeResult(`ok [${WARRANTY.url}]`);
      });
      await runGraph(graphDeps(llm, { spend }), 'returns policy');
      return (await spend.totals()).committedMicros;
    };
    const clean = await run(1);
    const retried = await run(3);
    expect(clean).toBeGreaterThan(0);
    expect(retried).toBeGreaterThan(clean * 100);
  });
});

// ---------------------------------------------------------------------------------------------
// Finding 6: paid retrieval inside reservations; unfunded -> engine-only
// ---------------------------------------------------------------------------------------------
function qdrantCtx() {
  const calls: string[] = [];
  const fetchFn = (async (input: RequestInfo | URL) => {
    calls.push(new URL(String(input)).pathname);
    return jsonResponse({ result: { points: [] } });
  }) as typeof fetch;
  return { calls, ctx: { url: 'https://qdrant.test', apiKey: 'k', tenantId: 'envision-connect', fetchFn } as QdrantContext };
}
const engineOnly: CatalogueClient = {
  search: async () => [mapCatalogueRow(EXPORT_DOC_DS923)!, mapCatalogueRow({ ...EXPORT_DOC_HP62, title: 'HP 62XL nas' })!] as CatalogueProduct[],
  exportPage: async () => ({ items: [], hasMore: false }),
};
const paidEmbedder = (): DenseEmbedder & { embed: ReturnType<typeof vi.fn> } =>
  ({ name: 'voyage:voyage-3.5-lite', dim: 4, embed: vi.fn(async () => [1, 0, 0, 0]) }) as never;
const paidReranker = (): RerankScorer & { score: ReturnType<typeof vi.fn> } => ({ name: 'jina-test', score: vi.fn(async (_q: string, docs: string[]) => docs.map(() => 0.5)) }) as never;

describe('finding 6: Voyage embeddings and remote rerank are reserved and settled', () => {
  const products = collectionSpecs(4, 3).envision_products;

  it('funded: the embedding and rerank run inside reservations that are settled', async () => {
    const q = qdrantCtx();
    const spend = createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 });
    const embedder = paidEmbedder();
    const reranker = paidReranker();
    const r = await runSearch({ catalogue: engineOnly, qdrant: q.ctx, products, queryEmbedder: embedder, reranker, funding: createRetrievalFunding(spend) }, 'nas', {});
    expect(embedder.embed).toHaveBeenCalledTimes(1);
    expect(reranker.score).toHaveBeenCalledTimes(1);
    expect(q.calls.some((p) => p.endsWith('/points/query'))).toBe(true);
    const t = await spend.totals();
    expect(t.reservedMicros).toBe(0);
    expect(t.committedMicros).toBeGreaterThan(0);
    expect(r.degraded).toEqual([]);
  });

  it('ceiling reached: engine-only, no embedding, no Qdrant leg, no rerank', async () => {
    const q = qdrantCtx();
    const spend = createSpendReservations(redis, { ceilingUsd: 0.000001, reservationTtlSec: 60 });
    const embedder = paidEmbedder();
    const reranker = paidReranker();
    const r = await runSearch({ catalogue: engineOnly, qdrant: q.ctx, products, queryEmbedder: embedder, reranker, funding: createRetrievalFunding(spend) }, 'nas', {});
    expect(embedder.embed).not.toHaveBeenCalled();
    expect(reranker.score).not.toHaveBeenCalled();
    expect(q.calls).toEqual([]);
    expect(r.degraded).toContain('semantic_unfunded');
    expect(r.resultSet.items.map((i) => i.product_id)).toEqual(['11', '70039']);
  });

  it('Redis down or no funding at all: engine-only, no paid call', async () => {
    for (const funding of [createRetrievalFunding(createSpendReservations(deadRedis(), { ceilingUsd: 5, reservationTtlSec: 60 })), undefined]) {
      const q = qdrantCtx();
      const embedder = paidEmbedder();
      const reranker = paidReranker();
      const r = await runSearch({ catalogue: engineOnly, qdrant: q.ctx, products, queryEmbedder: embedder, reranker, funding }, 'nas', {});
      expect(embedder.embed).not.toHaveBeenCalled();
      expect(reranker.score).not.toHaveBeenCalled();
      expect(q.calls).toEqual([]);
      expect(r.degraded).toContain('semantic_unfunded');
    }
  });

  it('the free deterministic embedder needs no funding', async () => {
    const q = qdrantCtx();
    const r = await runSearch({ catalogue: engineOnly, qdrant: q.ctx, products: collectionSpecs(deterministicEmbedder.dim, 3).envision_products, queryEmbedder: deterministicEmbedder }, 'nas', {});
    expect(r.degraded).not.toContain('semantic_unfunded');
    expect(q.calls.some((p) => p.endsWith('/points/query'))).toBe(true);
  });
});

// ---------------------------------------------------------------------------------------------
// Finding 9: generation-based reconciliation through the evidence store
// ---------------------------------------------------------------------------------------------
function reconcileQdrant(stale: string[]) {
  const calls: Array<{ path: string; body: Record<string, any> | null }> = [];
  let remaining = [...stale];
  const fetchFn = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = new URL(String(input)).pathname;
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : null;
    calls.push({ path, body });
    if ((init?.method ?? 'GET') === 'GET') return jsonResponse({}, 200);
    if (path.endsWith('/points/scroll')) {
      const page = remaining.slice(0, 1);
      return jsonResponse({ result: { points: page.map((id) => ({ id, payload: { tenant_id: 'envision-connect', product_id: id, kind: 'description', source: 's', summary: '' } })) } });
    }
    if (path.endsWith('/points/delete')) {
      remaining = remaining.filter((id) => !(body.points as string[]).includes(id));
      return jsonResponse({ result: true });
    }
    return jsonResponse({ result: true });
  }) as typeof fetch;
  return { calls, ctx: { url: 'https://qdrant.test', apiKey: 'k', tenantId: 'envision-connect', fetchFn } as QdrantContext };
}

describe('finding 9: obsolete knowledge is deleted after a successful full run', () => {
  const specs = collectionSpecs(deterministicEmbedder.dim, 3);
  const catalogue = (hasMore: boolean): CatalogueClient => ({
    search: async () => [],
    exportPage: async () => ({ items: [mapCatalogueRow(EXPORT_DOC_HP62)!], hasMore }),
  });

  it('products: points are tagged with the generation; older ones (withdrawn products) are deleted', async () => {
    const q = reconcileQdrant(['old-a', 'old-b']);
    const r = await ingestCatalogue({ ctx: q.ctx, spec: specs.envision_products, catalogue: catalogue(false), embedder: deterministicEmbedder, embedModel: 'det', generation: 'g-test' });
    expect(r).toMatchObject({ generation: 'g-test', reconciled: true, deleted: 2, points: 1 });
    const upsert = q.calls.find((c) => c.path.endsWith('/points') && c.body?.points)!;
    expect(upsert.body!.points[0].payload.metadata).toMatchObject({ ingest_generation: 'g-test', price_band: '10-25', category_path: 'Printing > Ink' });
    const scroll = q.calls.find((c) => c.path.endsWith('/points/scroll'))!;
    expect(scroll.body!.filter.must).toEqual([{ key: 'tenant_id', match: { value: 'envision-connect' } }]);
    expect(scroll.body!.filter.must_not).toEqual([{ key: 'metadata.ingest_generation', match: { value: 'g-test' } }]);
    expect(q.calls.filter((c) => c.path.endsWith('/points/delete')).map((c) => c.body!.points)).toEqual([['old-a'], ['old-b']]);
  });

  it('a partial run (max_pages cap) deletes nothing', async () => {
    const q = reconcileQdrant(['old-a']);
    const r = await ingestCatalogue({ ctx: q.ctx, spec: specs.envision_products, catalogue: catalogue(true), embedder: deterministicEmbedder, embedModel: 'det', maxPages: 1 });
    expect(r).toMatchObject({ reconciled: false, reconcile_skipped: 'partial_run', deleted: 0 });
    expect(q.calls.some((c) => c.path.endsWith('/points/delete') || c.path.endsWith('/points/scroll'))).toBe(false);
  });

  it('policies: superseded chunks are deleted; reconcile:false only upserts', async () => {
    const q = reconcileQdrant(['old-chunk']);
    const page = { url: 'https://envision-connect.com/terms-of-sale/', title: 'Terms', text: 'Warranty\nOne year.', updated_at: '2026-11-14' };
    expect(await ingestPolicies({ ctx: q.ctx, spec: specs.envision_policies, pages: [page], embedder: deterministicEmbedder, embedModel: 'det', reconcile: false })).toMatchObject({ reconciled: false, reconcile_skipped: 'disabled' });
    expect(await ingestPolicies({ ctx: q.ctx, spec: specs.envision_policies, pages: [page], embedder: deterministicEmbedder, embedModel: 'det' })).toMatchObject({ reconciled: true, deleted: 1 });
  });
});

// ---------------------------------------------------------------------------------------------
// Finding 11: host logging boundary
// ---------------------------------------------------------------------------------------------
describe('finding 11: logs carry allowlisted codes, never raw exception text', () => {
  it('the router failure line (multi-llm-router.ts:435 shape) is sanitised', () => {
    const lines: unknown[][] = [];
    const sink = { log: () => undefined, info: () => undefined, warn: (...a: unknown[]) => lines.push(a), error: () => undefined, debug: () => undefined };
    installSafeConsole(sink);
    sink.warn('[Multi-LLM Router] groq/openai/gpt-oss-120b attempt 1 failed:', 'Groq 401: invalid key gsk_abcdef0123456789 for user a@b.com');
    sink.warn('[envision-assistant] degraded boot', new Error('connect ECONNREFUSED redis://default:hunter2@redis.internal:6379'));
    sink.warn('token Bearer abcdefghijklmnop in redis://user:pw@host:6379/0?password=x');
    const out = JSON.stringify(lines);
    expect(lines[0]).toEqual(['[Multi-LLM Router] groq/openai/gpt-oss-120b attempt 1 failed:', 'code=http_401']);
    expect(lines[1]).toEqual(['[envision-assistant] degraded boot', 'code=network']);
    for (const secret of ['gsk_', 'hunter2', 'a@b.com', 'abcdefghijklmnop', ':pw@']) expect(out).not.toContain(secret);
  });

  it('error codes come only from the allowlist', () => {
    expect(errorCode(new Error('The operation was aborted due to timeout'))).toBe('timeout');
    expect(errorCode(new Error('Groq 429 too many'))).toBe('rate_limited');
    expect(errorCode(new Error('egress_blocked:evil.test'))).toBe('egress_blocked');
    expect(errorCode(new Error('something odd: secret-value-123'))).toBe('error');
    expect(sanitiseLogArgs(['x', { a: 1 }, 3])).toEqual(['x', '[object]', 3]);
  });
});
