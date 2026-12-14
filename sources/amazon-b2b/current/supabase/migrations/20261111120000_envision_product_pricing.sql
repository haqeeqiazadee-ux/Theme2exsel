-- Envision Set Prices results (founder 2026-11-11): per store product, the price without shipping, shipping per piece, the store
-- price with shipping included (ex and inc VAT) and the MOQ. Written by scripts/t2x_envision/set_prices_db.py on every apply.
-- Service-side only: RLS on and no policies, so only the admin connection reads or writes it.
BEGIN;
SET LOCAL lock_timeout = '5s';
CREATE TABLE IF NOT EXISTS app.envision_product_pricing (
  store_id       bigint PRIMARY KEY,
  sku            text NOT NULL,
  ean13          text,
  verdict        text NOT NULL CHECK (verdict IN ('price', 'hold')),
  price_ex_ship  numeric(12,2) CHECK (price_ex_ship IS NULL OR price_ex_ship > 0),
  ship_unit_ex   numeric(12,2) CHECK (ship_unit_ex IS NULL OR ship_unit_ex >= 0),
  shelf_ex       numeric(12,2) CHECK (shelf_ex IS NULL OR shelf_ex > 0),
  shelf_inc      numeric(12,2) CHECK (shelf_inc IS NULL OR shelf_inc > 0),
  moq            integer CHECK (moq IS NULL OR moq > 0),
  stock          integer,
  ship_basis     text,
  applied_utc    timestamptz NOT NULL,
  source_plan    text NOT NULL,
  CONSTRAINT ck_envision_pricing_priced CHECK (
    verdict = 'hold'
    OR (price_ex_ship IS NOT NULL AND ship_unit_ex IS NOT NULL AND shelf_ex IS NOT NULL AND shelf_inc IS NOT NULL AND moq IS NOT NULL
        AND shelf_ex = price_ex_ship + ship_unit_ex))
);
COMMENT ON TABLE app.envision_product_pricing IS 'Envision Set Prices: price ex VAT without shipping, shipping per piece (DHL MOQ shipment / MOQ), store price with shipping, MOQ. One row per WooCommerce product id.';
ALTER TABLE app.envision_product_pricing ENABLE ROW LEVEL SECURITY;
COMMIT;

-- Rollback:
-- BEGIN; DROP TABLE IF EXISTS app.envision_product_pricing; COMMIT;
