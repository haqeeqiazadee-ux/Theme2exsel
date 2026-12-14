// Codex C1 R1 #11: get_product and catalogue_search run through the same scopeGate boundary as the
// other tools. scopeGate is wrapped (not replaced) to record every action it is asked about.
import { describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { patternGuardScorer } from '@/lib/ai/safety/guard';

const gated: string[] = [];
vi.mock('../../../packages/exsel-scope-manifest/src/scope-gate', async (orig) => {
  const real = await orig<typeof import('../../../packages/exsel-scope-manifest/src/scope-gate')>();
  return { ...real, scopeGate: (req: Parameters<typeof real.scopeGate>[0]) => (gated.push(req.action), real.scopeGate(req)) };
});

const { buildGraph, turnInput } = await import('../src/graph');
const { buildResultSet } = await import('../src/knowledge/result-contract');
const { createSpendReservations } = await import('../src/redis/spend-reservation');
const { mockRedis, testConfig } = await import('./helpers');

describe('read tools behind scopeGate', () => {
  it('a search turn gates catalogue_search; a quote action gates get_product', async () => {
    const redis = await mockRedis();
    const search = vi.fn(async (q: string) => ({ resultSet: buildResultSet(q, {}, [{ product_id: '101', match_type: 'keyword' as const, evidence: {} }]), degraded: [] }));
    const getProduct = vi.fn(async (id: string) => ({ product_id: id, title: 'HP 62XL', gtin14: '00888793184417' }));
    const g = buildGraph(
      {
        cfg: testConfig(),
        guard: { input: patternGuardScorer, output: patternGuardScorer, reason: 't' },
        llm: async () => {
          throw new Error('no');
        },
        spend: createSpendReservations(redis, { ceilingUsd: 1, reservationTtlSec: 60 }),
        search,
        policySearch: async () => [],
        tools: { cartSecret: 's', cartTtlSec: 600, getProduct },
      },
      new MemorySaver(),
    );
    const viewer = { sid: 'sess_gate_000000001', trade_customer_id: null };
    await g.invoke(turnInput('c1', 'netgear switch', { viewer }), { configurable: { thread_id: 'g1' } });
    expect(gated).toContain('catalogue_search');
    expect(search).toHaveBeenCalled();
    gated.length = 0;
    await g.invoke(turnInput('c2', '', { viewer, action: { tool: 'request_quote', product_id: '101', qty: 1 } }), { configurable: { thread_id: 'g2' } });
    expect(gated).toEqual(expect.arrayContaining(['request_quote', 'get_product']));
    expect(getProduct).toHaveBeenCalledWith('101');
  });
});
