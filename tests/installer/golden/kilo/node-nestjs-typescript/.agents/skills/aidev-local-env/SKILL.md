---
name: aidev-local-env
description: Run, stop, debug, and call an application locally in Docker with ai-dev tooling - shared network, launchers, shared Postgres/vector stacks, ports, curl/probe container, secrets handling. Use when starting/debugging the app, port/container conflict, database/migration question, missing .env value, or any command that would run project tooling. Trigger keywords: "run locally", "start app", "docker", "port", "probe", "curl", "database", "migration", "secrets", "environment".
---

# Local Environment

**Everything runs in Docker, never on the host.** No `npm`, `npx`, `node`, `python`, `pip`, `composer`, `php` on the host — a guard blocks them. `core` = `ai-dev/dev-tools/core/bin/`; run from repository root. Secrets: read [secrets](references/secrets.md) before touching any env value.

## Read First

Before any local env action:
1. Read `ai-dev/projects-dev-notes/<project>/local-dev/project.env` for `AIDEV_API_PORT`, `AIDEV_HEALTH_PORT`, `AIDEV_APP_PORT`, `AIDEV_APP_ALIAS`
2. Check `docker-compose.yml` for service names and `build:` sections
3. Read `ai-dev/registry/ports.tsv` for this project's host ports
4. Run `core/install.sh --check` to confirm profile

## Process

### Start (compose-app profile)
1. **Shared stacks** (once per machine, only what project needs):
   - Data: `ai-dev/dev-tools/data/bin/up.sh` (Postgres + pgvector; `--with redis,dynamodb` for those)
   - Vector: `ai-dev/dev-tools/vector/bin/up.sh` (code index + memory, skill `aidev-vector-stack`)
2. **Application**: `core/run.sh up` (`--build` to rebuild; `logs [service]`, `status`, `stop`, `doctor`)
   - Creates shared network, creates project's database, starts only application service
   - Do NOT use plain `docker compose up` — launcher prepares network and override
3. **Verify**: `docker compose ps` or `core/run.sh status` (shows host port + network alias)

### Calls & Checks
- **Raw curl**: `docker compose exec -T <service> curl ...` (app listens on `AIDEV_APP_PORT` from `project.env`)
- **With jq/bash/python**: `core/probe.sh sh -c 'curl -s http://localhost:<port>/<path> | jq'`
  - Never pipe API output to `jq` on the host
- **Lint/typecheck/test**: `docker compose exec <service> <repo-command>` (or `docker compose run --rm --no-deps <service> <cmd>` when down)
  - Commands per language: skill `aidev-coding-standards`

### Profile Decision
| Profile | Action |
| --- | --- |
| `compose-app` | Full workflow above |
| `node`, `python`, `php`, `library` | No app container: run lint/test/build in throwaway container (`docker compose run --rm --no-deps <service> <cmd>` or README container); skip launchers/ports/curl |
| `terraform`, `plain` | Repository's validate/preview commands in container |

## Output Format

**Probe Command** (always use):
```bash
core/probe.sh sh -c 'curl -s http://localhost:<AIDEV_API_PORT>/<path> | jq'
```

**Status Check**:
```bash
core/run.sh status
# Output: host port, network alias, container status
```

**Raw curl** (inside app container):
```bash
docker compose exec -T <service> curl -i http://localhost:<AIDEV_APP_PORT>/<path>
```

## Rules

- Everything in Docker; host tooling blocked by guard
- Ask before: stopping another project's containers, `down --volumes`, `reset`, anything that deletes data
- Ports bound to `127.0.0.1` only; nothing exposed to local network
- Containers talk through `aidev-net`; host through loopback
- Check `docker ps` before starting to avoid port conflicts
- Missing required value / port conflict / secret printing → stop and ask (use [secrets](references/secrets.md) hand-off template)

## Out of Scope

This skill does NOT:
- Run host tooling (npm, node, python, pip, composer, php — blocked by guard)
- Expose ports beyond `127.0.0.1`
- Manage other projects' containers
- Decide profile (comes from `install.sh --check`)
- Handle Class A secrets (use `env-view.sh`; stop and ask developer)
- Run plain `docker compose up` (use `core/run.sh`)

## References

- Launch reference: `references/launch.md`
- Secrets reference: `references/secrets.md`
- Coding standards (test commands): `aidev-coding-standards`
- Vector stack: `aidev-vector-stack`
