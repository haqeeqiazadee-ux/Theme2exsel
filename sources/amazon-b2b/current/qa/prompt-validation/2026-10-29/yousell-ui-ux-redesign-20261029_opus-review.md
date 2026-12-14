# Claude Opus QA: YouSell UI/UX redesign prompt

**(1) Model identity:** Claude Opus (Opus 5.5). I reviewed only the pasted target text. I did not open the website, any repository file or any other source.

**(2) Verdict:** PASS WITH CHANGES

**(3) Score:** 7.5/10. The prompt is strong on journey preservation, honesty rules and state coverage. But its fixed art direction could still produce a generic SaaS page, and file-based services don't fit the search-first flow.

## (4) Prioritised findings

**F1 (HIGH, blocker): file-based services don't fit the search flow.**
- **Where:** §2.3 "accepts the identifier or category appropriate to the selected report" and §3 "After the visitor… enters a valid identifier/category, progressively reveal…"
- **Problem:** Supplier analysis, wholesale, fulfilment comparison and account audit have no identifier. Following the brief literally gives these services an empty or fake search box, or a dead end.
- **Add:** "Define each service's primary input. For file-based services, the search field becomes a labelled 'Start with your file' action (format, limits, template link, account notice) inside the same central slot. The selected service controls what that slot accepts. Never ask for a placeholder identifier."

**F2 (HIGH): the art direction is too prescriptive to be bespoke.**
- **Where:** §1 "warm-white surfaces, near-black ink and a vivid electric-blue action colour"
- **Problem:** The founder never specified this palette. Electric blue on off-white is today's default SaaS look, so the result may be a well-made template.
- **Replace with:** "Bright, high-contrast direction as a starting hypothesis. Present two contrasting compositions before committing, each with a YouSell-specific visual idea (for example, a margin waterfall or ledger annotation drawn from real report anatomy)."
- **Add a rejection test:** "If the logo and copy were removed, could this be any SaaS homepage? If yes, reject."

**F3 (HIGH): the catalogue facts contradict their own verification rule.**
- **Where:** §5 "Use facts verified in the current catalogue: … £49 … £4.90 … Verify these against the current source"
- **Problem:** The text calls the figures verified and then asks for verification. An executor is likely to hard-code them.
- **Replace with:** "Candidate facts (unverified): … Use only after confirming against the named source file and line. Record provenance."

**F4 (MEDIUM): deliverables conflict, and the scope is unrealistic.**
- **Where:** §3 "Design the complete state set" (13 states) versus §10 "one expanded intake". The result packet also asks for performance measurements on a local prototype.
- **Fix:** List which states must be interactive (selected, invalid identifier, upload error, review panel, payment failed, report ready). The rest can be shown as specified static frames. Performance numbers from a prototype should count only as a comparison against a baseline of the current site measured the same way, never as a release metric.

**F5 (MEDIUM): one source path is missing.**
- **Where:** §9 "Current Theme2Exsel services assets"
- **Problem:** It has no path, unlike the other sources.
- **Fix:** Give the path, or say "locate and record the path; if absent, flag it."

**F6 (MEDIUM): price sizing applies to every price.**
- **Where:** §5 "44–56 px on desktop"
- **Problem:** Applied to every service row and cross-sell, this creates the price-shouting wall the redesign is trying to avoid.
- **Fix:** "Apply to the primary comparison and review-panel totals. Secondary rows use a clear but subordinate size scale."

**F7 (MEDIUM): global sellers vs. currency.**
- **Where:** §6 "Keep the business global"
- **Problem:** The brief never says how non-UK visitors see GBP prices and tax wording.
- **Add:** "State the charge currency explicitly for all visitors. No implied local-currency pricing unless checkout supports it."

**F8 (LOW to MEDIUM): internal mechanics leak into intake copy.**
- **Where:** §3 "US search candidates may need identity confirmation"
- **Problem:** It is unclear and reads like a backend detail.
- **Fix:** Turn it into customer-facing wording, or mark it as a requirement to translate into plain copy.

**F9 (LOW): untestable or under-specified items.**
- "Within five seconds" has no test method. Either define one (a 5-second test with N people) or call it a design heuristic.
- The single-select control should be required to use radio-group semantics with arrow-key navigation.
- Logged-in, header-account and session-expiry states are missing.

**F10 (LOW): validation lanes are routed wrongly.**
- **Where:** §10 "Request a quick Codex sanity pass"
- **Problem:** Codex owns the final prompt, so this is self-review. The global protocol calls for a Claude pass.
- **Fix:** "Claude sanity pass when authorised; Antigravity inactive. Record the limitation."

## (5) Strongest parts to keep

- "A new palette on the same layout is a failed outcome", plus the rejection criteria in §7.
- The mobile "All report types" disclosure, and treating the eight choices as one single-select control rather than eight buttons.
- The honesty rules: illustrative labels, no invented metrics, provenance for facts, a per-product price never shown as the package price.
- The review panel, the "Continue to secure payment" button, and retry-without-implied-purchase on payment failure.
- The four question-led browsing groups that are "not extra steps".
- Cross-sell discipline: one suggestion, no modals or fake scarcity.
- Explicit preservation of the working search, signup, payment and report contracts, and the non-goals list.

## (6) Essential fixes before use

1. Define a primary input for each service, so the four file-based services work in the central slot (F1).
2. Make the palette a hypothesis, require two compositions and add the anti-generic rejection test (F2).
3. Mark the catalogue facts as unverified candidates with required provenance (F3).
4. Set out which states are interactive vs. static, and frame performance numbers as baseline comparisons only (F4).
5. Give the Theme2Exsel assets path and limit large price sizing to the primary totals (F5, F6).

Over-prescription beyond the founder's stated preferences: the palette, the two-row chip layout and the exact price sizes. Keep them as defaults the designer can override, not as requirements. Nothing here implies any design has been built or tested.
