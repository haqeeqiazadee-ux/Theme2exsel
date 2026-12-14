-- Envision catalogue MOQ status (2026-11-11): one row per published envision-connect.com product with the status class of its
-- Product Metadata tab row (scripts/t2x_envision/moq_sync.py status_class), or no_row / conflict / awaiting_moq when the tab has no
-- usable answer. Written by scripts/t2x_envision/envision_status_db.py (moq_sync.py --record-status, once per daily cycle), the whole
-- table replaced in one transaction each time. Read by the ITScope planner (Scraper-app services/feed-management/itscope/
-- envision_source.py reads ean13 and status) to plan supplier-price lookups for the Envision catalogue.
-- Service-side only: RLS on and no policies, so only the admin connection reads or writes it.
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE TABLE IF NOT EXISTS app.envision_catalogue_status (
  store_id     bigint PRIMARY KEY,
  sku          text NOT NULL,
  ean13        text CHECK (ean13 IS NULL OR ean13 ~ '^[0-9]{13}$'),
  status       text NOT NULL CHECK (status IN ('ok', 'needs_supplier_price', 'needs_size', 'needs_selling_price', 'not_viable', 'dhl_error', 'provisional_duty', 'unknown', 'awaiting_moq', 'conflict', 'no_row')),
  synced_utc   timestamptz NOT NULL,
  source_plan  text NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_envision_catalogue_status_ean13 ON app.envision_catalogue_status (ean13) WHERE ean13 IS NOT NULL;
COMMENT ON TABLE app.envision_catalogue_status IS 'Envision MOQ status per published store product (moq_sync status class, or no_row / conflict / awaiting_moq). Replaced whole once a day by envision_status_db.py; read by the ITScope planner (ean13, status).';
ALTER TABLE app.envision_catalogue_status ENABLE ROW LEVEL SECURITY;
COMMIT;

-- ITScope read access: apply separately (founder or Codex), with the ITScope funnel login's real role name, which also needs
-- USAGE on schema app. Until then the planner reads no rows from this table and its receipt names the reason (envision_source).
-- GRANT SELECT ON app.envision_catalogue_status TO <itscope_funnel_role>;
-- CREATE POLICY envision_catalogue_status_itscope_read ON app.envision_catalogue_status FOR SELECT TO <itscope_funnel_role> USING (true);

-- Rollback:
-- BEGIN; DROP TABLE IF EXISTS app.envision_catalogue_status; COMMIT;
