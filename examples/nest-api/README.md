# nest-api: sample NestJS API

A tiny NestJS 12 + TypeScript service that proves a repository is wired to ai-dev. It follows the NestJS and TypeScript standards packs
(`agent-kit/skills/aidev-coding-standards/references/`): thin controllers, explicit constructor injection, a pipe at the boundary,
`HttpException` errors, tests with `Test.createTestingModule`.

| Endpoint | Answers | Shows |
| --- | --- | --- |
| `GET /health` | `{"status":"ok","service":"nest-api"}` | the application is up |
| `GET /db` | `{"database":"nest_api","vector":"[1,2,3]"}` | it reaches `<prefix>-postgres` by name and pgvector works |
| `GET /peers/<alias>` | the other project's `/health` | it reaches another wired project by its network alias |

It listens on port 3000 inside its container. The host port comes from `registry/ports.tsv`.

## Wire it (copy it out first: `install.sh` wires the git repository you stand in)

```bash
cp -r /path/to/ai-dev/examples/nest-api ~/projects/nest-api && cd ~/projects/nest-api
git init -q -b main && git add . && git commit -qm init
/path/to/ai-dev/dev-tools/core/bin/install.sh              # link, exclude block, notes, override, ports, agent kit
/path/to/ai-dev/dev-tools/data/bin/up.sh                    # shared Postgres + pgvector (once per machine)
ai-dev/dev-tools/core/bin/run.sh up --build                 # creates its database, starts it on aidev-net
```

## Standards commands (in the container)

```bash
docker compose run --rm --no-deps api npm run typecheck
docker compose run --rm --no-deps api npm run lint
docker compose run --rm --no-deps api npm run format:check
docker compose run --rm --no-deps api npm test
```

The lockfile is committed (`npm ci` in the image). The code is written against the packs as of 2026-11-19: Nest 12 (ESM), TypeScript 6 for the tooling,
ESLint 10 with typescript-eslint, Vitest. Explicit `@Inject()` is used because Vitest does not emit decorator metadata.
