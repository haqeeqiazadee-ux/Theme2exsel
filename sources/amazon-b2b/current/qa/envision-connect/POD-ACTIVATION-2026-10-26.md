# Envision carrier activation audit — 2026-10-26

agent: codex. Founder approval for POD, Stripe and PayPal received; approval hold lifted. Operational POD activation remains incomplete.

Authenticated dashboard client: 3713, SK_Envision Connect (envision). Inbound-request warehouse selector contains Senec with value 17. This is the warehouse ID; it is distinct from Romania courier ID 17. Slovakia courier ID 741 (GLS) and currency EUR confirmed via production API.

Slovakia dashboard rates: door delivery up to 2kg EUR2.55, 3kg EUR2.90, 5kg EUR3.40, 10kg EUR3.70, 20kg EUR4.00, 30kg EUR4.55. Office up to 5kg EUR2.00, 10kg EUR2.60, 15kg EUR3.00. COD table displays EUR0.55 with EUR830 threshold and 1% with EUR2655 threshold; return-packages discount 75%. These are displayed contractual rows, not an assertion of total landed delivery cost, tax treatment or inbound transport pricing. No shipment was created or submitted.

Published company-profile address: Diaľničná cesta 2, Areál Prologis Gate 1, building DC2, ramps22–24, 90301 Senec, Slovakia. Source https://sk.linkedin.com/company/eushipments-slovakia. The dashboard inbound form confirms the assigned hub but does not show its full receiving address or account receiving instructions. Do not substitute client ID or courier ID for warehouse ID.

Current engine uses a RO/RON pilot and old Cargus economics. Envision EUR requires a verified market-specific configuration; do not replace Romania rates with Slovakia rates. Eligible catalogue, verification, carrier-event/payout feed and RTO baseline remain unmet. Approval does not constitute evidence those readiness gates pass. Source YAML logistics metadata deployed and live-verified. Existing runtime remains POD disabled. Stripe/PayPal both freshly verified Active after Exsel Payment Bridge 0.1.0 activation. Screenshot and receipt saved. Plugin activation does not constitute an operational POD offer.

Chrome disconnected briefly, then reconnected; browser access is restored.

Evidence C:/Users/PC/.codex/artifacts/envision-pod-activation-20261026. Global workbook update pending its existing lock; exact task07 packet saved separately.


## Final verified coverage and current limits

Founder approved activation and requests all contracted COD destinations. All29 unique courier rate cards captured. COD rows present for SK,CZ,RO,BG,HU,PL,HR,SI,IT,GR,CY. Other18 courier cards have no COD row; no COD availability inferred. Evidence registry: cod-coverage-registry.json. Collection requires FX from EUR for CZ,RO,HU,PL. CY BoxNow is office-only and requires pickup-point selection. Bulgaria API reports EUR. FAN RO currently lists0.9% COD with minimumEUR0.32; old pilot cannot stand in for that rate.

Activation guard now accepts literal pod.enabled=true only with POD_ACTIVATION_APPROVED=1 and no config-contract readiness gates. Explicit founder approval recorded in Railway environment. Actual POD config remainsfalse. Three added behavior tests; fullbackend465passed, focusedpayment269passed. Independent review approved inactive guard deployment. Five live smoke routes returnHTTP200 without fatal errors; empty-cart checkout redirects correctly to cart. No real payment or shipment created.

Operational POD remains incomplete. Current RO/RON single-market policy does not implement requested11-country EUR storefront coverage. Correct FX/local collection, Cyprus pickup selection, eligible catalogue/margins, upstream verification, carrier event/remittance acceptance and observed RTO baseline remain unverified. WordPress engine URL/HMAC wiring incomplete. No invented rates, risk baselines or readiness flags. Founder approval needs no repetition; remaining gaps are implementation and evidence.


## 2026-10-27 — Existing gateway connected on Envision

No payment source code changed. Used the existing authorized deployer transport and existing WordPress settings. A private wp-config backup resides outside document root, mode600, recorded in wordpress-before.json. Added six FF constants: engine URL, existing secure HMAC, exact11-country POD ceiling, country-policy enable, POD enable, and presentation-copy override=false. All original constants preserved; PHP lint passed. HMAC value never logged; fingerprint matches the engine credential.

Existing ff_country_policy option now lets already-installed prepaid bank/BNPL/other gateways retain their provider-owned country availability. For every resolved WooCommerce country, none of the existing enabled gateway IDs is denied by this additional filter. All existing enabled flags remain identical. Empty-country conditional methods are suppressed by the pre-existing policy, as independently reviewed; card/wallet rails still pass. Existing provider labels retained.

WooCommerce now lists Pay on Delivery (Exsel POD) Active, alongside active Stripe and PayPal. This is registration/enablement, NOT proof of customer acceptance. Existing ff_pod_signed_post successfully signed requests FROM WordPress to the real engine for SK,CZ,RO,BG,HU,PL,HR,SI,IT,GR,CY; all11returnedHIDE with stored decisionIDs. Country ceiling rejects NL,GB,DE,US for POD. No real order, payment, shipment, pickup or AWB created. Homepage/shop/account/cart/checkout probes returnHTTP200 without fatal errors; empty checkout correctly redirects to cart.

The engine still reports ready_for_pod=false: carrier/feed, trusted phone/address verification, RTO baseline and eligible catalogue gates remain. The deployed config is still RO/RON and pod.enabled=false. Existing checkout never sends phone_verified/address_valid; source search and live active-snippet/plugin scan found no verification supplier. Asked founder for the existing service/secure-store location. Do not fabricate those facts, change assumed-prior provenance, or mark the carrier ready from authentication alone. Full11-country operational launch remains incomplete. Only EUR is currently enabled in the existing WooPayments multi-currency settings; no currencies changed in this task.

Independent Codex review: configuration APPROVED; POD activation remains incomplete. No algorithm/gateway duplication or generic WooCommerce COD activation. Evidence: C:/Users/PC/.codex/artifacts/envision-gateway-config-20261027. Task ENVISION-GATEWAY-CONFIG-20261027-08; global workbook append pending pre-existing lock.


## 2026-10-27 — Carrier contact evidence staged, not activated

agent: codex. User deferred activation and requested existing EU-Shipments API reuse. Added an order-bound/HMAC-protected contact-history read path using the existing client and shipment register; no new gateway, client or database table. Fixed current uppercase AWB response support and strict contact-history error handling. Original phone/address verification and launch gates are unchanged. Envision contact_history_enabled=false, verification.ready=false, pod.enabled=false. Fullbackend496passed; independentreviewAPPROVE. No deployment or provider message, shipment, SMS or payment. Live health and OpenAPI confirm the new route is not deployed. Evidence: C:/Users/PC/.codex/artifacts/envision-carrier-verification-20261027. Task ENVISION-CARRIER-CONTACT-20261027-09; workbook append pending existing lock.
