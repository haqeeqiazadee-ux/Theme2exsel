# theme2exsel suite

The sellable theme2exsel package: companion plugin, child theme, demo content, buyer documentation and the
build that turns the canonical theme (kept in the amazon-dropship-scoring repository) into ThemeForest zips.

| Path | What |
|---|---|
| `plugin/theme2exsel-core/` | companion plugin: setup wizard, WP-CLI `wp theme2exsel setup`, demo importer, modules |
| `child/theme2exsel-child/` | child theme |
| `demo/site.json` | example config for one-command setup |
| `docs/documentation/` | buyer documentation (HTML) |
| `licensing/` | GPL text and bundled-asset credits |
| `build/make_demo.py` | regenerates the demo catalogue and its original images |
| `build/package_suite.py` | packages theme + plugin + child + docs into `dist/` with static checks |
| `build/e2e_fresh_site.py` | blank WordPress → install zips → setup → storefront checks |

Contract and gates: `BUILD-SPEC.md`.

```
python build/make_demo.py
python build/package_suite.py --theme <path to theme2exsel>
python build/e2e_fresh_site.py
```
