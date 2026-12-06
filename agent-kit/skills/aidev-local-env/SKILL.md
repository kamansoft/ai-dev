---
name: aidev-local-env
description: How to run, stop, debug and call an application locally in Docker with the ai-dev tooling - the shared network, launchers, the shared Postgres and vector stacks, ports, curl and the probe container, and how to handle secrets and missing env values. Use when starting or debugging the app, a port or container conflict, a database or migration question, a missing .env value, or any command that would run project tooling.
---

# Local environment

Everything runs in Docker, never on the host (no `npm`, `npx`, `node`, `python`, `pip`, `composer`, `php` and the like on the host; a guard blocks them). `core` below means `ai-dev/dev-tools/core/bin/`; run commands from the repository root. Details: [launch](references/launch.md). Secrets: [secrets](references/secrets.md): **read it before touching any env value**.

```mermaid
flowchart LR
  A["Your application container"] --- N(("aidev-net<br/>shared network"))
  N --- D[("aidev-postgres<br/>pgvector")]
  N --- V["aidev-vector<br/>Qdrant + MCP"]
  P["Probe container<br/>curl, jq, python"] -->|joins the application's network namespace| A
  H["Host"] -->|"127.0.0.1 ports"| A
```

## Decide by profile

`core/install.sh --check` prints the profile.

| Profile | What to run |
| --- | --- |
| `compose-app` | everything below: `core/run.sh`, `core/probe.sh`, `core/dgit.sh` |
| `node`, `python`, `php`, `library` | no application container: run the repository's own lint, test and build commands inside a throwaway container (`docker compose run --rm --no-deps <service> <cmd>`, or the container the README documents); skip launchers, ports and curl sections |
| `terraform`, `plain` | the repository's own validate or preview commands in a container |

## Start (compose-app)

1. Shared stacks, once per machine, only the ones the project needs: `ai-dev/dev-tools/data/bin/up.sh` (Postgres + pgvector; `--with redis,dynamodb` for those) and `ai-dev/dev-tools/vector/bin/up.sh` (code index and memory, skill `aidev-vector-stack`).
2. The application: `core/run.sh up` (`--build` to rebuild; `logs [service]`, `status`, `stop`, `doctor`). It creates the shared network, creates this project's database when the data stack is running, and starts only the application service. Do not use a plain `docker compose up`: the launcher prepares the network and the override.
3. Check: `docker compose ps`, or `core/run.sh status` (host port and network alias).

Ask before: stopping another project's containers, `down --volumes`, `reset`, anything that deletes data.

## Calls and checks

- Raw: `docker compose exec -T <service> curl ...` (inside the container the application listens on its own port, `AIDEV_APP_PORT` in `local-dev/project.env`).
- With `jq`, `bash` or `python3`: `core/probe.sh sh -c 'curl -s http://localhost:<port>/<path> | jq'`. Never pipe API output to `jq` on the host.
- Lint, typecheck, test: `docker compose exec <service> <repository command>` (or `docker compose run --rm --no-deps <service> <cmd>` when it is down). Commands per language: skill `aidev-coding-standards`.

## Which port is mine

Each project has its own host ports in `ai-dev/registry/ports.tsv` (written by `install.sh`, shown as `AIDEV_API_PORT` and `AIDEV_HEALTH_PORT` in `local-dev/project.env`). Check `docker ps` before starting.

## Stop and ask when

A required value is missing, a port or container belongs to another project, or a command would print a secret. Use the hand-off template in [secrets](references/secrets.md).
