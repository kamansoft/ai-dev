# python-api: sample Python API

A tiny standard-library HTTP service (plus `psycopg` for Postgres) that proves a repository is wired to ai-dev. It follows the Python
standards pack (`agent-kit/skills/aidev-coding-standards/references/python.md`): `src/` layout, everything in `pyproject.toml`, full type
hints, docstrings, Ruff, `mypy --strict`, pytest.

| Endpoint | Answers | Shows |
| --- | --- | --- |
| `GET /health` | `{"status":"ok","service":"python-api"}` | the application is up |
| `GET /db` | `{"database":"python_api","vector":"[1,2,3]"}` | it reaches `<prefix>-postgres` by name and pgvector works |
| `GET /peers/<alias>` | the other project's `/health` | it reaches another wired project by its network alias |

It listens on port 3000 inside its container. The host port comes from `registry/ports.tsv`.

## Wire it (copy it out first: `install.sh` wires the git repository you stand in)

```bash
cp -r /path/to/ai-dev/examples/python-api ~/projects/python-api && cd ~/projects/python-api
git init -q -b main && git add . && git commit -qm init
/path/to/ai-dev/dev-tools/core/bin/install.sh              # link, exclude block, notes, override, ports, agent kit
/path/to/ai-dev/dev-tools/data/bin/up.sh                    # shared Postgres + pgvector (once per machine)
ai-dev/dev-tools/core/bin/run.sh up --build                 # creates its database, starts it on aidev-net
```

## Standards commands (in the container)

```bash
docker compose run --rm --no-deps api ruff check .
docker compose run --rm --no-deps api ruff format --check .
docker compose run --rm --no-deps api mypy --strict src
docker compose run --rm --no-deps api pytest
```

Written against the pack as of 2026-11-19 (Python 3.13 image, Ruff 0.17, mypy 2.4, pytest 9 with the native `[tool.pytest]` table). There is no
lockfile: pin one (for example with `uv lock` or `pip-compile`) when this stops being a sample.
