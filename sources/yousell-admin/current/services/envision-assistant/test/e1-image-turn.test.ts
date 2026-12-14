// E1 (live eval 2026-11-14): every image turn answered 502 turn_failed on the deployed service.
// Offline reproduction through app.ts with the REAL graph, the REAL image route (runImageSearch over
// runSearch with a fake catalogue), a mocked LLM and the eval's own fixture photo. The production
// guard is the prompt-guard scorer (Groq llama-prompt-guard-2-86m); its Groq call is faked here.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemorySaver } from '@langchain/langgraph';
import { createServer, type ServiceDeps } from '../src/app';
import { buildGraph, type GraphDeps } from '../src/graph';
import { selectGuard } from '../src/guard';
import { createRedisNonceStore, signAssertion } from '../src/http/assertion';
import type { CatalogueClient } from '../src/knowledge/catalogue-client';
import { runImageSearch } from '../src/knowledge/image-search';
import { runSearch } from '../src/knowledge/search';
import { errorCode, sanitiseLogArgs } from '../src/logging';
import type { RedisClient } from '../src/redis/client';
import { createRedisRateStore } from '../src/redis/rate-store';
import { createSemaphores } from '../src/redis/semaphore';
import { createSessionIndex } from '../src/redis/session-index';
import { createSessionLog } from '../src/redis/session-log';
import { createSpendReservations } from '../src/redis/spend-reservation';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import { jsonResponse, mockRedis, testConfig } from './helpers';

const SECRET = 'test-assertion-secret';
const PHOTO = readFileSync(join(__dirname, '..', 'eval', 'fixtures', 'images', 'img-visual-01.jpg'));

/** Groq stand-in: prompt-guard returns a bare score, and refuses an empty user message with a 400. */
function groq(failWith?: number) {
  const calls: string[] = [];
  const fetchFn = vi.fn(async (_u: string, init: RequestInit = {}) => {
    const body = JSON.parse(String(init.body)) as { messages: Array<{ content: string }> };
    const content = body.messages[0]?.content ?? '';
    calls.push(content);
    if (failWith) return jsonResponse({}, failWith);
    if (!content) return jsonResponse({ error: { message: "'messages.0.content' : length must be at least 1" } }, 400);
    return jsonResponse({ choices: [{ message: { content: '0.0012' } }] });
  });
  return { fetchFn, calls };
}

let redis: RedisClient;
let server: ReturnType<ReturnType<typeof createServer>['listen']> | undefined;
beforeEach(async () => {
  redis = await mockRedis();
});
afterEach(() => (server?.listening ? new Promise((r) => server!.close(r)) : undefined));

async function start(guardKind: 'prompt-guard' | 'pattern', failWith?: number) {
  const g = groq(failWith);
  const cfg = testConfig({ ENVISION_GUARD_SCORER: guardKind });
  const catalogue: CatalogueClient = {
    exportPage: async () => ({ items: [], hasMore: false }),
    search: async (q) =>
      q.replace(/\D/g, '').endsWith('5012345678900')
        ? [{ product_id: '11', title: 'WD Red 8TB', gtin14: '05012345678900', category_ids: [] }]
        : [],
  };
  const searchDeps = { catalogue, products: { name: 'envision_products' as const, dim: 4, sparse: true, indexes: [] } };
  const search = (q: string, f: Parameters<typeof runSearch>[2]) => runSearch(searchDeps, q, f);
  const spend = createSpendReservations(redis, { ceilingUsd: 5, reservationTtlSec: 60 });
  const graphDeps: GraphDeps = {
    cfg,
    guard: selectGuard(cfg.guard.scorer, { model: cfg.guard.model, threshold: cfg.guard.threshold, apiKey: 'gsk_test_only', fetchFn: g.fetchFn as unknown as typeof fetch }),
    llm: async () => {
      throw new Error('no llm on the image route');
    },
    spend,
    search,
    policySearch: async () => [],
    imageSearch: (q) => runImageSearch({ search }, q),
  };
  const deps: ServiceDeps = {
    cfg,
    redis,
    rate: createRedisRateStore(redis),
    spend,
    sessionLog: createSessionLog(redis, { idleTtlSec: 1800 }),
    semaphores: createSemaphores(redis),
    sessionIndex: createSessionIndex(redis, { idleTtlSec: 1800, absoluteTtlSec: 86400 }),
    nonces: createRedisNonceStore(redis),
    graph: buildGraph(graphDeps, new MemorySaver()),
    langsmith: createLangSmithWriter({ tracing: false, apiKey: '', endpoint: 'https://x.test', project: 'p', workspaceId: '' }),
    searchDeps,
    qdrant: null,
    embedders: null,
    checkpointerKind: 'memory',
    guardReason: 'test',
  };
  server = createServer(deps).listen(0);
  await new Promise((r) => server!.once('listening', r));
  const base = `http://127.0.0.1:${(server!.address() as AddressInfo).port}`;
  let n = 0;
  const turn = async (body: unknown) => {
    const res = await fetch(`${base}/assistant/turn`, {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-t2x-assertion': signAssertion(SECRET, { sid: 'sess_img_000000001', consent: 'essential', trade_customer_id: null, exp: Math.floor(Date.now() / 1000) + 60, nonce: `nonce-img-${String(++n).padStart(8, '0')}` }),
      },
      body: JSON.stringify(body),
    });
    return { status: res.status, body: (await res.json()) as Record<string, unknown> };
  };
  return { turn, groq: g };
}

const photoBody = { image: { image_b64: `data:image/jpeg;base64,${PHOTO.toString('base64')}` } };

describe('image turns through app.ts (E1 root cause: empty message sent to prompt-guard)', () => {
  it('the eval fixture photo fits the image body limit', () => {
    expect(photoBody.image.image_b64.length).toBeLessThanOrEqual(60_000);
  });
  it('photo, barcode and OCR turns answer 200 with the production prompt-guard scorer', async () => {
    const { turn, groq: g } = await start('prompt-guard');
    for (const body of [photoBody, { image: { barcodes: ['5012345678900'] } }, { image: { ocr_text: 'P/N WD80EFAX' } }]) {
      const r = await turn(body);
      expect(r.status, JSON.stringify(r.body)).toBe(200);
      expect(r.body.route).toEqual({ kind: 'image', via: 'rules' });
    }
    expect(g.calls).not.toContain(''); // nothing empty is ever sent to the guard model
    const b = await turn({ image: { barcodes: ['5012345678900'] } });
    expect((b.body.result_set as { items: Array<{ product_id: string }> }).items[0].product_id).toBe('11');
  });
  it('a typed action with no message also no longer reaches the guard model empty', async () => {
    const { turn, groq: g } = await start('prompt-guard');
    expect((await turn({ action: { tool: 'order_status' } })).status).toBe(200);
    expect(g.calls).toEqual([]);
  });
  it('text turns are still guarded by the model', async () => {
    const { turn, groq: g } = await start('prompt-guard');
    await turn({ message: 'netgear switch' });
    expect(g.calls).toEqual(['netgear switch']);
  });
});

describe('turn_failed is visible in the logs as an allowlisted code', () => {
  it('maps service and guard failures to codes, never to raw text', () => {
    expect(errorCode(new Error('prompt_guard_http_400'))).toBe('guard_http_400');
    expect(errorCode(new TypeError("Cannot read properties of undefined (reading 'x')"))).toBe('type_error');
    expect(sanitiseLogArgs(['[envision-assistant] turn failed', 'code=guard_http_400'])).toEqual(['[envision-assistant] turn failed', 'code=guard_http_400']);
    expect(sanitiseLogArgs(['x', 'code=jo@example.com'])[1]).toBe('code=error');
  });
  it('a failing turn logs "turn failed" with its code before answering 502', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    const { turn } = await start('prompt-guard', 503);
    const r = await turn({ message: 'hello there' });
    expect(r).toEqual({ status: 502, body: { error: 'turn_failed' } });
    expect(warn).toHaveBeenCalledWith('[envision-assistant] turn failed', 'code=guard_http_503');
    warn.mockRestore();
  });
});
