-- Day 16: a database user that can only READ two tables. Run once as the admin user:
--   psql "$DATABASE_URL" -f day16_text2sql/setup_readonly.sql
-- This is the real safety net: even SQL that slips past the validator cannot change data.

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sql_bot') THEN
    CREATE ROLE sql_bot LOGIN PASSWORD 'change-me-readonly';
  END IF;
END $$;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM sql_bot;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;          -- nobody but the owner may create tables
GRANT CONNECT ON DATABASE bootcamp TO sql_bot;
GRANT USAGE ON SCHEMA public TO sql_bot;
GRANT SELECT ON vendors, payments TO sql_bot;         -- the allow-list, enforced by Postgres itself

ALTER ROLE sql_bot SET default_transaction_read_only = on;   -- every transaction starts read-only
ALTER ROLE sql_bot SET statement_timeout = '5s';             -- no runaway queries
