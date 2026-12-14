# P0 hosting probes: results (dev.fairfields.shop, 2026-10-25)

Founder approval: D6, 2026-10-25 ("Yes - run probes P1-P3 on dev.fairfields.shop").
Script: [hosting_probes.py](hosting_probes.py) (`--target dev` only; reuses the dev-clone `Target` isolation guard).
Receipts: four runs in [results/](results/): `20261025T134923Z-a416fb`, `20261025T135351Z-0b101c`,
`20261025T135716Z-f768a7`, `20261025T140141Z-c134c8`. Later runs added test variants, so some rows have fewer than
four replicates; the count is given in each row.

Host facts seen during the runs:
- LiteSpeed server with `X-LSCACHE: on,crawler,esi,combine`, PHP 8.2.34.
- LSCache plugin 7.8.1 active, with REST caching on (`cache-rest = 1`) and ESI off.
- `.htaccess` has `CacheLookup on`.
- The Hostinger CDN (`Server: hcdn`) sits in front of every request.
- The Hostinger server is in the US East: its Cloudflare entry point is Atlanta (`cf-ray ...-ATL`), and it reaches
  Supabase's us-east-1 pooler in 20 ms.

Cleanup: after every run, all probe tags were purged, both probe directories were deleted, and every probe URL then
returned 404. Nothing else on the site was changed.

## P1. ESI (refreshing one block inside a cached page)

| Test | Result | Runs |
|---|---|---|
| Cached page with `esi=on`, requested through the Hostinger CDN | `<esi:include>` reaches the browser raw | 4/4 |
| Same with the LSCache plugin's own markup, through the CDN | raw | 3/3 |
| Uncached page with `esi=on`, through the CDN | raw | 3/3 |
| Uncached page with `esi=on`, straight to the origin | block assembled on every request | 3/3 |
| Cached page, origin only: page held, block re-rendered on every request | works (LiteSpeed `miss, hit, hit`) | 2/2 |
| Page first cached through the CDN, then requested at the origin | stays raw | 3/3 |

**Verdict: ESI works on this LiteSpeed server but not behind the Hostinger CDN.** The CDN sends an `X-LSCache`
request header to the origin (seen through the CDN, absent on direct requests). LiteSpeed then leaves ESI to that
downstream cache, which does not process it.

That cause is an inference from the header difference. The behaviour itself was measured.

Consequences:
- While the CDN is on, ESI is not available.
- Enabling the plugin's ESI option on a CDN-fronted site would show raw tags to buyers. Never enable it there.

## P2. Page and JSON caching, purge by tag

| Test | Result | Runs |
|---|---|---|
| HTML slot cached at the origin (`public,max-age=600` + tag) | yes | 4/4 |
| JSON response cached the same way (stand-in for a REST manifest) | yes | 4/4 |
| Purging the slot tag left the JSON's tag cached (selective purge) | yes | 4/4 |
| Next request after the purge got a fresh render | yes in 3/4; the miss was a CDN copy | 4 |
| `stale,tag=` purge, single client | behaves like a normal purge; the one "stale" reply was a CDN copy | 4 |

**The Hostinger CDN caches HTML.** That corrects packet A, which said static files only. The CDN answered 21 of 115
cacheable requests from its own copy, and the oldest copy was 12 s old.

An origin tag purge does not clear those copies: 2 of 26 requests after a purge got the old copy, 5 s and 12 s old.

One fix was found:

| Test (P2c) | Result |
|---|---|
| `X-LiteSpeed-Cache-Control: public,max-age=600` plus `Cache-Control: no-cache, private` | LiteSpeed hit 7/8; CDN hit 0/8; purge refreshed on the next request |

So pages can keep the origin cache while the CDN keeps no HTML copy, which makes a purge (a veto) take effect at once.
That probe has one replicate.

Not tested:
- A real `/wp-json/exsel/v1/...` route through the LSCache plugin (needs the connector plugin).
- Serve-stale under concurrent load.
- Inbound signed POSTs through the CDN.

## P3. Latency from the Hostinger server to Supabase (30 samples per row per run)

DM CRM runs in **ap-northeast-1 (Tokyo)**. All values are in ms, given as the range across the four runs.

| Path | p50 | p95 |
|---|---|---|
| TCP connect to the Tokyo pooler (one network round trip) | 166-170 | 186-190 |
| HTTPS, edge function pinned to Tokyo, warm connection | 270-286 | 289-319 |
| HTTPS, edge function pinned to Tokyo, new connection | 308-328 | 388-1,717 |
| HTTPS, edge function in its default region (ran in us-east-1), warm | 126-135 | 158-170 |
| Supabase gateway, rejected without a key (Cloudflare edge only), warm | 13.5-15.5 | 22-38 |
| TCP connect to the us-east-1 pooler (the other Supabase project) | 20-21 | 21-28 |

PostgREST itself was not called, because no API key was used. It runs beside the Tokyo database, so a PostgREST read
from WordPress should cost about the same as the Tokyo-pinned edge call (about 270-290 ms warm) plus query time.
That figure is an estimate, not a measurement.

## What changes in the strategy

1. **No Supabase call in any page render** is now a measured requirement: at least 270 ms per call, with cold
   connections reaching 1.7 s. The local pool and PHP sampler design stands.
2. The manifest push, the 1-5 min pull and batched event forwarding all run in the background, where about 0.3 s per
   call is fine.
3. **Per-view slot sampling is off while the CDN is on.** The slate is redrawn at each cache rebuild, after a purge
   or when the TTL ends. That is batched Thompson sampling: learning still works, with impressions counted per slate
   version.
   - Per-view variety needs either the CDN turned off on that site (then ESI works) or a browser-side slot refresh.
   - That trade-off is a new founder decision (D7).
4. **Pages managed by the connector send `Cache-Control: no-cache, private`** next to the LiteSpeed header. Without
   it, a stock-out or compliance veto can stay visible for at least 12 s from a CDN copy. With it, HTML for those
   pages always comes from the US-East origin cache; static files stay on the CDN.
5. The origin is in the US East while the shops sell to the UK and EU. With the CDN holding no HTML, every page view
   crosses the Atlantic.
   - Worth measuring time-to-first-byte from the UK before P5.
   - Worth weighing when renewing the Cloud Professional plan (expires 2026-10-30).
