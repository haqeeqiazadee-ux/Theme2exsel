# F1 implementation report

Task: F1-20261117-CODEX-1225; agent: codex; validated 2026-11-17 UTC.
Reuse decision: extend_existing. Inspected app, turn, config, spend, provider-calls,
host-bindings, tracing/redact, rate limiter, test helpers and three existing tests.
Checkpoints: service/worktree scope, reuse, contracts, implementation, privacy and QA.

Files changed (all relative to services/envision-assistant):
- src/app.ts: media route, isolated parser, auth/rates/counters, deadline, health.
- src/bootstrap.ts: constructs the provider after installing the egress guard.
- src/config.ts: enable/model/minute/hour configuration (defaults true/turbo/6/30).
- src/media.ts: injected interface and Groq AI SDK transcription adapter.
- src/tracing/redact.ts: conservative Unicode name patterns after redactText.
- src/shims/optional-xenova.d.ts: type boundary for an existing optional root import;
  fixes standalone tsc's missing-module error without installing that package.
- test/f1-media-redact.test.ts: 71 tests, including real SDK with mocked fetch.
- F1_REPORT.md: this report.
Build regenerated ignored dist/{app,bootstrap,ingest-cli,eval-cli}.mjs,
dist/meta.json and dist/build-info.json. No root library/dependency/git edits.

Response and error shapes:
- 200 {"kind":"audio","text":"<collapsed transcript, at most 500 chars>"}
  Empty/whitespace-only transcripts return {"kind":"audio","text":""}.
- 400 {"error":"invalid_body"} for strict schema/base64/decoded-size/JSON errors.
- 413 {"error":"invalid_body"} when the media JSON exceeds the 2 MB parser limit.
- 401 {"error":"assertion_rejected","reason":"<existing verifier reason>"}
- 503 {"error":"ai_unavailable","fallback":"plain_search"} for auth/rate store failure.
- 503 {"error":"media_unavailable"} without media deps or when disabled.
- 429 {"error":"rate_limited","reason":"per_minute|per_hour|per_day"}
  with Retry-After in seconds (reason is one of those three strings).
- 504 {"error":"media_timeout"}; 502 {"error":"media_failed"}.
- GET /health adds media:boolean, requiring provider, enabled config, auth and Redis.

Spend: existing spend.ts prices tokens, not audio seconds. No duration is trusted
or invented. Each admitted media attempt uses the existing turns:<sid> per-day
request counter (shared with turns), plus its separate media minute/hour limits.
No dollar/token spend is recorded for STT; this is the card's permitted fallback.

Privacy: audio and transcripts stay in memory, go only to STT/browser, and never
enter Redis, logs, session state, LangSmith or Langfuse. Parser errors are withheld
from Express's default logger; failures log allowlisted codes only. SDK warnings
are withheld. No screening or second model call occurs; a later turn is guarded.
SDK adapter preserves MIME, disables retries, accepts empty transcripts; the
20-second deadline aborts the existing egress context. Allowlist is unchanged.

Validation (PowerShell uses npx.cmd because npx.ps1 execution is disabled):
- VITEST_MAX_WORKERS=2 npx vitest run --configLoader native --no-cache: PASS,
  25 files / 388 tests, including all 71 F1 tests (94.87 seconds).
- npx tsc -p tsconfig.json --noEmit: PASS (exit 0).
- node build.mjs: PASS (exit 0, app.mjs 299021 bytes, 24 root-library inputs).
- git diff --check: PASS. Reviewed source diff and generated adapter tests.

Limitations: unrestricted default workers twice failed the existing 60 ms lease
heartbeat test in c1-r1-fixes.test.ts (387/388 passed on final unrestricted run).
Two workers pass without changing that test or production lease behaviour.
Existing MaxListenersExceededWarning messages remain in the suite.
No network/live-provider proof, commits, branches or pushes performed.
Graphify CLI failed locally; explicit requested source reads supplied evidence.
External workbook/shared-brain logging is pending: the card forbids outside writes.
