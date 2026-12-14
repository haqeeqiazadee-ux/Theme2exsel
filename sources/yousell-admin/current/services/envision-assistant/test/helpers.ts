import RedisMock from 'ioredis-mock';
import { loadConfig, type ServiceConfig } from '../src/config';
import type { RedisClient } from '../src/redis/client';

/** In-process Redis (ioredis-mock runs the Lua scripts through fengari). Flushed per call. */
export async function mockRedis(): Promise<RedisClient> {
  const r = new RedisMock() as unknown as RedisClient;
  await r.flushall();
  return r;
}

/** A Redis client whose every command fails, to prove fail-closed behaviour. */
export function deadRedis(): RedisClient {
  const fail = () => Promise.reject(new Error('connect ECONNREFUSED 127.0.0.1:6379'));
  return new Proxy({}, { get: () => fail }) as unknown as RedisClient;
}

export function testConfig(env: Record<string, string> = {}): ServiceConfig {
  return loadConfig({ NODE_ENV: 'test', ENVISION_GUARD_SCORER: 'pattern', ENVISION_ASSERTION_SECRET: 'test-assertion-secret', INTERNAL_INGEST_TOKEN: 'test-ingest-token', ...env });
}

export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
}
