#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 <<'SQL'
\getenv reader READER_PASSWORD
\getenv meta METADATA_PASSWORD
SELECT 'CREATE ROLE edtech_meta LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='edtech_meta') \gexec
SELECT 'CREATE ROLE edtech_reader LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname='edtech_reader') \gexec
ALTER ROLE edtech_meta PASSWORD :'meta';
ALTER ROLE edtech_reader PASSWORD :'reader';
ALTER DATABASE superset OWNER TO edtech_meta;
SELECT 'CREATE DATABASE analytics' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname='analytics') \gexec
REVOKE ALL ON DATABASE analytics FROM PUBLIC;
GRANT CONNECT ON DATABASE analytics TO edtech_reader;
REVOKE CONNECT ON DATABASE superset FROM PUBLIC;
ALTER ROLE edtech_reader SET default_transaction_read_only TO on;
SQL
