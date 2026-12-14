// Client for the WordPress catalogue endpoints (Card B, P1-3): `t2x-catalogue/v1/search` wraps the
// theme engine theme2exsel_search_run(); `t2x-catalogue/v1/export` feeds ingestion.
// Auth header (Card B): X-T2X-Signature: t=<unix>,n=<nonce>,s=<hex hmac-sha256(secret, t.n.METHOD.path?query)>.
// The signing pattern is PORTED from Amazon-B2B envision_dhl_signature (t=..,v1=HMAC(t.body)) and
// apps/customer-search delivery-lookup.js (same header, nonce accepted once); only the composition
// is new. Read-only: no write route exists on the WordPress side.
// Card C1 adds `live()`: GET t2x-catalogue/v1/live?ids=..[&trade_customer_id=..] (card C2 section 1),
// signed by the same signRequest(); the response is validated by src/tools/live-facts.ts.
import { createHmac, randomBytes } from 'node:crypto';

export interface CatalogueCategory {
  readonly id: string;
  readonly name: string;
}

export interface CatalogueSpecGroup {
  readonly group: string;
  readonly specs: ReadonlyArray<{ readonly name: string; readonly value: string }>;
}

export interface CatalogueProduct {
  readonly product_id: string;
  readonly title: string;
  readonly sku?: string;
  readonly mpn?: string;
  readonly gtin14?: string;
  /** WooCommerce `_global_unique_id` as exported (raw, not normalised). */
  readonly global_unique_id?: string;
  readonly brand?: string;
  readonly category_ids: readonly string[];
  /** Root-to-leaf names joined with " > " (search text). */
  readonly category_path?: string;
  /** Root-to-leaf category objects as exported ({id, name}). */
  readonly category_trail?: readonly CatalogueCategory[];
  readonly url?: string;
  readonly image?: string;
  readonly images?: readonly string[];
  readonly short_description?: string;
  /** Flattened "name -> value"; a name repeated in two groups is keyed "group / name". */
  readonly specs?: Readonly<Record<string, string>>;
  /** Grouped specs exactly as exported ([{group, specs:[{name, value}]}]). */
  readonly spec_groups?: readonly CatalogueSpecGroup[];
  readonly in_stock?: boolean;
  /** Band label from the export's {currency, band} object (e.g. "10-25"); filters match on it. */
  readonly price_band?: string;
  readonly price_currency?: string;
  readonly updated_at?: string;
}

export function signatureCanonical(t: number, nonce: string, method: string, pathWithQuery: string): string {
  return `${t}.${nonce}.${method.toUpperCase()}.${pathWithQuery}`;
}

export function signRequest(secret: string, method: string, pathWithQuery: string, now = Date.now(), nonce = randomBytes(12).toString('hex')): string {
  const t = Math.floor(now / 1000);
  const s = createHmac('sha256', secret).update(signatureCanonical(t, nonce, method, pathWithQuery)).digest('hex');
  return `t=${t},n=${nonce},s=${s}`;
}

function str(v: unknown): string | undefined {
  if (v === undefined || v === null || typeof v === 'object') return undefined;
  const s = String(v).trim();
  return s ? s : undefined;
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);

/**
 * WP export `category_path`: [{id, name}] root to leaf (t2x_bridge_category_path). A legacy string
 * path is kept as-is. Anything else maps to nothing (never "[object Object]").
 */
export function mapCategoryPath(v: unknown): { path?: string; trail?: CatalogueCategory[] } {
  if (typeof v === 'string') return { path: str(v) };
  if (!Array.isArray(v)) return {};
  const trail: CatalogueCategory[] = [];
  for (const c of v) {
    if (!isObj(c)) continue;
    const name = str(c.name);
    const id = str(c.id);
    if (name && id) trail.push({ id, name });
  }
  return trail.length ? { path: trail.map((c) => c.name).join(' > '), trail } : {};
}

/**
 * WP export `specs`: theme2exsel_pdp_spec_groups() output, [{group, specs:[{name, value}]}].
 * A flat legacy object {name: value} is also accepted. Values that are not scalars are dropped.
 */
export function mapSpecs(v: unknown): { specs?: Record<string, string>; groups?: CatalogueSpecGroup[] } {
  if (Array.isArray(v)) {
    const groups: CatalogueSpecGroup[] = [];
    for (const g of v) {
      if (!isObj(g) || !Array.isArray(g.specs)) continue;
      const rows = (g.specs as unknown[])
        .filter(isObj)
        .map((r) => ({ name: str(r.name), value: str(r.value) }))
        .filter((r): r is { name: string; value: string } => Boolean(r.name && r.value));
      if (rows.length) groups.push({ group: str(g.group) ?? '', specs: rows });
    }
    if (!groups.length) return {};
    const seen = new Map<string, number>();
    for (const g of groups) for (const r of g.specs) seen.set(r.name, (seen.get(r.name) ?? 0) + 1);
    const flat: Record<string, string> = {};
    for (const g of groups) {
      for (const r of g.specs) flat[(seen.get(r.name) ?? 0) > 1 && g.group ? `${g.group} / ${r.name}` : r.name] = r.value;
    }
    return { specs: flat, groups };
  }
  if (isObj(v)) {
    const flat = Object.fromEntries(
      Object.entries(v)
        .map(([k, val]) => [k.trim(), str(val)] as const)
        .filter((e): e is readonly [string, string] => Boolean(e[0] && e[1])),
    );
    return Object.keys(flat).length ? { specs: flat } : {};
  }
  return {};
}

/** WP export `price_band`: {currency, band} or null (t2x_bridge_export_doc). A legacy label string is kept. */
export function mapPriceBand(v: unknown): { band?: string; currency?: string } {
  if (typeof v === 'string') return { band: str(v) };
  if (!isObj(v)) return {};
  const band = str(v.band);
  return band ? { band, currency: str(v.currency) } : {};
}

/** Mapper from the WP JSON row (export record or search item, PR 294 shapes) to the service shape. */
export function mapCatalogueRow(row: Record<string, unknown>): CatalogueProduct | null {
  const id = str(row.id ?? row.product_id);
  if (!id) return null;
  const cats = (row.category_ids ?? row.categories ?? []) as unknown;
  const images = Array.isArray(row.images) ? (row.images as unknown[]).map(str).filter((x): x is string => Boolean(x)) : undefined;
  const cat = mapCategoryPath(row.category_path);
  const spec = mapSpecs(row.specs);
  const band = mapPriceBand(row.price_band);
  return {
    product_id: id,
    title: str(row.title) ?? '',
    sku: str(row.sku),
    mpn: str(row.mpn ?? row.MPN),
    gtin14: str(row.envision_gtin14 ?? row.gtin14),
    global_unique_id: str(row._global_unique_id),
    brand: str(row.brand),
    category_ids: Array.isArray(cats) ? cats.map(str).filter((x): x is string => Boolean(x)) : [],
    category_path: cat.path,
    category_trail: cat.trail,
    url: str(row.permalink ?? row.url),
    image: str(row.image) ?? images?.[0],
    images,
    short_description: str(row.short_description),
    specs: spec.specs,
    spec_groups: spec.groups,
    in_stock: typeof row.in_stock === 'boolean' ? row.in_stock : row.in_stock === undefined || row.in_stock === null ? undefined : Boolean(Number(row.in_stock)),
    price_band: band.band,
    price_currency: band.currency,
    updated_at: str(row.updated_at),
  };
}

export interface CatalogueClient {
  search(q: string, opts?: { cat?: string; limit?: number }): Promise<readonly CatalogueProduct[]>;
  exportPage(page: number, perPage: number): Promise<{ items: readonly CatalogueProduct[]; hasMore: boolean }>;
  /** Live facts (card C2 /live): raw JSON, validated by the caller. Optional so test fakes may omit it. */
  live?(ids: readonly string[], tradeCustomerId: string | null): Promise<unknown>;
}

export function createCatalogueClient(opts: { baseUrl: string; secret: string; timeoutMs: number; ingestTimeoutMs?: number; fetchFn?: typeof fetch }): CatalogueClient {
  const base = opts.baseUrl.replace(/\/$/, '');
  const call = async (path: string, params: Record<string, string>, timeoutMs = opts.timeoutMs) => {
    if (!base || !opts.secret) throw Object.assign(new Error('catalogue_not_configured'), { code: 'catalogue_not_configured' });
    const qs = new URLSearchParams(params).toString();
    const pathWithQuery = qs ? `${path}?${qs}` : path;
    const res = await (opts.fetchFn ?? fetch)(`${base}${pathWithQuery}`, {
      method: 'GET',
      headers: { 'X-T2X-Signature': signRequest(opts.secret, 'GET', pathWithQuery), Accept: 'application/json' },
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (!res.ok) {
      const code = `catalogue_http_${res.status}`;
      throw Object.assign(new Error(code), { code });
    }
    return (await res.json()) as Record<string, unknown>;
  };
  const rows = (body: Record<string, unknown>): CatalogueProduct[] => {
    const list = (Array.isArray(body) ? body : (body.items ?? body.results ?? body.products ?? [])) as Array<Record<string, unknown>>;
    return list.map(mapCatalogueRow).filter((p): p is CatalogueProduct => p !== null);
  };
  return {
    async search(q, o = {}) {
      const body = await call('/wp-json/t2x-catalogue/v1/search', {
        q,
        ...(o.cat ? { cat: o.cat } : {}),
        limit: String(o.limit ?? 50),
      });
      return rows(body);
    },
    async exportPage(page, perPage) {
      const body = await call('/wp-json/t2x-catalogue/v1/export', { page: String(page), per_page: String(perPage) }, opts.ingestTimeoutMs ?? 20_000);
      const items = rows(body);
      const totalPages = Number(body.total_pages ?? body.pages ?? 0);
      return { items, hasMore: totalPages ? page < totalPages : items.length === perPage };
    },
    async live(ids, tradeCustomerId) {
      return call('/wp-json/t2x-catalogue/v1/live', {
        ids: ids.join(','),
        ...(tradeCustomerId ? { trade_customer_id: tradeCustomerId } : {}),
      });
    },
  };
}
