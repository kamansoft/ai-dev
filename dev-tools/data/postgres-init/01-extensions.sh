#!/bin/sh
# Runs once, when the Postgres data directory is created. Every database made later is a copy of template1, so putting the extensions
# there gives every project's database pgvector, pgcrypto and uuid-ossp without further steps.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname template1 <<'SQL'
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
SQL
