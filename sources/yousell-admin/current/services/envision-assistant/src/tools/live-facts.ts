// live_facts tool (plan 12.5 precedence; card C1 section 1). Stock, price, MOQ and purchasability
// come ONLY from the WP bridge GET t2x-catalogue/v1/live (card C2), through the catalogue client's
// signer (src/knowledge/catalogue-client.ts signRequest, reused). Never from Qdrant payloads or the
// nightly export: this module has no other source.
//  - every value shown carries its checked_at; a value older than maxAgeSec (5 min) is refetched,
//    and one that is still older after the refetch is not shown;
//  - the response must be exactly the C2 record shape (strict zod: an extra field such as a cost or
//    a stock count fails validation, so nothing unexpected is ever relayed);
//  - "sources disagree" (internally inconsistent record, or the viewer WP answered for is not the
//    one asked for) or a failed call -> 'cannot_confirm': the caller says so and offers a quote.
import { z } from 'zod';

export const LivePrice = z
  .object({ amount: z.string().regex(/^\d+(\.\d+)?$/), currency: z.string().regex(/^[A-Z]{3}$/), incl_vat: z.boolean(), label: z.string().max(400) })
  .strict();

export const LiveRecord = z
  .object({
    id: z.number().int().positive(),
    purchasable: z.boolean(),
    price_display: LivePrice.nullable(),
    price_on_enquiry: z.boolean(),
    stock_status: z.enum(['instock', 'outofstock', 'onbackorder']),
    in_stock_qty_band: z.enum(['none', 'low', 'ok']),
    moq: z.number().int().min(1),
    checked_at: z.string().regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/),
  })
  .strict();
export type LiveRecord = z.infer<typeof LiveRecord>;

export const LiveResponse = z
  .object({
    viewer: z.enum(['trade', 'guest']),
    checked_at: z.string(),
    items: z.array(LiveRecord).max(20),
    missing: z.array(z.number().int()).max(20),
  })
  .strict();

export type LiveFactsResult =
  | { readonly status: 'ok'; readonly items: readonly LiveRecord[] }
  | { readonly status: 'cannot_confirm'; readonly reason: 'unavailable' | 'invalid' | 'disagree' | 'stale' | 'missing' | 'unconfigured' };

export interface LiveFactsReader {
  get(productIds: readonly string[], tradeCustomerId: string | null): Promise<LiveFactsResult>;
}

/** The record contradicts itself: the shop's own sources disagree, so nothing is confirmed. */
export function recordDisagrees(r: LiveRecord): boolean {
  if (r.price_on_enquiry !== (r.price_display === null)) return true;
  if (r.purchasable && (r.price_display === null || r.stock_status === 'outofstock')) return true;
  if (r.stock_status === 'outofstock' && r.in_stock_qty_band !== 'none') return true;
  return false;
}

export function ageSec(checkedAt: string, nowMs: number): number {
  const t = Date.parse(checkedAt);
  return Number.isFinite(t) ? (nowMs - t) / 1000 : Number.POSITIVE_INFINITY;
}

/** Fresh = checked no more than maxAgeSec ago and not more than 60 s in the future (clock skew). */
export function isFresh(checkedAt: string, nowMs: number, maxAgeSec: number): boolean {
  const a = ageSec(checkedAt, nowMs);
  return a <= maxAgeSec && a >= -60;
}

export function createLiveFactsReader(opts: {
  fetchLive?: (ids: readonly string[], tradeCustomerId: string | null) => Promise<unknown>;
  maxAgeSec: number;
  cacheMax?: number;
  clock?: () => number;
}): LiveFactsReader {
  const clock = opts.clock ?? (() => Date.now());
  const cache = new Map<string, LiveRecord>();
  const cacheMax = opts.cacheMax ?? 2000;
  const keyOf = (viewer: string, id: string) => `${viewer}:${id}`;
  return {
    async get(productIds, tradeCustomerId) {
      if (!opts.fetchLive) return { status: 'cannot_confirm', reason: 'unconfigured' };
      const ids = [...new Set(productIds)].filter((id) => /^\d{1,12}$/.test(id) && id !== '0').slice(0, 20);
      if (ids.length === 0) return { status: 'cannot_confirm', reason: 'missing' };
      const viewer = tradeCustomerId ? `trade:${tradeCustomerId}` : 'guest';
      const now = clock();
      const fresh = new Map<string, LiveRecord>();
      for (const id of ids) {
        const c = cache.get(keyOf(viewer, id));
        if (c && isFresh(c.checked_at, now, opts.maxAgeSec)) fresh.set(id, c);
      }
      const need = ids.filter((id) => !fresh.has(id));
      if (need.length) {
        let raw: unknown;
        try {
          raw = await opts.fetchLive(need, tradeCustomerId);
        } catch {
          return { status: 'cannot_confirm', reason: 'unavailable' };
        }
        const parsed = LiveResponse.safeParse(raw);
        if (!parsed.success) return { status: 'cannot_confirm', reason: 'invalid' };
        const body = parsed.data;
        if (body.viewer !== (tradeCustomerId ? 'trade' : 'guest')) return { status: 'cannot_confirm', reason: 'disagree' };
        if (body.missing.length) return { status: 'cannot_confirm', reason: 'missing' };
        const t = clock();
        for (const r of body.items) {
          if (!need.includes(String(r.id))) return { status: 'cannot_confirm', reason: 'disagree' };
          if (recordDisagrees(r)) return { status: 'cannot_confirm', reason: 'disagree' };
          if (!isFresh(r.checked_at, t, opts.maxAgeSec)) return { status: 'cannot_confirm', reason: 'stale' };
          fresh.set(String(r.id), r);
          if (cache.size >= cacheMax) cache.delete(cache.keys().next().value as string);
          cache.set(keyOf(viewer, String(r.id)), r);
        }
      }
      if (ids.some((id) => !fresh.has(id))) return { status: 'cannot_confirm', reason: 'missing' };
      return { status: 'ok', items: ids.map((id) => fresh.get(id)!) };
    },
  };
}

const CURRENCY: Readonly<Record<string, string>> = { GBP: '£', EUR: '€', USD: '$' };

export function priceText(p: z.infer<typeof LivePrice> | null): string {
  if (!p) return 'Price on enquiry';
  const sym = CURRENCY[p.currency];
  return `${sym ? `${sym}${p.amount}` : `${p.amount} ${p.currency}`} ${p.incl_vat ? 'incl. VAT' : 'excl. VAT'}`;
}

const STOCK: Readonly<Record<LiveRecord['in_stock_qty_band'], string>> = { ok: 'in stock', low: 'low stock', none: 'out of stock' };

export function stockText(r: LiveRecord): string {
  if (r.stock_status === 'onbackorder') return 'available on backorder';
  return STOCK[r.in_stock_qty_band];
}

/** "14:02 UTC" from an ISO checked_at. */
export function checkedTime(checkedAt: string): string {
  return `${checkedAt.slice(11, 16)} UTC`;
}

export const CANNOT_CONFIRM =
  "I can't confirm the current price and stock right now, and I won't guess. You can add it to your quote list and we will confirm it.";

/** Deterministic reply: every figure comes from the live record and shows when it was checked. */
export function liveFactsReply(items: readonly LiveRecord[], titles: ReadonlyMap<string, string>): string {
  return items
    .map((r) => {
      const name = titles.get(String(r.id)) ?? `Product ${r.id}`;
      return `${name}: ${priceText(r.price_display)}, ${stockText(r)}, minimum order ${r.moq} (checked ${checkedTime(r.checked_at)}).`;
    })
    .join('\n');
}
