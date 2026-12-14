import { createServer, request as httpRequest, type RequestListener, type Server } from 'node:http';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { nodeHttpFetch, runIngestCli } from '../src/ingest-cli';

let server: Server | undefined;

async function listen(handler: RequestListener): Promise<string> {
  server = createServer(handler);
  await new Promise<void>((resolve) => server!.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('test server did not bind TCP');
  return `http://127.0.0.1:${address.port}`;
}

afterEach(async () => {
  if (!server) return;
  await new Promise<void>((resolve) => server!.close(() => resolve()));
  server = undefined;
});

describe('ingest CLI default transport', () => {
  it('uses nodeHttpFetch by default instead of global fetch', async () => {
    let authorization: string | undefined;
    let requestBody = '';
    const base = await listen((req, res) => {
      authorization = req.headers.authorization;
      req.setEncoding('utf8');
      req.on('data', (chunk) => { requestBody += chunk; });
      req.on('end', () => {
        res.writeHead(200, { 'content-type': 'application/json' });
        res.end('{"accepted":true}');
      });
    });
    const lines: string[] = [];
    const globalFetchSpy = vi.spyOn(globalThis, 'fetch');

    try {
      const code = await runIngestCli(
        {
          INGEST_BASE_URL: base,
          INTERNAL_INGEST_TOKEN: 'dummy-token',
          ENVISION_INGEST_TARGETS: 'products',
        },
        undefined,
        (line) => lines.push(line),
        [],
      );

      expect(code).toBe(0);
      expect(JSON.parse(lines[0])).toMatchObject({ status: 200, ok: true });
      expect(authorization).toBe('Bearer dummy-token');
      expect(JSON.parse(requestBody)).toEqual({ target: 'products' });
      expect(globalFetchSpy).not.toHaveBeenCalled();
    } finally {
      globalFetchSpy.mockRestore();
    }
  });

  it('has no response-header timeout and accepts deliberately late headers', async () => {
    const base = await listen((_req, res) => {
      setTimeout(() => {
        res.writeHead(200, { 'content-type': 'application/json' });
        res.end('{"reconciled":true}');
      }, 50);
    });
    let setTimeoutSpy: ReturnType<typeof vi.spyOn> | undefined;
    const response = await nodeHttpFetch(`${base}/internal/ingest`, { method: 'POST', signal: AbortSignal.timeout(1_000) }, {
      http: (options, callback) => {
        const request = httpRequest(options, callback);
        setTimeoutSpy = vi.spyOn(request, 'setTimeout');
        return request;
      },
      https: () => { throw new Error('unexpected HTTPS request'); },
    });

    expect(setTimeoutSpy).toHaveBeenCalledWith(0);
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual({ reconciled: true });
  });

  it('uses ENVISION_INGEST_TIMEOUT_MS as the whole request deadline', async () => {
    const base = await listen(() => undefined);
    const lines: string[] = [];
    const code = await runIngestCli(
      { INGEST_BASE_URL: base, INTERNAL_INGEST_TOKEN: 'not-logged', ENVISION_INGEST_TIMEOUT_MS: '20' },
      nodeHttpFetch as typeof fetch,
      (line) => lines.push(line),
      [],
    );

    expect(code).toBe(1);
    expect(JSON.parse(lines[0])).toMatchObject({ status: 0, ok: false, body: { error: 'timeout' } });
    expect(lines.join('\n')).not.toContain('not-logged');
  });

  it('reports connection refusal as transport_error with exit code 1', async () => {
    const base = await listen((_req, res) => res.end());
    const address = server!.address();
    if (!address || typeof address === 'string') throw new Error('test server did not bind TCP');
    await new Promise<void>((resolve) => server!.close(() => resolve()));
    server = undefined;
    const lines: string[] = [];

    const code = await runIngestCli(
      { INGEST_BASE_URL: base, INTERNAL_INGEST_TOKEN: 'not-logged', ENVISION_INGEST_TIMEOUT_MS: '1000' },
      nodeHttpFetch as typeof fetch,
      (line) => lines.push(line),
      [],
    );

    expect(code).toBe(1);
    expect(JSON.parse(lines[0])).toMatchObject({ status: 0, ok: false, body: { error: 'transport_error' } });
    expect(lines.join('\n')).not.toContain('not-logged');
  });
});
