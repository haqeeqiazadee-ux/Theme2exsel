# Envision POD engine setup — 2026-10-26

agent: codex. Status: staged, POD inactive; carrier acceptance remains open.

Two prior QA failures corrected: missing historical microcopy fixture recovered from existing committed test constants with explicit provenance; stale HUF test anchor/readiness finding updated. Focused payment suite: 269 passed. Full backend suite in hash-locked production dependency environment: 462 passed. Deployment guard tests rechecked after Senec metadata: 13 passed. Independent reviewer approved isolated deployment, with inactive configuration and no customer traffic switch.

Engine: https://envision-pod-engine-production.up.railway.app
Railway service envision-pod-engine, isolated persistent /data volume. Startup refuses enabled POD configuration, validates distinct secrets and absolute database path, and drops API privileges to UID 10001. Signed synthetic eligibility returned HIDE; unsigned eligibility/poll requests returned 401. Health reports ready_for_pod=false. Restart preserved exact database SHA256 and synthetic decision ID. No charge, shipment, pickup or AWB created.

Production EU-Shipments company lookup authenticated successfully and confirmed client 3713; courier list returned 29 options. Legacy Cargus 832 is absent; Romania FAN RO 17 appears. Existing Cargus economics were not treated as FAN RO rates or approved Envision economics. Secrets stored in Windows Credential Manager and Railway variables; no plaintext repository secrets. Production mode authorized by founder and staged in carrier environment on 2026-10-26; this is separate from POD activation.

Official Slovakia page read and indexed: https://eushipments.com/countries/slovakia. Index: C:/Users/PC/second-brain/wiki/sources/eushipments-slovakia.md. Search for Senec returns this source; second-brain lint: 0 errors. Source-specific entity/relationship index and raw-source hash retained in setup evidence directory. Graphify CLI unavailable; no claim that global Graphify graph was rebuilt.

Senec is confirmed as the hub city. Full street/receiving address and warehouse identifier are not published on that page. Founder no-direct-inbound-to-NL rule retained. Logistics YAML records metadata only; it does not implement a dispatch/hub workflow. Receiving details, account-specific routing/rates, eligible catalogue, verification, carrier feed/RTO baseline and EUR-market policy still require completion before operational POD acceptance. Sandbox probes failed; production read access does not prove booking, settlement, refusal or return handling. Existing Stripe/PayPal configuration untouched; bridge remains at the previously verified inactive state. WordPress-to-engine secrets/URL wiring has not been completed or live-verified.

Evidence: C:/Users/PC/.codex/artifacts/envision-pod-setup-20261026/. Global change-log workbook append pending its pre-existing lock; exact file evidence packet retained separately. No commit/push.
