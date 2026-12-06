# examples

Three small sample projects, one per standards pack: a NestJS API, a Python API and a PHP API. Each answers `GET /health`, reaches the shared
Postgres + pgvector by name (`GET /db`), and reaches the other wired projects by their network alias (`GET /peers/<alias>`). They are the proof
that a repository wired by `install.sh` runs on `aidev-net` with the rest, and the place where the standards packs' commands were checked
(each README lists them).

| Sample | Language and pack | Checks |
| --- | --- | --- |
| [nest-api](nest-api/README.md) | NestJS 12 + TypeScript 6 (`nestjs-typescript`) | `tsc`, ESLint + typescript-eslint, Prettier, Vitest |
| [python-api](python-api/README.md) | Python 3.13 (`python`) | Ruff, `mypy --strict`, pytest |
| [php-api](php-api/README.md) | PHP 8.4 (`php`) | PHP-CS-Fixer `@PER-CS`, PHPStan `max`, PHPUnit |

**Copy a sample out of the toolkit before you wire it** (`cp -r examples/<name> ~/projects/<name>`): `install.sh` wires the git repository you stand
in, and inside `examples/` that is the toolkit itself. `tests/phase5-acceptance.sh` does exactly this in a sandbox for all three.
