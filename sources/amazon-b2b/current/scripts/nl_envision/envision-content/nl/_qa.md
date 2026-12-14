# Drafting QA

Task ID: NL-ENV-PAGES-20261209. Agent: codex.

## Checker evidence

Command: `python check_nl.py`. Exit code: 0.

Final checker stdout is saved verbatim in `_checker.txt`. A second run followed repair of three subsequent output edits detected during the final audit: localized month names in the privacy and sale terms pages, and a landing contact URL changed to `/nl/contact/`. The final files restore the card's exact source dates and `/contact-us/` link.

```text
privacy-policy OK | en 12421 nl 13925 chars
returns-policy OK | en 4246 nl 4901 chars
terms-and-conditions-of-sale OK | en 11202 nl 12958 chars
about-us OK | en 4123 nl 4420 chars
request-quote OK | en 2330 nl 2361 chars
thank-you OK | en 197 nl 187 chars
contact-us OK | en 25 nl 25 chars
faqs OK | en 20 nl 20 chars
my-account OK | en 107 nl 105 chars
cart OK | en 18 nl 18 chars
checkout OK | en 22 nl 22 chars
track-your-order OK | en 28 nl 28 chars
blog OK | en 0 nl 0 chars
landing OK | 761 chars
VERDICT PASS
```

## Additional QA

- Exact HTML tag/attribute comparison passed, excluding only the permitted translation of title/alt values. The iframe title was translated.
- Every shortcode and cancellation-form placeholder is unchanged.
- Reviewed unchanged visible-text segments: only preserved names, addresses, identifiers, numbers, symbols and punctuation remain.
- Source files and checker hashes are recorded in `_source_hashes.json` and verified after drafting.
- Landing page: one h1, one h2, six bullets, exactly the two specified relative links, and an English-catalogue notice. Facts are limited to `_home_facts.json`.
- All JSON reads/writes used Python with explicit UTF-8 and `ensure_ascii=False`. Translation literals were supplied through file tools, not shell command text.
- No network, subagents, commits, stash or reset. No existing knowledge graph was present. Shared-brain search completed; no code changes were required.

## Limits and handoff

- Machine drafts only. No live publishing, browser/interface verification, independent legal review or separate-session final QA was performed in this drafting run.
- Clause 9.1's source ambiguity and exact-preservation choices are documented in `_notes.md`.
- Global AI-Code-Change-Log.xlsx update is pending: the card restricts mutations to `nl/`, and this session has no write access to the workbook location. It was not updated. Task ID above is reserved for the handoff.
- Files delivered: the 13 page JSON files, `landing.json`, `_notes.md`, `_qa.md`, `_checker.txt`, and `_source_hashes.json`, all under `nl/`. The temporary `_translations.json` staging file was created and removed within `nl/`.
