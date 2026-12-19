# Launch, wiring and troubleshooting details

## Shared stacks (one per machine, never a second copy)

| Stack | Start | Holds |
| --- | --- | --- |
| data | `ai-dev/dev-tools/data/bin/up.sh [--with redis,dynamodb]` | Postgres + pgvector on host port `AIDEV_POSTGRES_PORT` (one database per project), optional Redis and DynamoDB Local |
| vector | `ai-dev/dev-tools/vector/bin/up.sh` | Qdrant code index and the MCP servers (skill `aidev-vector-stack`) |

Both live on the shared network `AIDEV_NETWORK` (default `aidev-net`); the names are `<prefix>-postgres`, `<prefix>-vector`.

## Project wiring

`core/install.sh` (idempotent) creates the `ai-dev` link, the managed block in `.git/info/exclude`, the `local-dev/` folder with `project.env`, the compose override (once, compose-app only), `dgit.sh` (compose-app only) and the agent-kit links. `core/install.sh --check` is read-only and exits 1 on drift. The compose override is rendered from `ai-dev/dev-tools/core/templates/`; put project settings in its **Project extras** block, change managed regions in the template first (explicit confirmation).

## Database

The project's database name is `AIDEV_PGDATABASE` in `local-dev/project.env`. Create it and the password file: `ai-dev/dev-tools/data/bin/seed.sh` (also done by `run.sh up`). Shell: `ai-dev/dev-tools/data/bin/connect.sh [<db>] [psql args]` (no password needed). Inside the application container the variables `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` are set by the override and `PGPASSWORD` comes from `local-dev/env/database.env` (class A). `docker compose config` prints that value: use `docker compose config --quiet` to validate.

## The probe

`core/probe.sh` is a throwaway `aidev-workbench:local` container (the shared workbench) in the application's network namespace (or on the shared network when the application is down), built on first use. It sees only folders passed with `--mount <dir>` (same path, read-write) and variables passed with `--env NAME`, and has no Docker CLI. A harness therefore keeps Docker steps (`docker exec ... psql`, `docker logs`) in a host-side driver and runs requests, JSON handling and report rendering through the probe.

## Git inside the container

Commands that can run hooks (commit, rebase, pull, push) go through `./dgit.sh`, which runs git inside the running application container, when that file exists in the repository root (compose-app). Otherwise use plain git and run the repository's checks in a throwaway container first.

## Ports

Application `AIDEV_API_PORT`, health `AIDEV_HEALTH_PORT`, Postgres `AIDEV_POSTGRES_PORT`, Qdrant `AIDEV_QDRANT_HTTP_PORT`. All come from `ai-dev/config/ai-dev.env`; per-project ports from `ai-dev/registry/ports.tsv`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Application cannot reach the database | data stack running? (`data/bin/status.sh`); `run.sh doctor`; was `seed.sh` run? |
| Port already in use | `docker ps`; another project owns it; ask before stopping it |
| Database missing | run `seed.sh`; check `AIDEV_PGDATABASE` |
| Missing env value | do not read `.env`; use the hand-off in [secrets](secrets.md) |
| Override out of date | `install.sh --check`, then ask for `install.sh --refresh` |
