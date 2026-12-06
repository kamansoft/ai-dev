# dev-tools/data: the shared data stack

One Postgres with pgvector, shared by every wired project on this machine, plus optional Redis and DynamoDB Local. Standalone: its own
containers, network, volume and ports (see `config/ai-dev.env`). Nothing here reaches outside the toolkit.

## Why one instance and not one per project

A database per project would cost a Postgres process each and a new port to remember each time. One instance keeps the footprint small; the
isolation is one **database** per project (`seed.sh`), which is enough for local development.

## What runs

| Service | Container | On the shared network | From the host | Started by |
|---|---|---|---|---|
| Postgres 17 + pgvector, pgcrypto, uuid-ossp | `<prefix>-postgres` | `<prefix>-postgres:5432` | `127.0.0.1:25432` | `up.sh` |
| Redis 7 | `<prefix>-redis` | `<prefix>-redis:6379` | `127.0.0.1:26379` | `up.sh --with redis` |
| DynamoDB Local (in memory) | `<prefix>-dynamodb` | `<prefix>-dynamodb:8000` | `127.0.0.1:28000` | `up.sh --with dynamodb` |

Host ports are bound to the loopback only. Names, ports and the Postgres image come from `config/ai-dev.env` (override in
`config/ai-dev.local.env`). The three extensions are created in `template1`, so every database made by `seed.sh` has them.

## Commands

All scripts are in `bin/`. They are safe to run again.

| Script | What it does |
|---|---|
| `up.sh [--with redis,dynamodb]` | Creates the network, generates the Postgres password on the first start, starts the stack and waits until it is healthy. |
| `seed.sh [<db>] [--quiet]` | Creates the project's database (default: `AIDEV_PGDATABASE` of the wired repository) and writes the password file the project's compose override reads. |
| `connect.sh [<db>] [psql args]` | `psql` inside the container, no password needed. |
| `status.sh [--json]` | Network, containers, health, pgvector and the databases with their size. |
| `reset.sh <db> --yes` | Drops and recreates one database. Destructive. |
| `down.sh [--volumes --yes]` | Stops the stack and keeps the data. With `--volumes --yes` it also deletes every project's database. |

`run.sh up` of a wired project runs `seed.sh` by itself when the stack is healthy and prints a hint when it is not.

## How a project reaches it

The compose override written by the installer (region `database`) gives the application `PGHOST=<prefix>-postgres`, `PGPORT`, `PGDATABASE`
and `PGUSER`, and loads `PGPASSWORD` from the project's `env/database.env`. Both containers are on the shared network, so the name resolves
without `host.docker.internal`.

## Secrets

`env/` holds the generated superuser password (class A): git-ignored, mode 600, never printed by any script. The project's `database.env`
carries the same value into the application; it is also class A. Do not run `docker compose config` in a wired repository (it expands
`env_file` values); use `docker compose config --quiet` to validate.

## Tests

`tests/phase2-verify.sh` runs everything above against a throwaway copy (prefix `spk2p`) and asserts that nothing else changed.
