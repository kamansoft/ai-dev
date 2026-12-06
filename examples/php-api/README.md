# php-api: sample PHP API

A tiny PHP 8.4 service (built-in server, PDO) that proves a repository is wired to ai-dev. It follows the PHP standards pack
(`agent-kit/skills/aidev-coding-standards/references/php.md`): `declare(strict_types=1)`, PER Coding Style, PSR-4, typed everything,
interfaces for the database and the peer call so tests need no network, PHPStan at the maximum level, PHPUnit with attributes.

| Endpoint | Answers | Shows |
| --- | --- | --- |
| `GET /health` | `{"status":"ok","service":"php-api"}` | the application is up |
| `GET /db` | `{"database":"php_api","vector":"[1,2,3]"}` | it reaches `<prefix>-postgres` by name and pgvector works |
| `GET /peers/<alias>` | the other project's `/health` | it reaches another wired project by its network alias |

It listens on port 3000 inside its container. The host port comes from `registry/ports.tsv`.

## Wire it (copy it out first: `install.sh` wires the git repository you stand in)

```bash
cp -r /path/to/ai-dev/examples/php-api ~/projects/php-api && cd ~/projects/php-api
git init -q -b main && git add . && git commit -qm init
/path/to/ai-dev/dev-tools/core/bin/install.sh              # link, exclude block, notes, override, ports, agent kit
/path/to/ai-dev/dev-tools/data/bin/up.sh                    # shared Postgres + pgvector (once per machine)
ai-dev/dev-tools/core/bin/run.sh up --build                 # creates its database, starts it on aidev-net
```

## Standards commands (in the container)

```bash
docker compose run --rm --no-deps api vendor/bin/php-cs-fixer fix --dry-run --diff
docker compose run --rm --no-deps api vendor/bin/phpstan analyse
docker compose run --rm --no-deps api vendor/bin/phpunit
docker compose run --rm --no-deps api composer validate --strict
```

Written against the pack as of 2026-11-19 (PHP 8.4, PHPUnit 13, PHPStan 2.3 at `level: max`, PHP-CS-Fixer 3.95 with `@PER-CS`). PHPStan at the maximum
level caught a real `mixed` value while this sample was written (`$_SERVER['REQUEST_URI']`), which is what the pack means by "ratchet the level up".
