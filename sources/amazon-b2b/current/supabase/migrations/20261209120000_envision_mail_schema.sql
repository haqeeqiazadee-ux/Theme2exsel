CREATE SCHEMA IF NOT EXISTS envision_mail;
SET search_path TO envision_mail;

CREATE TABLE IF NOT EXISTS meta (key text PRIMARY KEY, value text NOT NULL);
CREATE TABLE IF NOT EXISTS suppression (entry text PRIMARY KEY, reason text NOT NULL, source text NOT NULL, note text NOT NULL DEFAULT '', added_utc text NOT NULL);
CREATE TABLE IF NOT EXISTS unsub_tokens (token text PRIMARY KEY, store_ts text NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS sent (
  id bigserial PRIMARY KEY, send_ref text NOT NULL UNIQUE, email_hash text NOT NULL, campaign text NOT NULL, kind text NOT NULL,
  ts_epoch bigint NOT NULL, ts_utc text NOT NULL, status text NOT NULL, message_id text NOT NULL DEFAULT '', basis text NOT NULL DEFAULT '',
  basis_evidence text NOT NULL DEFAULT '', token text NOT NULL DEFAULT '', subject_hash text NOT NULL DEFAULT '', batch text NOT NULL DEFAULT '',
  utm text NOT NULL DEFAULT '', mailbox text NOT NULL DEFAULT '', offer_evidence text NOT NULL DEFAULT '', note text NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS sent_hash ON sent(email_hash, campaign, kind);
CREATE INDEX IF NOT EXISTS sent_msgid ON sent(message_id);
CREATE TABLE IF NOT EXISTS refusals (id bigserial PRIMARY KEY, ts_utc text NOT NULL, campaign text NOT NULL, batch text NOT NULL DEFAULT '', email_hash text NOT NULL, stage text NOT NULL, reason text NOT NULL);
CREATE TABLE IF NOT EXISTS intro_company (company_number text PRIMARY KEY, email_hash text NOT NULL, send_ref text NOT NULL, trade text NOT NULL, ts_epoch bigint NOT NULL, ts_utc text NOT NULL);
CREATE TABLE IF NOT EXISTS intro_log (id bigserial PRIMARY KEY, ts_utc text NOT NULL, send_ref text NOT NULL, company_number text NOT NULL, address text NOT NULL, trade text NOT NULL, template_sha text NOT NULL, lot_url text NOT NULL, source text NOT NULL, status text NOT NULL);
CREATE TABLE IF NOT EXISTS intro_halt (day text PRIMARY KEY, reason text NOT NULL, ts_utc text NOT NULL);
CREATE TABLE IF NOT EXISTS register_cache (number text PRIMARY KEY, name text NOT NULL, norm_name text NOT NULL, category text NOT NULL, status text NOT NULL, origin text NOT NULL, postcode text NOT NULL DEFAULT '', checked_utc text NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS state (key text PRIMARY KEY, value jsonb NOT NULL, updated_utc timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS evidence_index (business text NOT NULL, key text NOT NULL, system text NOT NULL, record_id text NOT NULL, updated_utc timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(business,key));
CREATE TABLE IF NOT EXISTS lead_pool (id bigserial PRIMARY KEY, company_number text NOT NULL, email text NOT NULL, payload jsonb NOT NULL, updated_utc timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS lead_pool_company ON lead_pool(company_number, email);

INSERT INTO meta(key,value) VALUES ('schema_version','1') ON CONFLICT(key) DO NOTHING;

DO $block$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['meta','suppression','unsub_tokens','sent','refusals','intro_company','intro_log','intro_halt','register_cache','state','evidence_index','lead_pool']
  LOOP
    EXECUTE format('ALTER TABLE envision_mail.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('REVOKE ALL ON TABLE envision_mail.%I FROM anon, authenticated, public', t);
  END LOOP;
END $block$;
REVOKE ALL ON SCHEMA envision_mail FROM anon, authenticated, public;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA envision_mail FROM anon, authenticated, public;
