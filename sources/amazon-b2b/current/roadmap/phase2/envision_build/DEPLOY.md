# DEPLOY — envision-connect.com Amazon-exact homepage (STAGING ONLY)

Task card: `s5-envision-homepage-001`
Artifacts: `roadmap/phase2/envision_build/`

> **HOST ACCESS DOES NOT EXIST YET.** envision-connect.com is **not** on the SSH
> account that serves fairfields.shop (`integrations/wp_theme/theme_deploy.py`
> `SITES` has no envision entry — see its inline note). Every SSH/SFTP/wp-cli step
> below is therefore **`BLOCKED-ON-SSH`** and must not be run until the founder
> supplies envision's host, port, user, docroot, and password. The **build
> artifacts are complete and verified**; only the server steps are pending.
>
> **STAGING ONLY.** When access lands, every path targets the **staging** clone and
> the **electro-child** theme — never the live/production docroot. Live promotion
> is a separate, controller-gated decision (Milestone M2: first write to a new
> external system).

---

## 0. What ships

| Artifact | Deploy target | Purpose |
|---|---|---|
| `amazon-home.php` | `wp-content/themes/electro-child/amazon-home.php` | WordPress **page template** ("Amazon Home (envision-connect.com)"). Echoes baked markup; trivial PHP, **no live DB queries**. |
| `homepage.html` | *(not deployed — reference/preview only)* | Standalone copy of the exact same markup for local preview / diffing. |
| `slots.json` | *(not deployed — build input)* | Deterministic selection output. |
| `woo_products_cache.json` | *(not deployed — build input)* | Cached read-only Woo pull so rebuilds are offline. |
| `image_verify_cache.json` | *(not deployed — build input)* | Per-store image verification cache. |

Content is **baked at generation time**. To refresh, re-run the pipeline (step 5)
and re-upload `amazon-home.php` — no server database work required.

---

## 1. Pre-flight (local — already done and passing)

```bash
# 1) pull envision's live catalogue (READ ONLY) + build the deterministic slots
python roadmap/phase2/envision_build/envision_slot_selector.py
#    -> woo pull: products=2000 categories=201 requests=23 writes=0
#    -> slots.json OK | it_cards=8 beauty_cards=4 total_cards=12 new_strip=20 deals=20

# 2) render + self-verify (image verification runs at generation time)
python roadmap/phase2/envision_build/generate_envision_homepage.py
#    -> expect: "generate OK=True | ... missing=0 ... stars=0 wasprice=0 ... unbalanced=0"
```

If `OK=True` is not printed, **stop** — do not deploy.

> Offline rebuilds: after the first pull, `envision_slot_selector.py` reads
> `woo_products_cache.json` (0 HTTP calls). Pass `--refresh` only to re-pull the
> live catalogue; pass `--refresh-images` to `generate_envision_homepage.py` to
> re-verify every image URL.

---

## 2. `BLOCKED-ON-SSH` — Provision the envision host entry

Before any server step, add envision to `integrations/wp_theme/theme_deploy.py`
`SITES` (the founder must supply these):

```python
# BLOCKED-ON-SSH: fill from the founder's envision hosting details
"envision": {
    "docroot": "<envision-wp-docroot>",              # e.g. ~/domains/envision-connect.com/public_html
    "url": "https://envision-connect.com",
    "password_key": "WP_SSH_PASSWORD_ENVISION",       # already present in .env.local
},
```

`.env.local` must carry the envision box's `WP_SSH_HOST` / `WP_SSH_PORT` /
`WP_SSH_USER` (the fairfields values will **not** work — different host).
`WP_SSH_PASSWORD_ENVISION` is already present.

---

## 3. `BLOCKED-ON-SSH` — Staging clone + Electro activation

Reuse the existing pattern (subdir staging clone, uploads symlinked, `stg_` table
prefix, basic-auth + `noindex`, electro-child activated **on staging only**):

```bash
# BLOCKED-ON-SSH
python integrations/wp_theme/staging_setup.py --site envision
# -> creates https://envision-connect.com/staging-fx7/ ; prints STAGING URL + basic-auth creds
```

Live site is never modified by this step.

---

## 4. `BLOCKED-ON-SSH` — Electro 3.5.0 → 3.7.0 update (with backup)

envision runs Electro **3.5.0**; the baked template assumes the 3.7.0 parent
(same as fairfields staging). Use the theme-deploy pattern — it **backs up the
current themes first**, then installs `--force`, and only activates when
`--activate` is passed (founder-gated):

```bash
# BLOCKED-ON-SSH — install/update parent + child (backup lands in ~/theme-backups/<ts>/)
python integrations/wp_theme/theme_deploy.py --site envision
# founder-gated activation (STAGING first, verify, only then consider live):
# python integrations/wp_theme/theme_deploy.py --site envision --activate
```

Rollback: `~/theme-backups/<ts>/themes-envision.tar.gz` → untar over
`wp-content/themes/`.

---

## 5. `BLOCKED-ON-SSH` — Upload the template + bind the front page

```bash
# BLOCKED-ON-SSH — set to the STAGING box only
STAGING_HOST="<envision-staging-ssh-host>"
STAGING_USER="<envision-staging-ssh-user>"
STAGING_DOCROOT="<envision-staging-wp-docroot>"        # e.g. .../public_html/staging-fx7
STAGING_THEME="wp-content/themes/electro-child"

# 5a. back up any existing template
ssh "$STAGING_USER@$STAGING_HOST" \
  "cp -a $STAGING_DOCROOT/$STAGING_THEME/amazon-home.php \
        $STAGING_DOCROOT/$STAGING_THEME/amazon-home.php.bak.$(date +%Y%m%dT%H%M%S) 2>/dev/null || true"

# 5b. upload the generated template
sftp "$STAGING_USER@$STAGING_HOST" <<SFTP
put roadmap/phase2/envision_build/amazon-home.php $STAGING_DOCROOT/$STAGING_THEME/amazon-home.php
SFTP

# 5c. create/reuse the page, bind the template, set it as the staging front page
ssh "$STAGING_USER@$STAGING_HOST" "cd $STAGING_DOCROOT && bash -s" <<'WPCLI'
set -e
PAGE_ID=$(wp post list --post_type=page --title='Amazon Home' --field=ID --format=ids | head -n1)
if [ -z "$PAGE_ID" ]; then
  PAGE_ID=$(wp post create --post_type=page --post_status=publish --post_title='Amazon Home' --porcelain)
fi
wp post meta update "$PAGE_ID" _wp_page_template 'amazon-home.php'
wp option update show_on_front 'page'
wp option update page_on_front "$PAGE_ID"
echo "AMAZON_HOME_PAGE_ID=$PAGE_ID"
WPCLI
```

---

## 6. `BLOCKED-ON-SSH` — Disable page caching for the template (htaccess)

The page is static markup but hot-links product images; make sure no aggressive
edge/page cache serves a stale build. On the **staging** docroot only:

```bash
# BLOCKED-ON-SSH — append a no-cache rule for the Amazon Home front page (staging .htaccess)
ssh "$STAGING_USER@$STAGING_HOST" "cat >> $STAGING_DOCROOT/.htaccess" <<'HT'

# --- envision Amazon Home: no-cache (staging) ---
<IfModule mod_headers.c>
  <If "%{THE_REQUEST} =~ m#^GET\s/(staging-fx7/)?(\?.*)?\s#">
    Header set Cache-Control "no-store, no-cache, must-revalidate, max-age=0"
    Header set Pragma "no-cache"
  </If>
</IfModule>
HT
# If LiteSpeed/LSCache or a CDN is active, also exclude the front page there.
```

---

## 7. Verification (run against STAGING after deploy)

```bash
# BLOCKED-ON-SSH
STAGING_URL="https://<envision-staging-domain>"     # STAGING only

# 7a. front page is our template
curl -fsS "$STAGING_URL/" | grep -q 'envision-connect.com'          && echo "OK wordmark"
curl -fsS "$STAGING_URL/" | grep -q 'New at envision-connect.com'   && echo "OK new-arrivals strip"

# 7b. compliance guards — these MUST print 0
echo -n "star-rating chars: "; curl -fsS "$STAGING_URL/" | grep -oiE 'star-rating|&#9733;' | wc -l
echo -n "was-price/RRP/del: "; curl -fsS "$STAGING_URL/" | grep -oiE 'was €|was EUR|<del|RRP|list price' | wc -l
echo -n "'Best sellers'   : "; curl -fsS "$STAGING_URL/" | grep -oc 'Best sellers'   # honesty: 0 (store has no sales)

# 7c. EUR pricing + honest deal labels present
echo -n "EUR prices:        "; curl -fsS "$STAGING_URL/" | grep -oE 'EUR&nbsp;[0-9]' | wc -l   # > 0
echo -n "honest deals:      "; curl -fsS "$STAGING_URL/" | grep -oc 'vs Amazon price'          # 20
```

Manual browser checks on STAGING:

- [ ] Header shows **Inc VAT / Ex VAT** toggle; clicking **Ex VAT** divides every
      displayed price by **1.21** and appends "ex VAT". Toggling back restores inc-VAT
      labels. (Presentational only — no stored price changes.)
- [ ] Wordmark reads `envision-connect.com`; "Deliver to European Union".
- [ ] Twelve department cards render 2×2 tiles (8 IT roll-ups + 4 beauty/health);
      every tile has an image (broken images auto-hide).
- [ ] "New at envision-connect.com" strip — **not** "Best sellers" (the store has no
      recorded sales; a sales ranking would be fabricated).
- [ ] "Today's deals" cards read "Save EUR X vs Amazon price" (the 20 clean Qogita
      competitive lines, positive saving only).
- [ ] No numeric star rating and no was-price anywhere.

---

## 8. Content refresh cycle

```bash
python roadmap/phase2/envision_build/envision_slot_selector.py --refresh   # re-pull live catalogue
python roadmap/phase2/envision_build/generate_envision_homepage.py         # must print OK=True
# BLOCKED-ON-SSH: re-upload only the template (page + front-page binding persist)
# sftp put roadmap/phase2/envision_build/amazon-home.php $STAGING_DOCROOT/$STAGING_THEME/amazon-home.php
```

---

## 9. Rollback

```bash
# BLOCKED-ON-SSH — restore the most recent template backup (step 5a)
ssh "$STAGING_USER@$STAGING_HOST" \
  "cd $STAGING_DOCROOT/$STAGING_THEME && cp -a \$(ls -t amazon-home.php.bak.* | head -1) amazon-home.php"
# theme rollback: untar ~/theme-backups/<ts>/themes-envision.tar.gz over wp-content/themes/
```

---

## Notes / guardrails

- **BLOCKED-ON-SSH** — no envision host exists on the current account. Nothing in
  §2–§9 runs until the founder provides envision's SSH details.
- **STAGING ONLY** — no live docroot, no live front-page change, no store writes.
  The Woo pull is **read-only** (`GET` only; `woo_pull` records `write_calls: 0`).
- The template is **generated** — never hand-edit `amazon-home.php` on the server;
  edit the Python and regenerate (§8), or edits are lost on the next refresh.
- **Honesty**: bestsellers are withheld (zero recorded sales); deals are only the
  benchmark-backed Qogita competitive lines; no was-prices, no star ratings
  (DMCC 2024 / Omnibus). ~293 live SKUs are known to sell below cost — this page
  builds **no** "lowest price" slot from live prices (bestsellers-by-sales is not
  claimed either).
- Product images hot-link from envision's own WordPress uploads CDN
  (`envision-connect.com/wp-content/uploads/...`); a broken image auto-hides its
  tile. Since images are same-origin on the live/staging domain, hot-link blocking
  is not expected.
```
