// ioredis connection factory (ioredis is already a yousell dependency, ^5.10.1).
// Fail-fast settings: no offline queue and one retry per request, so a Redis outage surfaces as
// an immediate error and the AI path fails closed instead of queueing (plan 13.2).
import { Redis } from 'ioredis';

export type RedisClient = Redis;

export class StoreUnavailableError extends Error {
  readonly code = 'store_unavailable';
  constructor(operation: string, cause?: unknown) {
    super(`redis unavailable during ${operation}`);
    this.name = 'StoreUnavailableError';
    if (cause instanceof Error) this.cause = cause.message.slice(0, 200);
  }
}

export function createRedis(url: string): RedisClient {
  if (!url) throw new Error('REDIS_URL is required');
  return new Redis(url, {
    lazyConnect: false,
    enableOfflineQueue: false,
    maxRetriesPerRequest: 1,
    connectTimeout: 5_000,
    commandTimeout: 3_000,
  });
}

/** Wraps a Redis call so any failure becomes a StoreUnavailableError (fail-closed signal). */
export async function guarded<T>(operation: string, fn: () => Promise<T>): Promise<T> {
  try {
    return await fn();
  } catch (err) {
    if (err instanceof StoreUnavailableError) throw err;
    throw new StoreUnavailableError(operation, err);
  }
}

/** Every key the service writes lives under this prefix (one Redis may serve several envs). */
export function keyPrefix(): string {
  return (process.env.ENVISION_REDIS_PREFIX ?? 'ea').replace(/[^a-z0-9_-]/gi, '');
}
