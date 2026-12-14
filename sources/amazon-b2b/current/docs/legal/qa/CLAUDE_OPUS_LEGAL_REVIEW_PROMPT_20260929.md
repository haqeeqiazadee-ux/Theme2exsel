# Claude Opus independent legal-pack validation

**Status:** execution prompt after local contract validation. **Date:** 2026-09-29.

## Roles and authority

- **Claude Opus:** independent adversarial reviewer. Read the listed Exsel documents and relevant primary sources. Produce findings only; do not edit files, publish policies, contact outside parties or claim to be retained counsel.
- **Codex:** owns execution of the overall review workflow, task routing, receipt collection, evidence checks, corrections to the Exsel draft, final QA and any Git action. Codex owns final QA and the final QA decision. A Claude finding is a lead until Codex verifies it.
- **Antigravity, Python SaaS Gurus and Jules:** no role in this run. The active founder instruction limits shared-brain coordination to Claude and Codex unless reactivated. Codex may escalate a narrow issue later if authorized.
- **Qualified local legal counsel:** has final legal interpretation and country approval authority. Neither model's review is a legal sign-off.

## Source of truth and scope

Read these exact local files from the current checkout:

1. `docs/legal/EXSEL_GLOBAL_B2B_LEGAL_PACK_REVIEW_DRAFT_20260929.md` — target of review.
2. `docs/legal/EXSEL_GLOBAL_LEGAL_COMPLIANCE_STRATEGY_20260929.md` — operating scope and launch gates.
3. `docs/legal/AMAZON_MARKETPLACE_TERMS_SOURCE_REGISTER_20260929.md` — source vintage and review depth.
4. `docs/legal/EXSEL_LEGAL_COVERAGE_AND_RELEASE_GATES_20260929.md` — prior gap register.
5. `roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json` — authoritative 31 locale routes.

Exsel AI Inc. is the intended platform operator. The founder supplied 254 Chapman Road, Newark, Delaware 19702 but not a verified incorporation record, registration number or formal notice/privacy contacts. The model includes both Exsel direct sales and independent third-party sellers. Paid checkout, settlement and seller onboarding must not be assumed live. Current published review-draft URLs may be public despite their “private draft” label. The user wants comprehensive worldwide B2B legal coverage without copying Amazon or Qogita text.

This review validates the **draft and its claimed coverage**, not a deployment. Do not replace country law with Amazon's terms. Distinguish law binding Exsel, contract design, competitor precedent and an operational fact requiring proof. The Amazon-hosted PDFs are dated past versions; US and UK help mirrors are readable, and the source register marks all access limitations.

## Delegation and execution workflow

Codex has assigned only this read-only review to Claude Opus. Do not delegate, spawn agents or route tasks elsewhere. Work in this order:

1. Read the five files. Use targeted searches before opening large sections; use Python-first read-only scripts for mechanical coverage checks when useful (locale count, link existence, headings, placeholders, cross-references), then read the affected passage yourself.
2. Build a clause inventory for buyer terms, third-party seller agreement, payments, product safety, delivery/customs, tax, privacy/cookies, claims, indemnity, dispute process and country schedules.
3. Challenge every material claim of legal applicability or operating status. For time-sensitive legal claims, seek current **primary** sources: legislation, regulators, courts, Amazon's own policy archives for competitor comparison. Cite exact URLs and dates. If source access fails, mark it unverified. Avoid long quotation or derivative rewriting of competitor terms.
4. Test at least these adversarial scenarios: mixed-seller basket; Exsel fulfils a third-party sale; imported regulated or recalled product; seller insolvency with held proceeds; chargeback after payout; buyer acting as a consumer; unsafe translated warning; HUF payment amount; unverified tax registration; seller takes end-customer personal data; marketplace suspension/appeal; a country page with no approved country schedule; change to terms after order acceptance.
5. Identify material defects, unsupported promises, missing clauses and contradictions. Look for impossible indemnity or liability exclusions, payment-regulation gaps, seller-of-record ambiguity, consumer-law spillover, tax/duties allocation, privacy role errors, misleading “worldwide” claims and conflicting locale/legal language.
6. Return a structured result packet. Do not edit the target files.

## Speed and performance rules

Read once and cache your own notes; batch independent searches and source checks. Prioritize P0/P1 defects over cosmetic wording. Do not run tests unrelated to this legal pack, scan the whole repository, or transcribe full competitor terms. Use short source quotations only when needed to prove a discrepancy.

## Guardrails and mutation boundaries

Read-only local and web research only. Do not run shell commands that change source, Git, infrastructure, production, account settings or payment configuration. Do not print secrets or credentials if encountered. Do not invent corporate details, tax registrations, licensing, payment status, fulfilment terms or legal contacts. The draft is not approved for publication. A dated Amazon PDF is historical evidence, not proof of current terms. Apply consumer, marketplace, VAT and reporting rules only after analyzing their actual scope. Cite sources for legal conclusions; state uncertainties.

## Validation and result packet

**Prompt validation workflow before execution:** Codex must run `python scripts/oneshot/validate_prompt_contract.py docs/legal/qa/CLAUDE_OPUS_LEGAL_REVIEW_PROMPT_20260929.md --write-report`, inspect the report, make a local Codex sanity pass and accept or reject feedback. Antigravity's live sanity pass is unavailable under the active Claude + Codex coordination rule; record that limitation rather than inventing a pass. The prompt is executable only after its contract validator passes. This structural gate does not validate any legal assertion.

Return one Markdown report with:

1. Executive verdict: `blocked`, `conditionally reviewable`, or `ready for counsel review`; never “legally approved.”
2. A numbered findings table, ordered P0/P1/P2/P3. Each row: ID, severity, exact target file and line/section, issue, why it matters, primary-source URL and date or `source needed`, precise proposed correction, and confidence.
3. A 31-route / 29-country coverage reconciliation against the registry, with any missing or duplicate destinations and a distinction between language translation and legal schedule approval.
4. A 23-Amazon-market source audit: which current bodies were actually read, which dated PDFs were read, and which are only links. Flag incorrect source dates and unsupported “current” claims.
5. An operational-claims audit: statements that assume live Stripe/marketplace/payments/seller verification/shipping/guarantees, with evidence needed before publication.
6. A short source-by-source evidence appendix and a list of questions for Exsel's business owner/counsel. Keep unverifiable claims out of the findings as facts.
7. A final checklist of concrete edits Codex can make now versus facts only Exsel/counsel can supply.

Codex will validate this packet, accept or reject findings with reasons, correct the draft and retain final QA and Git authority. Do not claim that passing a prompt contract validates the legal content.
