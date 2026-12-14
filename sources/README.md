# Theme2exsel source collection

Collected from GitHub on 14 December 2026. The original repositories remain in place.

| Location | Contents |
| --- | --- |
| Repository root | Original `theme2exsel-suite` plugin, child theme, packaging and documentation; its four original branches and history remain available. |
| `amazon-b2b/current/roadmap/phase2/amazon_own/` | Main Theme2exsel theme, locale files, Envision Connect and shop variants, payment bridge, print-on-demand and other theme integration helpers. |
| `amazon-b2b/current/integrations/yousell/` | Services theme and integration plugins. |
| Other folders under `amazon-b2b/current/` | Related scripts, tests, localisation, edition research, build and QA material. |
| `yousell-admin/current/services/envision-assistant/` | Theme-facing assistant service, configuration, tests and fixtures. |
| `ARCHIVE-INVENTORY.tsv` | Every file in the current main-branch trees of the four filtered history archives, including bulk data and reports. |
| `CURRENT-FILE-HASHES.json` | Exact hashes and modes of the ordinary copied source files. |
| `VERIFICATION.json` | Source/ref, subtree, blob and archive verification results. |

## All historical variations

The original suite's four branches are copied directly. Additional historical variations are preserved in four self-contained, path-filtered Git bundles:

- `amazon-b2b/history.bundle.part-*`: Theme2exsel, Envision and T2X-named paths, localisation, merchandising and Services integration history.
- `amazon-b2b/integration-history-0.bundle.part-*` and `amazon-b2b/integration-history-1.bundle.part-*`: Additional theme-referencing paths and the complete `roadmap/phase2/amazon_own` integration directory.
- `yousell-admin/history.bundle`: Theme-facing assistant history.

Original source object IDs and corresponding filtered-history object IDs are recorded in the adjacent `SOURCE-REFS.json` and `INTEGRATION-*-REFS.json` files. Filtering rewrites commit IDs; source bytes, file paths and modes are retained. Refs without any selected file history are identified in these manifests. These are archives of existing variations, not a claim that every proposed edition was implemented.

Bulk generated reports and product-data exports are retained inside these archives rather than duplicated into `current/`. Clone an archive to recover any historical branch, tag or archived file. The `*-PARTS.json` manifests provide the ordered part names, sizes and SHA-256 hashes.

To reassemble a split bundle, run Python from this `sources` directory, replacing the prefix for the desired archive:

```python
from pathlib import Path
import shutil
prefix = Path("amazon-b2b/history.bundle")
with prefix.open("wb") as output:
    for part in sorted(prefix.parent.glob(prefix.name + ".part-*")):
        with part.open("rb") as source:
            shutil.copyfileobj(source, output)
```

Then run `git clone amazon-b2b/history.bundle recovered-theme-history` and `git -C recovered-theme-history branch -a`. Use a separate recovery folder for each bundle. The assistant bundle can be cloned directly.

## Scope and workflow preservation

The collection covers GitHub-committed Theme2exsel source and discovered supporting files from `haqeeqiazadee-ux/theme2exsel-suite`, `haqeeqiazadee-ux/Amazon-B2B` and `haqeeqiazadee-ux/yousell-admin` at the captured refs. The GitHub search found no additional matching repositories outside these and this destination. Live-server-only files, local uncommitted files, GitHub issues, pull requests, repository settings, secrets and expired Actions artifacts are outside this file collection.

Imported workflow files remain beneath `sources/.../current/`, so they are not active root GitHub Actions workflows. No source repository was renamed, deleted or redirected, and no deployments were changed. Existing source URLs and operational settings remain unchanged.
