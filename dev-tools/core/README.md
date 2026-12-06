# dev-tools/core

The harness every wired repository uses. Scripts find the toolkit home from their own location (or `AIDEV_HOME`) and read `config/ai-dev.env`.

```mermaid
flowchart TD
  I["install.sh"] --> P["profile + language<br/>detected from the repo"]
  I --> X["managed block in .git/info/exclude"]
  I --> K["kit links by profile and language<br/>(agent-kit/manifest.tsv)"]
  I --> S["notes folder + project.env knobs"]
  I --> O["compose override + registry ports<br/>(compose-app only)"]
  O --> R["run.sh up / stop / status / doctor"]
  R --> D["dgit.sh: git inside the app container"]
  R --> B["probe.sh: curl, jq, python in a throwaway container"]
```

Read it top to bottom: the installer decides what the repository is, wires only untracked or excluded files, and for repositories with an
application container renders the override that `run.sh` then uses.

## Profiles and languages

| Profile | Detected when | Gets |
| --- | --- | --- |
| `compose-app` | a compose file has a service with a `build:` section | override, host ports, `dgit.sh`, `run.sh` |
| `terraform` | `*.tf` within two levels | kit and notes |
| `library` | `package.json` with `main`/`exports` and no `start` script, or `composer.json` of type `library` | kit and notes |
| `node`, `python`, `php` | a manifest, no compose build service | kit and notes |
| `plain` | nothing recognisable | kit and notes |

| Language | Detected by | Standards pack | Source folder indexed |
| --- | --- | --- | --- |
| `nestjs-typescript` | `nest-cli.json` or an `@nestjs/*` dependency | `nestjs-typescript` (builds on `typescript`) | `src` |
| `typescript` | `package.json` | `typescript` | `src`, `lib` |
| `python` | `pyproject.toml`, `requirements.txt`, `setup.py`, `Pipfile` | `python` | `src`, `app` |
| `php` | `composer.json` | `php` | `src`, `app` |

Force either with `install.sh --profile <name> --language <name>`; the choice is stored in the project's `project.env` and kept.

**The application's port** (compose-app) is read from the application service's own `ports:` entry in the compose file (the container side of
`"8080:3000"`, `"127.0.0.1:9000:8123/tcp"`, a bare `4000`, or the long form `target:`). Only when the file says nothing does the language's default apply
(`LANG_APP_PORT`: 3000 for NestJS and TypeScript, 8000 for Python, 8080 for PHP). `AIDEV_APP_PORT` in `project.env` overrides both.

## What the installer will never do

- change a tracked file, or place a link over a tracked or real path (it warns and skips);
- wire a repository that already has another toolkit's managed exclude block or kit links (exit 2, nothing written);
- wire a folder named like a backup or copy without `--force`;
- touch the repository's `.env`.

## Scripts

| Script | Purpose |
| --- | --- |
| `bin/install.sh` | wire, repair or `--check` a repository; `--json`, `--refresh`, `--profile`, `--language`, `--force` |
| `bin/run.sh` | `up [--build]`, `stop`, `logs`, `status`, `doctor` for compose-app repositories; creates the shared network when missing |
| `bin/probe.sh` | run a command in a throwaway container in the application's network namespace (or on the shared network) |
| `bin/dgit.sh` | run git inside the application container so repository hooks have their toolchain; installs git there once |
| `bin/env-view.sh` | show a `.env` file with secret-looking values masked |
| `hooks/approve.sh` | the developer opens a time-limited window for source edits after approving a plan |
| `report/` | acceptance report renderer (see its README) |

## Tests

`tests/phase1-verify.sh` (in the toolkit's `tests/`) runs everything in a sandbox copy with fixture repositories and one throwaway container project.
