import type { AddressInfo } from 'node:net';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { createServer, type ServiceDeps } from '../src/app';
import { createRedisNonceStore, signAssertion } from '../src/http/assertion';
import { createRedisRateStore } from '../src/redis/rate-store';
import { createLangSmithWriter } from '../src/tracing/langsmith';
import * as langfuse from '../src/tracing/langfuse';
import { redactForTrace } from '../src/tracing/redact';
import { currentTurnContext } from '../src/turn-context';
import { createMediaDeps } from '../src/media';
import { mockRedis, testConfig } from './helpers';

let server: ReturnType<ReturnType<typeof createServer>['listen']> | undefined;
let base: string;
let deps: ServiceDeps;
let nonce = 0;
const valid = { kind: 'audio', mime: 'audio/webm', data_b64: Buffer.from('PRIVATE_AUDIO_BYTES').toString('base64') };
const transcript = 'PRIVATE_TRANSCRIPT';
const transcribe = vi.fn(async (_audio: Uint8Array, _mime: string) => ({ text: transcript }));

beforeEach(async () => {
  const redis = await mockRedis();
  transcribe.mockReset().mockResolvedValue({ text: transcript });
  deps = {
    cfg: testConfig(), redis, rate: createRedisRateStore(redis), nonces: createRedisNonceStore(redis),
    spend: null, sessionLog: null, semaphores: null, graph: null,
    langsmith: createLangSmithWriter({ tracing: true, apiKey: 'fake', endpoint: 'https://unused.test', project: 'p', workspaceId: 'w' }),
    searchDeps: { products: { name: 'envision_products', dim: 4, sparse: true, indexes: [] } },
    qdrant: null, embedders: null, checkpointerKind: 'none', guardReason: 'test', media: { transcribe },
  };
});
afterEach(async () => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  if (server) await new Promise<void>((resolve) => { server!.close(() => resolve()); server!.closeAllConnections(); });
  server = undefined;
  await deps.redis?.quit();
});
async function start(over: Partial<ServiceDeps> = {}) {
  deps = { ...deps, ...over };
  server = createServer(deps).listen(0, '127.0.0.1');
  await new Promise((resolve) => server!.once('listening', resolve));
  base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}
function post(body: unknown = valid, path = '/assistant/media', auth = true, sid = 'sess_media_00000001') {
  return fetch(base + path, { method: 'POST', headers: {
    'content-type': 'application/json',
    ...(auth ? { 'x-t2x-assertion': signAssertion(deps.cfg.assertionSecret, {
      sid, consent: 'essential', trade_customer_id: null, exp: Math.floor(Date.now() / 1000) + 60,
      nonce: `nonce_media_${String(++nonce).padStart(12, '0')}`,
    }) } : {}),
  }, body: JSON.stringify(body) });
}

describe('F1 media HTTP', () => {
  it('requires an assertion; preserves auth store unavailable behaviour', async () => {
    await start();
    expect((await post(valid, undefined, false)).status).toBe(401);
    expect(transcribe).not.toHaveBeenCalled();
  });
  it('returns 503 when assertion verification is unavailable', async () => {
    await start({ nonces: null });
    const r = await post();
    expect(r.status).toBe(503);
    expect(await r.json()).toEqual({ error: 'ai_unavailable', fallback: 'plain_search' });
  });
  it.each([
    { ...valid, extra: true }, { ...valid, kind: 'image' }, { ...valid, mime: 'image/png' },
    { ...valid, data_b64: '!!!!' }, { ...valid, data_b64: '' },
    { ...valid, data_b64: 'A'.repeat(1_400_004) },
    { ...valid, data_b64: Buffer.alloc(1_000_001).toString('base64') },
    { ...valid, data_b64: 'YQ' }, { ...valid, data_b64: 'YR==' },
  ])('rejects invalid strict body %#', async (body) => {
    await start();
    const r = await post(body);
    expect(r.status).toBe(400);
    expect(await r.json()).toEqual({ error: 'invalid_body' });
    expect(transcribe).not.toHaveBeenCalled();
  });
  it('accepts codecs and forwards only the base mime; collapses and caps text', async () => {
    transcribe.mockResolvedValue({ text: `  hello\n\t ${'x'.repeat(600)}  ` });
    await start();
    const r = await post({ ...valid, mime: 'audio/webm;codecs=opus' });
    expect(r.status).toBe(200);
    expect(await r.json()).toEqual({ kind: 'audio', text: `hello ${'x'.repeat(600)}`.slice(0, 500) });
    expect(transcribe).toHaveBeenCalledWith(Buffer.from('PRIVATE_AUDIO_BYTES'), 'audio/webm');
  });
  it.each(['audio/ogg', 'audio/mp4', 'audio/mpeg', 'audio/wav'])('accepts %s and an empty transcript', async (mime) => {
    transcribe.mockResolvedValue({ text: ' \n ' });
    await start();
    const r = await post({ ...valid, mime });
    expect(await r.json()).toEqual({ kind: 'audio', text: '' });
  });
  it('is unavailable without media deps and health reports false', async () => {
    await start({ media: null });
    const r = await post();
    expect(r.status).toBe(503);
    expect(await r.json()).toEqual({ error: 'media_unavailable' });
    expect((await (await fetch(base + '/health')).json()).media).toBe(false);
  });
  it('health reports usable media', async () => {
    await start();
    expect((await (await fetch(base + '/health')).json()).media).toBe(true);
  });
  it('fails closed when the rate store fails', async () => {
    await start({ rate: { check: async () => { throw new Error('redis down'); } } });
    expect((await post()).status).toBe(503);
    expect(transcribe).not.toHaveBeenCalled();
  });
  it('returns 502 and logs only an allowlisted code', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    transcribe.mockRejectedValue(new Error(`${transcript} PRIVATE_AUDIO_BYTES`));
    await start();
    const r = await post();
    expect(r.status).toBe(502);
    expect(await r.json()).toEqual({ error: 'media_failed' });
    expect(warn).toHaveBeenCalledWith('[envision-assistant] media failed', 'code=error');
  });
  it('withholds malformed and over-limit media parser errors from console', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {});
    await start();
    for (const body of [`{"data_b64":"${valid.data_b64}" INVALID}`, JSON.stringify({ ...valid, data_b64: 'A'.repeat(2_100_000) })]) {
      const r = await fetch(base + '/assistant/media', { method: 'POST', headers: { 'content-type': 'application/json' }, body });
      expect([400, 413]).toContain(r.status);
      expect(await r.json()).toEqual({ error: 'invalid_body' });
    }
    expect(error).not.toHaveBeenCalled();
  });
  it('times out at 20 seconds and aborts the egress context', async () => {
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    let signal: AbortSignal | undefined;
    let entered!: () => void;
    const ready = new Promise<void>((r) => { entered = r; });
    transcribe.mockImplementation(() => {
      signal = currentTurnContext()?.signal;
      entered();
      return new Promise(() => {});
    });
    await start();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    const pending = post();
    await ready;
    await vi.advanceTimersByTimeAsync(20_000);
    const r = await pending;
    expect(r.status).toBe(504);
    expect(await r.json()).toEqual({ error: 'media_timeout' });
    expect(signal?.aborted).toBe(true);
  });
  it('limits the seventh request per session with Retry-After', async () => {
    await start();
    for (let i = 0; i < 6; i++) expect((await post()).status).toBe(200);
    const r = await post();
    expect(r.status).toBe(429);
    expect(Number(r.headers.get('retry-after'))).toBeGreaterThan(0);
    expect(await r.json()).toEqual({ error: 'rate_limited', reason: 'per_minute' });
    expect((await post(valid, undefined, true, 'sess_other_00000001')).status).toBe(200);
    expect(transcribe).toHaveBeenCalledTimes(7);
  });
  it('honours configured hourly and daily counters', async () => {
    await start({ cfg: testConfig({ ENVISION_MEDIA_PER_HOUR: '1' }) });
    expect((await post()).status).toBe(200);
    expect(await (await post()).json()).toEqual({ error: 'rate_limited', reason: 'per_hour' });
  });
  it('records media calls against the existing daily turn allowance', async () => {
    await start({ cfg: testConfig({ ENVISION_TURNS_PER_SESSION: '1' }) });
    expect((await post()).status).toBe(200);
    expect(await (await post()).json()).toEqual({ error: 'rate_limited', reason: 'per_day' });
  });
  it('keeps the turn limit at 256kb while accepting 1.3MB media JSON', async () => {
    await start();
    expect((await post({ message: 'x'.repeat(300_000) }, '/assistant/turn')).status).toBe(413);
    const r = await post({ ...valid, data_b64: Buffer.alloc(975_000, 1).toString('base64') });
    expect(r.status).toBe(200);
    expect(transcribe.mock.calls[0][0].length).toBe(975_000);
  });
  it('never sends audio or transcripts to console, Redis, LangSmith, Langfuse or a guard model', async () => {
    const logs = ['log', 'info', 'warn', 'error', 'debug'].map((level) => vi.spyOn(console, level as 'log').mockImplementation(() => {}));
    const writer = vi.spyOn(deps.langsmith, 'writeTurn');
    const lf = vi.spyOn(langfuse, 'exportTurnToLangfuse');
    const outbound = vi.fn();
    await start({ fetchFn: outbound as unknown as typeof fetch });
    expect((await post()).status).toBe(200);
    transcribe.mockRejectedValue(new Error(transcript));
    expect((await post()).status).toBe(502);
    expect(writer).not.toHaveBeenCalled();
    expect(lf).not.toHaveBeenCalled();
    expect(outbound).not.toHaveBeenCalled();
    const captured = JSON.stringify(logs.flatMap((s) => s.mock.calls));
    for (const secret of [transcript, valid.data_b64, 'PRIVATE_AUDIO_BYTES']) expect(captured).not.toContain(secret);
    const keys = await deps.redis!.keys('*');
    const stored = JSON.stringify(await Promise.all(keys.map(async (key) => [key,
      await deps.redis!.type(key) === 'zset' ? await deps.redis!.zrange(key, 0, -1, 'WITHSCORES') : await deps.redis!.get(key),
    ])));
    for (const secret of [transcript, valid.data_b64, 'PRIVATE_AUDIO_BYTES']) expect(stored).not.toContain(secret);
    expect(keys.every((k) => /nonce|rate/.test(k))).toBe(true);
  });
});

describe('F1 pattern name redaction', () => {
  it.each([
    ['my name is Jane Doe.', 'my name is [NAME].'], ["my name's Jane", "my name's [NAME]"],
    ['I am Jane from Leeds', 'I am [NAME] from Leeds'], ["I'm Jane at Acme", "I'm [NAME] at Acme"],
    ['this is Jane calling', 'this is [NAME] calling'], ['This is Jane speaking', 'This is [NAME] speaking'],
    ['this is Jane here', 'this is [NAME] here'], ['this is Jane.', 'this is [NAME].'],
    ['name: Jane Doe', 'name: [NAME]'], ['regards, Jane Doe', 'regards, [NAME]'],
    ['thanks, Jane', 'thanks, [NAME]'], ['cheers, Jane', 'cheers, [NAME]'],
    ['best, Jane', 'best, [NAME]'], ['kind regards Jane', 'kind regards [NAME]'],
    ['Hi\nfrom Jane Doe', 'Hi\nfrom [NAME]'], ["my name is Élodie O’Neil-Smith.", 'my name is [NAME].'],
    ['I am Jean Luc Picard.', 'I am [NAME].'],
    ['my name is Jane and I need help', 'my name is [NAME] and I need help'],
  ])('redacts %s', (input, expected) => expect(redactForTrace(input)).toBe(expected));
  it.each([
    'I am looking for Netgear', "I'm after Samsung", 'I am interested in Apple', "I'm not sure",
    'I am Looking.', "I'm Happy.", 'I am Sorry.', "I'm Trying.", 'I am The Best.',
    'I am From Leeds.', 'I am Unable.', 'I am Still Here.', 'I am Just.',
    'this is Samsung equipment', 'thanks, Jane, can you help?', 'from Jane\nmore text',
    'He said "my name is Jane Doe."', "He said 'my name is Jane Doe.'", '“I am Jane.”',
    'my name is Abcdefghijklmnopqrstuvwxyzabcdef.', 'I am One Two Three Four.',
  ])('preserves %s', (input) => expect(redactForTrace(input)).toBe(input));
  it('runs email redaction before the name pass', () => {
    expect(redactForTrace('my name is Jane. Email jane@example.com')).toBe('my name is [NAME]. Email [REDACTED:email]');
  });
  it('fails closed if the name pass throws', () => {
    vi.spyOn(String.prototype, 'matchAll').mockImplementation(() => { throw new Error('broken'); });
    expect(redactForTrace('my name is Jane.')).toBe('[REDACTION_FAILED]');
  });
  it('disables the real provider without a key or when configured false', () => {
    vi.stubEnv('GROQ_API_KEY', '');
    expect(createMediaDeps()).toBeNull();
    vi.stubEnv('GROQ_API_KEY', 'fake');
    vi.stubEnv('ENVISION_MEDIA_ENABLED', 'false');
    expect(createMediaDeps()).toBeNull();
  });
  it.each(['hello from the provider', ''])('real SDK adapter preserves MIME, bytes and empty transcripts (%s)', async (text) => {
    vi.stubEnv('GROQ_API_KEY', 'fake');
    vi.stubEnv('ENVISION_MEDIA_ENABLED', 'true');
    vi.stubEnv('ENVISION_MEDIA_STT_MODEL', 'whisper-large-v3-turbo');
    const network = vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => {
      expect(String(url)).toBe('https://api.groq.com/openai/v1/audio/transcriptions');
      const form = init!.body as FormData;
      const file = form.get('file') as File;
      expect(file.type).toBe('audio/ogg');
      expect(Buffer.from(await file.arrayBuffer())).toEqual(Buffer.from('PRIVATE_AUDIO_BYTES'));
      expect(form.get('model')).toBe('whisper-large-v3-turbo');
      return new Response(JSON.stringify({ text, language: 'english', duration: 1, segments: [], x_groq: { id: 'test' } }), { headers: { 'content-type': 'application/json' } });
    });
    vi.stubGlobal('fetch', network);
    const provider = createMediaDeps()!;
    const result = await provider.transcribe(Buffer.from('PRIVATE_AUDIO_BYTES'), 'audio/ogg');
    expect(result.text.trim()).toBe(text);
    expect(network).toHaveBeenCalledTimes(1);
  });
});
