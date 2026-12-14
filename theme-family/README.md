# theme2exsel family

Eight site variations of the theme2exsel 1.2.5-dev parent, built for the briefs in the repository root (START-CLAUDE.md).

| Path | What |
|---|---|
| `base/theme2exsel/` | The exact reference plus delta D1 (`base/PARENT-DELTA.json`) |
| `variants/<slug>/` | Eight thin child themes, generated from `config/sites/` |
| `plugins/theme2exsel-platform-bridge/` | Site profiles, gates, view models, intake, downloads, contracts |
| `config/sites/<ID>.json` | Site profiles (schema: `schemas/site-profile.schema.json`) |
| `fixtures/` | Labelled preview fixtures (non-production only) |
| `tests/` | Python unittest suite driving PHP harnesses over the real code |
| `tools/` | Verification, validation, sync, ledgers, packaging, browser checks |
| `dist/` | Deterministic packages, site kits, SHA256SUMS |
| `docs/` | Report, traceability, module coverage, decisions, tests, install, resume |

Start with `docs/IMPLEMENTATION-REPORT.md`.
