# Icecat coverage summary (v1)

Sample: icecat-audit-sample-v1 (n=560, sha256 9f33f0586ad2). Subscription observed: Open Icecat (no app_key; Full-only products return 403 StatusCode 9).

| Field | EN % | nl_NL % |
|---|---:|---:|
| Title | 56.6 | 54.5 |
| Short desc | 56.6 | 56.2 |
| Long desc | 52.1 | 26.6 |
| >=1 image | 56.6 | 56.6 |
| Specs | 56.6 | 56.6 |
| Docs | 39.6 | 24.8 |
| Publishable (title+short+image) | 56.6 | 54.5 |

| Entitlement | EN % | nl_NL % |
|---|---:|---:|
| BRAND_RESTRICTED | 2.9 | 2.9 |
| FULL_ONLY | 20.5 | 20.5 |
| NOT_FOUND | 20.0 | 20.0 |
| OPEN | 56.6 | 56.6 |

**EN**: publishable 56.6% (95% CI [52.5, 60.7]), Full upper bound 77.1%, verdict `BELOW_80_EVEN_IF_ALL_FULL_ONLY_PUBLISHABLE`.

**nl_NL**: publishable 54.5% (95% CI [50.3, 58.5]), Full upper bound 75.0%, verdict `BELOW_80_EVEN_IF_ALL_FULL_ONLY_PUBLISHABLE`.

nl_NL fallback-to-EN among 317 OPEN records: title or short 3.8%, short 0.6%, long 0.6%.
