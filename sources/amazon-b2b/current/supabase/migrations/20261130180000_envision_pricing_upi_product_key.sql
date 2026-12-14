-- UPI migration step M11 (2026-11-30): the Envision pricing tables carry the listing's UPI product_key.
-- Contract docs/upi-v5/UPI-CONSUMER-CONTRACT.md section 3.2: listing state (price, MOQ, stock, hold status) stays keyed by the
-- listing (store_id = the WooCommerce product id); product_key rides along as a column. It is set only when the resolver returned
-- RESOLVED; otherwise it is NULL and upi_status says why (section 2). Never a placeholder key, and never a foreign key into upi.*,
-- because a key can retire on a merge (readers pass it through upi.active_product_key before joining).
-- Additive and nullable: existing writers keep working, and the new columns stay NULL until ENVISION_UPI_IDENTITY=1 (dark).
-- Writers: scripts/t2x_envision/set_prices_db.py and envision_status_db.py (they detect these columns before using them).
BEGIN;
SET LOCAL lock_timeout = '5s';

ALTER TABLE app.envision_product_pricing
  ADD COLUMN IF NOT EXISTS product_key bigint,
  ADD COLUMN IF NOT EXISTS upi_status  text;
ALTER TABLE app.envision_product_pricing DROP CONSTRAINT IF EXISTS ck_envision_pricing_upi;
ALTER TABLE app.envision_product_pricing ADD CONSTRAINT ck_envision_pricing_upi CHECK (
  (upi_status IS NULL OR upi_status IN ('RESOLVED', 'UNKNOWN', 'AMBIGUOUS', 'CONFLICT', 'INVALID'))
  AND (product_key IS NULL OR upi_status = 'RESOLVED'));
CREATE INDEX IF NOT EXISTS ix_envision_product_pricing_product_key
  ON app.envision_product_pricing (product_key) WHERE product_key IS NOT NULL;
COMMENT ON COLUMN app.envision_product_pricing.product_key IS 'UPI product_key of the listing (RESOLVED only; NULL otherwise). Not public (contract 4.10).';
COMMENT ON COLUMN app.envision_product_pricing.upi_status IS 'UPI resolver status for the listing: RESOLVED, UNKNOWN, AMBIGUOUS, CONFLICT or INVALID.';

-- product_key is internal (contract 4.9/4.10): the cross-project ITScope login (itscope_funnel, scripts/operations/itscope_golive)
-- holds a table-level SELECT on this table, which would cover the new columns. Narrow it to the columns it had before; its planner
-- (Scraper-app envision_source.py) reads only ean13 and status. Done first, in the same transaction (Codex M11 R2-001).
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'itscope_funnel') THEN
    REVOKE SELECT ON app.envision_catalogue_status FROM itscope_funnel;
    GRANT SELECT (store_id, sku, ean13, status, synced_utc, source_plan) ON app.envision_catalogue_status TO itscope_funnel;
  END IF;
END
$$;

ALTER TABLE app.envision_catalogue_status
  ADD COLUMN IF NOT EXISTS product_key bigint,
  ADD COLUMN IF NOT EXISTS upi_status  text;
ALTER TABLE app.envision_catalogue_status DROP CONSTRAINT IF EXISTS ck_envision_catalogue_status_upi;
ALTER TABLE app.envision_catalogue_status ADD CONSTRAINT ck_envision_catalogue_status_upi CHECK (
  (upi_status IS NULL OR upi_status IN ('RESOLVED', 'UNKNOWN', 'AMBIGUOUS', 'CONFLICT', 'INVALID'))
  AND (product_key IS NULL OR upi_status = 'RESOLVED'));
CREATE INDEX IF NOT EXISTS ix_envision_catalogue_status_product_key
  ON app.envision_catalogue_status (product_key) WHERE product_key IS NOT NULL;
COMMENT ON COLUMN app.envision_catalogue_status.product_key IS 'UPI product_key of the listing (RESOLVED only; NULL otherwise). Not public (contract 4.10).';
COMMENT ON COLUMN app.envision_catalogue_status.upi_status IS 'UPI resolver status for the listing: RESOLVED, UNKNOWN, AMBIGUOUS, CONFLICT or INVALID.';

COMMIT;

-- Rollback (drops only the M11 columns; no other data is touched):
-- BEGIN;
-- DROP INDEX IF EXISTS app.ix_envision_product_pricing_product_key;
-- DROP INDEX IF EXISTS app.ix_envision_catalogue_status_product_key;
-- ALTER TABLE app.envision_product_pricing DROP CONSTRAINT IF EXISTS ck_envision_pricing_upi, DROP COLUMN IF EXISTS product_key, DROP COLUMN IF EXISTS upi_status;
-- ALTER TABLE app.envision_catalogue_status DROP CONSTRAINT IF EXISTS ck_envision_catalogue_status_upi, DROP COLUMN IF EXISTS product_key, DROP COLUMN IF EXISTS upi_status;
-- DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'itscope_funnel') THEN
--   REVOKE SELECT (store_id, sku, ean13, status, synced_utc, source_plan) ON app.envision_catalogue_status FROM itscope_funnel;
--   GRANT SELECT ON app.envision_catalogue_status TO itscope_funnel; END IF; END $$;
-- COMMIT;
