# ai-dev: architecture and inner workings

Verified against the code on 2026-12-06. The real guard decisions in [section 12](#12-live-evidence-real-guard-decisions) were produced by running the hooks, not written by hand.

## Contents

1. [Purpose](#1-purpose)
2. [The system on one page](#2-the-system-on-one-page)
3. [What "generic" means here](#3-what-generic-means-here)
4. [Players](#4-players)
5. [Concepts](#5-concepts)
6. [Design decisions and why](#6-design-decisions-and-why)
7. [Configuration layers](#7-configuration-layers)
8. [How a repository gets wired](#8-how-a-repository-gets-wired)
9. [Running an application: network, database, ports](#9-running-an-application-network-database-ports)
10. [The vector stack and MCP](#10-the-vector-stack-and-mcp)
11. [The agent layer: kit, guards, planner limit, story lifecycle](#11-the-agent-layer-kit-guards-planner-limit-story-lifecycle)
12. [Live evidence: real guard decisions](#12-live-evidence-real-guard-decisions)
13. [How the toolkit proves itself](#13-how-the-toolkit-proves-itself)
14. [Observations and open questions](#14-observations-and-open-questions)
15. [Reference tables](#15-reference-tables)
16. [References](#16-references)

---

## 1. Purpose

**Question this document answers:** what is ai-dev, what is every piece in it, and how do the pieces fit together when a developer or an AI agent works on a software repository, whichever company, language or editor is involved?

**Who it is for:** a new developer, a reviewer from another team, or an agent in a later session. It assumes you know Docker and git, and nothing about this toolkit.

**Not covered:** the business code of any repository, and the content of the coding standards (see the [standards index](../agent-kit/skills/aidev-coding-standards/references/standards-index.md)). Task-oriented steps are in the [adoption guide](adoption-guide.md); terms are in the [glossary](glossary.md); AI Fluency 4D compliance analysis is in [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md).

**Story link:** this toolkit was built as story `AI-DEV-GENERIC` (phases 0 to 6). This file is a standing reference, not a story artifact.

### 1.1 The problem in plain words

Teams that use AI assistants on real repositories hit the same problems:

- the assistant can read secrets, run package managers on the host, push or merge without being asked;
- every repository needs the same local services (a database with vectors, a code search, a place for notes and logs), set up again and again;
- plans, logs and reports of an assistant's work get lost, or scattered in each repository's tracked files;
- rules written as text are sometimes ignored.

ai-dev is **one folder per machine** that gives every repository the same agents, skills, guards, shared services and story notes, **without adding a single tracked file to any repository**.

### 1.2 Two AGENTS.md scopes, two rulesets

This toolkit serves two rule scopes:

| Scope | Source | Purpose |
|------|-------|---------|
| **Working on the ai-dev toolkit itself** | `AGENTS.md` (root) | Rules for agents modifying `agent-kit/`, `dev-tools/`, `docs/`, `config/`, `examples/`, `tests/`, `registry/`, and `projects-dev-notes/ai-dev/` |
| **Working in a wired repository** | `agent-kit/instructions/aidev-golden-rules.instructions.md` | Rules for agents working on *that repository's* source code, using the shared toolkit |

This document describes the architecture that serves **both** scopes. The wired-repository rules are the canonical golden-rules
instruction; the installer renders them into the managed `rules` region of the project's `AGENTS.md`, so every tool that reads
`AGENTS.md` gets the same rules from one source.

---

## 2. The system on one page

Read left to right: the developer works in a repository, the repository is wired to the toolkit through untracked links, and the toolkit provides agents, guards, shared containers and per-project notes.

```mermaid
flowchart LR
  DEV["Developer<br/>+ editor + AI agents"]
  subgraph REPO["Any repository (one per project)"]
    LINK["ai-dev symlink<br/>dgit.sh symlink<br/>.github kit links<br/>docker-compose.override.yaml"]
    APP["application container<br/>(compose-app profile only)"]
  end
  subgraph TK["ai-dev folder (one per machine)"]
    CORE["dev-tools/core<br/>install, run, dgit, probe,<br/>env-view, hooks, report"]
    KIT["agent-kit<br/>skills, instructions,<br/>agents, hook config"]
    CFG["config<br/>ai-dev.env, guards.conf,<br/>index-excludes.txt"]
    NOTES["projects-dev-notes/project<br/>local-dev state + stories"]
    REG["registry/ports.tsv"]
  end
  subgraph STACKS["Shared containers (start once)"]
    DATA["aidev-postgres :25432<br/>(+ redis, dynamodb optional)"]
    VEC["aidev-vector<br/>Qdrant :26333 + MCP servers"]
  end
  NET(("Docker network<br/>aidev-net"))
  OLL["Ollama on the host :11434"]
  DEV --> CORE
  DEV --> KIT
  CORE --> LINK
  CORE --> NOTES
  CORE --> REG
  CFG --> CORE
  APP --- NET
  DATA --- NET
  VEC --- NET
  VEC --> OLL
  DEV -. "MCP over docker exec" .-> VEC
```

**Takeaway.** Three ideas hold it together:

1. **One copy of the tooling**, reached from every repository through one symlink.
2. **One private Docker network** (`aidev-net`) so wired applications and shared stacks reach each other by name.
3. **Everything runs in Docker**, and the rules are enforced by hooks, not by text.

---

## 3. What "generic" means here

ai-dev is a **stand-alone** toolkit. It is not tied to a company, a cloud, a language or a network setup.

| Aspect | How ai-dev stays generic |
| --- | --- |
| Names | Every container, volume, network, skill, agent and MCP entry starts with one prefix, `AIDEV_PREFIX` (default `aidev`). Changing it renames all of them. |
| Location | `AIDEV_HOME` is derived from where the scripts live, so the folder can be moved. Repositories reach it through a relative symlink that `install.sh` repairs. |
| Repository kinds | Seven **profiles** (`compose-app`, `terraform`, `library`, `node`, `python`, `php`, `plain`) decide what the installer sets up. Nothing assumes a monorepo, Nx or Fastify. |
| Languages | Five **languages** (`nestjs-typescript`, `typescript`, `python`, `php`, `none`) select a standards pack and instructions. A new language is a new pack plus rows in the manifest ([how](add-a-standards-pack.md)). |
| Network | No tunnel, no company network. Only a private bridge network, `aidev-net`, with a configurable subnet. |
| Services | A Postgres with pgvector, and a Qdrant plus memory stack. Redis and DynamoDB Local are opt-in profiles. No remote database targets. |
| Rules | What the guards protect comes from `config/guards.conf`. Branch names, ticket format, protected files, host tools and secret patterns are configuration, not code. |
| Tickets | `AIDEV_TICKET_REGEX` defines the ticket pattern used in branch names, commit subjects and story folders. |
| Isolation | The toolkit does not read, write or depend on any other toolkit. **One toolkit per repository**: `install.sh` refuses to wire a repository that another toolkit already wired. |

**Proof of genericity.** [tests/check-isolation.sh](../tests/check-isolation.sh) fails when any toolkit file mentions another toolkit, a company-specific name, a tunnel component or a machine-specific absolute path, and when a script uses an `AIDEV_*` setting that `config/ai-dev.env` does not document.

**What is deliberately absent:** company standards, any tunnel component, cloud SSO, remote database targets, per-project port ranges tied to a gateway, and any shared state with another toolkit. A repository can use ai-dev or another toolkit, never both.

---

## 4. Players

### 4.1 Shared containers (start once per machine)

| Name | What it is | Reached at | Defined in |
| --- | --- | --- | --- |
| `aidev-postgres` | `pgvector/pgvector:pg17` (image configurable). One instance, one database per project. User `postgres`. Healthcheck `pg_isready`. | host `127.0.0.1:25432`; from containers `aidev-postgres:5432` | [docker-compose.data.yml](../dev-tools/data/docker-compose.data.yml) |
| `aidev-redis` | Redis 7, only with `--profile redis`. | host `127.0.0.1:26379` | same file |
| `aidev-dynamodb` | DynamoDB Local (in-memory, shared DB), only with `--profile dynamodb`. | host `127.0.0.1:28000` | same file |
| `aidev-vector` | One container with Qdrant and three MCP servers (`qdrant`, `better-qdrant`, `aperio`). Healthcheck on `/healthz`. | Qdrant HTTP `127.0.0.1:26333`, gRPC `26334`; `aidev-vector:6333` on the network | [docker-compose.vector.yml](../dev-tools/vector/docker-compose.vector.yml) |
| `aidev-workbench:local` | The one image for skill tools (`bash`, `curl`, `jq`, `python3`, `git`, `uv`), used by `probe.sh`, the report renderer and `ub.sh`; its heavy tools live in the volume `aidev-workbench-tools` (§11.6). Not long-running. | `aidev-workbench-tools` | [workbench/Dockerfile](../dev-tools/workbench/Dockerfile) |

All published ports bind to `127.0.0.1`, so nothing is exposed to the local network.

### 4.2 Per-repository pieces (created by `ai-dev init`, never committed)

| Item | Kind | Purpose |
| --- | --- | --- |
| `ai-dev` | relative symlink at the repo root | Gives the repository access to the toolkit. |
| `dgit.sh` | symlink (compose-app only) | Runs git inside the application container so its git hooks have the toolchain. |
| `docker-compose.override.yaml` | rendered file (compose-app only) | Joins the application to `aidev-net`, publishes registry ports, points Postgres variables at the shared database. Has managed regions plus a free "Project extras" area. |
| `.github/skills/aidev-*`, `.github/agents/aidev-*`, `.github/instructions/aidev-*`, `.github/hooks/aidev-guards.json` | symlinks | Make the kit visible to the editor. Which ones depends on profile and language. |
| managed block in `.git/info/exclude` | text | Keeps all of the above out of git without touching `.gitignore`. |

### 4.3 Scripts and libraries

| Group | Location | Role |
| --- | --- | --- |
| Core commands | [dev-tools/core/bin/](../dev-tools/core/bin) | `install.sh`, `run.sh`, `dgit.sh`, `probe.sh`, `env-view.sh` |
| Core libraries | [bin/lib/](../dev-tools/core/bin/lib) | `config`, `project-root`, `state-dir`, `profile`, `ports`, `links`, `exclude-block`, `override-regions`, `network` |
| Templates | [templates/](../dev-tools/core/templates) | override, `project.env`, README, one settings file per profile and per language |
| Hooks | [hooks/](../dev-tools/core/hooks) | `aidev-guards.py`, `aidev-planner-guard.py`, `approve.sh` |
| Report library | [report/](../dev-tools/core/report) | Renders acceptance reports from `spec.json` and `cases.jsonl` |
| Data stack | [dev-tools/data/bin/](../dev-tools/data/bin) | `up`, `down`, `status`, `seed`, `connect`, `reset` |
| Vector stack | [dev-tools/vector/bin/](../dev-tools/vector/bin) | `up`, `down`, `status`, `reindex`, `reset`, `mcp-launch`, `mcp-register`, `print-mcp-config`, `call` |

### 4.4 AI agents

| Agent | When | May do | May not do |
| --- | --- | --- | --- |
| [`aidev-planner`](../agent-kit/agents/aidev-planner.agent.md) | First, for a new story. | Read and research; write only under `projects-dev-notes/<project>/`. | Change source, run write commands. Enforced by its own hook. |
| [`aidev-implementer`](../agent-kit/agents/aidev-implementer.agent.md) | After the developer approves a plan. | Edit source inside an approval window, run tools in Docker, commit through `dgit.sh`. | Merge, push without asking, use host tooling. |
| [`aidev-verifier`](../agent-kit/agents/aidev-verifier.agent.md) | After implementation. | Run checks, log everything, write reports. | Fix code. It reports failures back. |

**For toolkit development (root `AGENTS.md`)**, the same three agents operate but with a different scope:
- `aidev-planner`: plans stories in `projects-dev-notes/ai-dev/<STORY-ID>/` (toolkit's own notes folder)
- `aidev-implementer`: modifies toolkit source (`agent-kit/`, `dev-tools/`, `docs/`, `config/`, `examples/`, `tests/`, `registry/`)
- `aidev-verifier`: runs toolkit test suites (`tests/phase*.sh`) in Docker, validates CLI changes

### 4.5 Stores of state

| Store | Where | Holds |
| --- | --- | --- |
| Project state | `projects-dev-notes/<project>/local-dev/` | `project.env` (class C), `env/` (passwords, class A), `tmp/`, `logs/`, `backup/`, `README.md` |
| Story notes | `projects-dev-notes/<project>/<STORY-ID>/` | `CONTEXT.md`, `plans/`, `logs/`, `scripts/`, `tmp/` |
| Approval marker | `projects-dev-notes/<project>/.edit-approval` | an expiry timestamp, written by `approve.sh` |
| Port registry | `registry/ports.tsv` (machine-specific, git-ignored) | one row per compose-app project |
| Postgres data | volume `aidev-pgdata` | one database per project |
| Vector data | volumes `aidev-qdrant-storage`, `aidev-aperio-data`, `aidev-aperio-cache` | collections, per-project memory |
| Vector state | `dev-tools/vector/state/` (git-ignored) | remembered workspace roots, generated mount override, project registry |

**Two different `projects-dev-notes/` folders.** The toolkit itself keeps its own story notes under
`projects-dev-notes/ai-dev/<STORY-ID>/` (used when developing the ai-dev toolkit). Every repository wired by `ai-dev init` keeps its own story
notes under `projects-dev-notes/<project>/`, where `<project>` is the repository folder name — **not** inside `ai-dev/`. (A wired project's own
`ai-dev/` folder holds the runtime copy and `install.lock.json`, not story notes.) The two are never confused: the toolkit's notes are scoped to
`ai-dev`, each wired project's notes are scoped to its own folder name.

---

## 5. Concepts

Alphabetical. The [glossary](glossary.md) has the full list; these are the ones the architecture depends on.

| Term | Meaning |
| --- | --- |
| **Agent kit** | [agent-kit/](../agent-kit): skills, instructions, agents and a hook config that AI assistants load. |
| **Alias** | The name an application has on `aidev-net`, by default its repository folder name in lower case. Other projects call `http://<alias>:<port>`. |
| **Approval window** | A time-limited permission to edit source, opened by the developer with `approve.sh` after approving a plan. |
| **Class A, B, C** | Sensitivity of data. **A**: infrastructure and service secrets (keys, `.env` values, generated passwords): never read or printed. **B**: test-user credentials: used in variables, never echoed or sent anywhere. **C**: metadata (ports, names): free. |
| **Drift** | A difference between what `install.sh` would create and what exists. `install.sh --check` reports it and exits 1. |
| **Guard (G1 to G9)** | A rule enforced by a hook before each agent tool call. |
| **Hook** | A command the editor runs before a tool call. It prints allow, ask or deny. Hooks enforce; instructions only advise. |
| **Language** | Decides the standards pack and the source folder to index. |
| **Managed block / region** | A marked piece of a file that `install.sh` may rewrite. Everything outside the markers belongs to the developer. |
| **MCP** | Model Context Protocol, how an editor's agent calls tools (code search, memory). |
| **Notes folder** | `projects-dev-notes/<project>/`, keyed by the repository folder name. |
| **Profile** | What kind of repository this is. Decides what the installer sets up. |
| **Project** | A repository, identified by its folder name (override with `AIDEV_PROJECT`). |
| **Standards pack** | A digest of public coding standards for one language: sources, versions seen, enforcement commands. |
| **Story** | One ticket's or named task's work, with its own folder of notes. |

---

## 6. Design decisions and why

| Decision | Reason | Consequence |
| --- | --- | --- |
| One folder reached by a symlink, not a copy per repository | Scripts stay identical across projects and a fix lands everywhere. | The project is derived from where you run the command (`resolve_project_root`), never from the script's own path. |
| Nothing the toolkit creates is tracked | It is personal tooling. Tracked files would pollute every pull request. | `.git/info/exclude` holds one managed block. `install.sh` never links over a tracked path and warns when git already tracks a managed path. |
| One toolkit per repository | Two toolkits would fight over `.github` links, hooks and the exclude block. | `install.sh` detects a foreign managed block or foreign kit links and exits 2 without changing anything. |
| A single configuration file with overrides | Every name and port in one place, no hidden constants. | Exported variable beats `ai-dev.local.env` beats `ai-dev.env` (see [section 7](#7-configuration-layers)). |
| Hooks, not only instructions | Text can be ignored by a model; a hook cannot. | The nine guards and the planner limit are code with a test suite. |
| Guards read their policy from `config/guards.conf` | Different projects protect different files and branches. | Machine-specific additions go in `guards.local.conf`. |
| Everything in Docker | Reproducible toolchain; hooks of the repository need it. | `dgit.sh` and `probe.sh` exist so the host needs no language runtime. |
| Shared Postgres, one database per project | Fewer containers and ports. | `seed.sh` creates the database and a per-project password file. |
| Ports bound to `127.0.0.1` | Nothing should be reachable from the local network. | Containers talk through `aidev-net`, the host through loopback. |
| Standards packs from public sources | No private rules baked in. | The pack records sources and versions seen; "the standard decides how, the repository decides where". |

---

## 7. Configuration layers

Every script starts by sourcing [lib/config.sh](../dev-tools/core/bin/lib/config.sh), which loads two files without overriding anything already set. The project's own `project.env` is loaded the same way by the scripts that work on one repository.

```mermaid
flowchart TB
  E["1. exported shell variable<br/>(one-off override)"] --> R["value used by the script"]
  P["2. projects-dev-notes/project/local-dev/project.env<br/>(per project, class C)"] --> R
  L["3. config/ai-dev.local.env<br/>(this machine, git-ignored)"] --> R
  D["4. config/ai-dev.env<br/>(defaults of the toolkit)"] --> R
```

Order of precedence is 1 over 2 over 3 over 4 for the settings that exist in several places. The rule of the loader is simple: `aidev_load_env` exports a `KEY=VALUE` only when `KEY` is not yet set, so whoever loads first wins.

Guards use a parallel pair: `config/guards.conf` (shared policy) and `config/guards.local.conf` (this machine). Both are read on every call, so an edit takes effect immediately.

The full list of settings is in [section 15.1](#151-settings-of-configai-devenv).

---

## 8. How a repository gets wired

### 8.1 Purpose

`ai-dev init` onboards a repository (or repairs it) so every other tool works. It is idempotent. It runs the wizard,
detects profile and language, lets the developer select tools and components, renders each tool's agents/skills/rules/
hooks/MCP/commands into the repository, copies the `ai-dev/` runtime folder, writes `ai-dev/install.lock.json`, and —
for `compose-app` projects — also wires the runtime: host ports from the registry, the compose override, `dgit.sh`, and
the state folder. When `ai-dev/install.lock.json` exists, `ai-dev init` skips the symlink and kit-link steps (those are
now owned by the CLI) and refuses to replace a real `ai-dev/` folder.

For toolkit development from a checkout, the legacy `install.sh` still performs the same runtime wiring (it lives in the
toolkit, not in a wired repository). The npm-installed `ai-dev` command does not use `install.sh`.

### 8.2 Sequence

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant CLI as ai-dev init
  participant IN as install.sh
  participant TK as foreign-toolkit check
  participant PR as detect profile/language
  participant PT as ports registry
  participant FS as Repo files
  participant EX as git info/exclude
  participant ST as local-dev state
  Dev->>CLI: init --tools <tools>
  CLI->>TK: foreign toolkit present?
  TK-->>CLI: none (otherwise exit 2, nothing changed)
  CLI->>PR: detect language, then profile
  PR-->>CLI: for example nestjs-typescript + compose-app
  CLI->>FS: render tool-native config (.github/, .kilo/, .opencode/, .agents/, .cursor/, .claude/, AGENTS.md, CLAUDE.md)
  CLI->>FS: copy ai-dev/ runtime folder (guards, hooks, scripts, VERSION)
  CLI->>FS: write ai-dev/install.lock.json
  CLI->>EX: write managed block (git exclusion policy)
  CLI->>PT: row for this project in registry/ports.tsv
  PT-->>CLI: existing row, or newly allocated api and health ports
  CLI->>FS: write project.env knobs
  CLI->>FS: render docker-compose.override.yaml only if absent
  CLI->>FS: dgit.sh symlink (compose-app only)
  CLI->>ST: create state folder
  CLI-->>Dev: list of ok, fixed, warn and drift items
  note right of CLI: install.sh (checkout/toolkit only) performs the same runtime wiring; the npm CLI does not use it
```

**Takeaway.** `ai-dev init` renders committed, tool-native configuration and wires the untracked runtime (ports, override,
`dgit`, state folder). For toolkit development from a checkout, the legacy `install.sh` performs the same runtime wiring;
the npm-installed `ai-dev` command does not use `install.sh`.

### 8.3 Detection

```mermaid
flowchart TB
  S["repository"] --> L{"language"}
  L -- "nest-cli.json or @nestjs/* in package.json" --> NT["nestjs-typescript"]
  L -- "composer.json" --> PH["php"]
  L -- "pyproject.toml, requirements.txt,<br/>setup.py or Pipfile" --> PY["python"]
  L -- "package.json" --> TS["typescript"]
  L -- "none of these" --> NO["none"]
  S --> P{"profile, in this order"}
  P -- "compose file with a service that has build:" --> CA["compose-app"]
  P -- "*.tf within two levels" --> TF["terraform"]
  P -- "package.json with main/exports and no start script,<br/>or composer type library" --> LB["library"]
  P -- "otherwise by language" --> BY["node, python, php or plain"]
```

Both can be fixed by `--profile` and `--language`, or by `AIDEV_PROFILE` and `AIDEV_LANGUAGE` in the project's `project.env`.

### 8.4 What each profile switches on

| Profile | Application container | `dgit.sh` | Override | Ports | `run.sh` |
| --- | --- | --- | --- | --- | --- |
| `compose-app` | yes | yes | yes | yes | yes |
| `terraform`, `library`, `node`, `python`, `php`, `plain` | no | no | no | no | no |

Profiles without a container still get the rendered kit items, the notes folder and the exclude block.

### 8.5 Which kit items a repository gets

[manifest.tsv](../agent-kit/manifest.tsv) has one row per item. The fourth column is a comma list of profile names, `lang:<language>` tokens, or `*`. A row applies when any token matches. Examples from the manifest:

| Item | Column value | Meaning |
| --- | --- | --- |
| `skills/aidev-story-workflow` | `*` | every repository |
| `skills/aidev-acceptance-evidence` | `compose-app,node,python,php` | only profiles that run an application |
| `instructions/aidev-python.instructions.md` | `lang:python` | only Python repositories |
| `instructions/aidev-nestjs-typescript.instructions.md` | `lang:nestjs-typescript,lang:typescript` | Nest or plain TypeScript |

Each link is relative and goes through the repository's own `ai-dev` symlink, for example `.github/skills/aidev-vector-stack` pointing at `../../ai-dev/agent-kit/skills/aidev-vector-stack`.

### 8.6 The exclude block

Installed files are committed to git by default. With `ai-dev init --gitignore=local` they are written into a managed block of
`.git/info/exclude` (personal, not shared); with `--gitignore=shared` they go into a managed region of `.gitignore`. The choice is
stored in `ai-dev/install.lock.json` and reapplied on `update` and `uninstall`. `ai-dev/backups/` is always excluded; `ai-dev/install.lock.json`
is never excluded.

```text
# >>> ai-dev:installed (managed, do not edit inside) >>>
.github/agents/aidev-planner.agent.md
.github/skills/aidev-story-workflow
kilo.jsonc
# <<< ai-dev:installed <<<

# >>> ai-dev:backups (managed, do not edit inside) >>>
ai-dev/backups/
ai-dev/local-dev/
ai-dev/config/ai-dev.local.env
# <<< ai-dev:backups <<<
```

Lines outside the managed blocks are kept exactly as written. The block lists only what this repository actually got. The `ai-dev` CLI owns
these blocks; `install.sh` reports them as `info: managed by ai-dev CLI` when `--check` is run.

### 8.7 Where project settings are stored

`project.env` is created once and only ever appended to. The installer adds these keys when missing (the second group only for compose-app):

| Key | Meaning |
| --- | --- |
| `AIDEV_PROFILE`, `AIDEV_LANGUAGE` | what the detection (or you) decided |
| `AIDEV_DEFAULT_BRANCH` | from `origin/HEAD`, else the first of `main`, `master`, `develop`; guard G4 protects it |
| `AIDEV_SOURCE_DIR` | folder the vector stack indexes (first existing of the language's candidates, else `.`) |
| `AIDEV_APP_SERVICE` | the compose service built from source (first with a `build:` section) |
| `AIDEV_APP_PORT`, `AIDEV_APP_HEALTH_PORT` | container ports: the first published port in the compose file, else the language default (3000, 8000 or 8080) |
| `AIDEV_API_PORT`, `AIDEV_HEALTH_PORT`, `AIDEV_APP_ALIAS` | host ports and network alias from the registry |
| `AIDEV_PGDATABASE` | database name derived from the project name (lower case, `_` for anything else, at most 60 characters) |

### 8.8 Dev-mode checkout path (toolkit contributors)

When you are modifying the toolkit itself, or need a particular development revision, clone this repository and use the local entry point
instead of the npm package:

```bash
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot
```

The bash shim resolves the checkout root from its own location (`${BASH_SOURCE[0]}`), sets `PYTHONPATH` to point at the checkout's
`dev-tools/installer/aidev_installer` package, and execs `python3 -m aidev_installer`. No npm install and no vendor snapshot are involved;
every run uses the live checkout. After moving the toolkit, run `ai-dev update` in each wired repository to re-render from the current
toolkit.

---

## 9. Running an application: network, database, ports

### 9.1 The network

`aidev-net` is a Docker bridge with subnet `172.31.200.0/24` by default. `ensure_network` creates it when missing and fails with a hint when the subnet is already used (set `AIDEV_SUBNET` in `config/ai-dev.local.env`). Every shared stack and every wired application joins it.

```mermaid
flowchart TB
  subgraph NET["Docker network aidev-net"]
    PG["aidev-postgres:5432"]
    VC["aidev-vector:6333"]
    A1["app-one<br/>alias app-one, port 3000"]
    A2["app-two<br/>alias app-two, port 8000"]
  end
  HOST["Host loopback<br/>127.0.0.1:5100, 5101, 25432, 26333"]
  A1 -- "http://app-two:8000" --> A2
  A1 -- "PGHOST aidev-postgres" --> PG
  A2 -- "PGHOST aidev-postgres" --> PG
  HOST -- "published ports" --> A1
  HOST --> A2
  HOST --> PG
  HOST --> VC
```

An application keeps its own default network (so its own services keep working) and **also** joins `aidev-net` under its alias. This is how two projects on one machine call each other without any tunnel or host port.

### 9.2 The override file

The rendered override (from the template `docker-compose.override.yaml.tmpl` in [templates/](../dev-tools/core/templates)) has two managed regions:

| Region | Controls |
| --- | --- |
| `app` | joins `aidev-net` with the alias, replaces the published ports with the registry's (`ports: !override`), adds `host.docker.internal` |
| `database` | `env_file` pointing at the project's `env/database.env`, and `PGHOST=aidev-postgres`, `PGPORT=5432`, `PGDATABASE`, `PGUSER=postgres` |

Everything under "Project extras" is free for the developer and never touched. `!override` needs Docker Compose 2.24 or newer (`run.sh doctor` checks it).

**Class A warning.** The password lives in `env/database.env`. `docker compose config` would print it, so the guard denies it unless `--quiet`, `--services`, `--images` or `--hash` is used.

### 9.3 Database and password flow

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UP as data/bin/up.sh
  participant PG as aidev-postgres
  participant SD as data/bin/seed.sh
  participant ST as local-dev/env/database.env
  Dev->>UP: start the data stack
  UP->>UP: generate env/data.env with a random password (once, mode 600)
  UP->>PG: compose up, init script runs once on a new volume
  PG->>PG: extensions vector, pgcrypto, uuid-ossp go into template1
  Dev->>SD: seed.sh (from a wired repository)
  SD->>PG: CREATE DATABASE if missing (copy of template1)
  SD->>ST: write PGPASSWORD, mode 600, never printed
```

Every database created later is a copy of `template1`, so each project gets pgvector, pgcrypto and uuid-ossp without further steps. The application receives the password only through `env_file`, never through a command line.

### 9.4 `run.sh up`

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant RU as run.sh up
  participant NW as network.sh
  participant SD as data/bin/seed.sh
  participant DC as docker compose
  participant AP as application container
  Dev->>RU: run.sh up
  RU->>RU: load project.env, require profile compose-app
  RU->>NW: ensure aidev-net exists
  RU->>SD: prepare the database when aidev-postgres is healthy
  RU->>DC: up -d application service
  DC->>AP: start
  RU->>AP: poll the host port until any HTTP answer (up to 60 s)
  RU-->>Dev: host URL and the alias URL for other projects
```

The wait is controlled by `AIDEV_UP_WAIT_SECONDS` (0 skips it). A non-HTTP service simply logs a note after the timeout.

### 9.5 Ports

Ports come from [registry/ports.tsv](../registry/ports.tsv.example): columns `project`, `alias`, `api`, `health`, tab-separated. `ai-dev init` appends one row per compose-app project from the first free port of `AIDEV_API_PORT_RANGE` (default 5100 to 5199) and `AIDEV_HEALTH_PORT_RANGE` (5200 to 5299). It never changes an existing row, refuses an alias that is already used, and reports duplicates as drift. The file is machine-specific and git-ignored.

### 9.6 Other everyday tools

| Tool | What it does |
| --- | --- |
| [`dgit.sh`](../dev-tools/core/bin/dgit.sh) | Finds the application service, installs `git` and `ssh` in the container when missing (unless `AIDEV_DGIT_NO_INSTALL=1`), and runs `docker compose exec <service> git -C <workdir> ...` with the host's git identity. |
| [`probe.sh`](../dev-tools/core/bin/probe.sh) | Runs one command in the shared workbench image (`aidev-workbench:local`, §11.6). When the project's application container is running the probe joins its network namespace (`localhost:<port>` is the app); otherwise it joins `aidev-net`. `--mount <dir>` mounts only that folder at its real path; `--env NAME` passes a variable without putting its value on the command line. |
| [`env-view.sh`](../dev-tools/core/bin/env-view.sh) | The only sanctioned way to look at an env file. Masks values whose key names a secret or whose value looks like a credential. |
| [`approve.sh`](../dev-tools/core/hooks/approve.sh) | Opens or revokes the approval window. |

---

## 10. The vector stack and MCP

**RAG (retrieval-augmented generation).** The vector stack is ai-dev's RAG system: code is indexed into a Qdrant vector collection with embeddings, so the editor's AI agent queries Qdrant via MCP to retrieve relevant code chunks before generating answers. Aperio adds memory and wiki storage with the same embeddings. This grounds the agent's answers in the actual codebase — not just its training data — reducing hallucinations and freeing it from re-reading files.

**Why:** an agent should search code by meaning and recall earlier decisions instead of reading files "to get oriented".

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant ED as Editor (opens a repo)
  participant ML as mcp-launch.sh
  participant VC as aidev-vector
  participant OL as Ollama on host
  participant QD as Qdrant in container
  Dev->>ED: open a wired repository
  ED->>ML: start the user-level MCP entry (qdrant, better-qdrant or aperio)
  ML->>ML: project name from the working directory
  ML->>ML: require notes/project/local-dev/project.env
  ML->>VC: docker exec -i mcp-server --project name
  Dev->>ED: ask a code question
  ED->>VC: MCP tool call
  VC->>OL: embed the query
  VC->>QD: search collection aidev-project
  QD-->>ED: ranked chunks
```

Facts:

- One container serves every project. One Qdrant **collection per project**, `<prefix>-<project>`; one aperio memory database per project at `/data/aperio/<project>/aperio.db`.
- **Workspace roots.** The container can read only the folders in `AIDEV_WORKSPACE_ROOTS`, or, when empty, the parent folder of each repository the stack was started from (remembered in `dev-tools/vector/state/roots.list`). They are mounted **read-only at the same path** as on the host, so a host path is also the container path. A generated override file (`compose.roots.yml`) holds the mounts.
- **Refused roots.** `/`, `/home`, `/tmp`, the home folder or any folder that contains it, system folders, and paths with characters that cannot be mounted. The reason: the container would read keys and tokens.
- **Exclusions before chunking.** `reindex.sh` passes the patterns of [config/index-excludes.txt](../config/index-excludes.txt) (env files, keys, certificates, state files, the toolkit's own folders, dependencies, build output) plus `AIDEV_INDEX_EXCLUDES_EXTRA` of the project. It refuses to run against an image that predates the exclusion list.
- **Embeddings** come from Ollama on the host (`AIDEV_EMBEDDING_MODEL`, port `AIDEV_OLLAMA_PORT`). The stack probes the host's addresses from inside a container, because the bridge gateway address is often blocked by a firewall while the machine's own address works.
- **Registration.** `mcp-register.sh` writes the three user-level MCP entries (`<prefix>-qdrant`, `<prefix>-better-qdrant`, `<prefix>-aperio`) into the editor's user configuration, which is a class A file. Guard G2 denies the script for agents, `--check` included, so the developer runs it.
- `call.sh` and `mcp-call.js` let a developer call an MCP tool from a shell for debugging.

---

## 11. The agent layer: kit, guards, planner limit, story lifecycle

### 11.1 What the kit contains

[agent-kit/](../agent-kit) is data, not code.

| Kind | Items | Applies to |
| --- | --- | --- |
| Skills | `aidev-story-workflow`, `aidev-document-writer`, `aidev-git-workflow`, `aidev-vector-stack`, `aidev-local-env`, `aidev-coding-standards` | all repositories |
| Skill | `aidev-acceptance-evidence` | compose-app, node, python, php |
| Skill | `aidev-ub-mode` (method for every code change) | nestjs-typescript, typescript, python, php |
| Skills | `aidev-quality-gates`, `aidev-architecture-diagrams` (they run tools that support these languages) | nestjs-typescript, typescript, python |
| Instructions | `aidev-golden-rules` | all |
| Instructions | `aidev-nestjs-typescript`, `aidev-python`, `aidev-php` | by language |
| Instructions | `aidev-ub-mode` | nestjs-typescript, typescript, python |
| Agents | `aidev-planner`, `aidev-implementer`, `aidev-verifier` | all |
| Hook | `aidev-guards.json` (runs `aidev-guards.py` on `PreToolUse` and `UserPromptSubmit`) | all |

How the pieces divide the work: **instructions** are always-on rules for a file type; **skills** are procedures loaded when their description matches the task; **agents** are roles with a toolset and hooks; **hooks** are the only enforcement.

The coding-standards skill holds one pack per language ([NestJS + TypeScript](../agent-kit/skills/aidev-coding-standards/references/nestjs-typescript.md), [TypeScript](../agent-kit/skills/aidev-coding-standards/references/typescript.md), [Python](../agent-kit/skills/aidev-coding-standards/references/python.md), [PHP](../agent-kit/skills/aidev-coding-standards/references/php.md)), each with its sources, versions seen and the commands that enforce it. The pack decides **how** code is written. The repository decides **where**. When they disagree, follow the repository.

### 11.2 Story lifecycle

```mermaid
flowchart LR
  T["Ticket"] --> P["aidev-planner<br/>read + research"]
  P --> N["notes: CONTEXT.md, plans/, logs/"]
  N --> G{"Developer<br/>approves plan?"}
  G -- "changes" --> P
  G -- "yes" --> AP["Developer runs approve.sh<br/>opens an edit window"]
  AP --> I["aidev-implementer<br/>edit, Docker, dgit.sh, log every action"]
  I --> V["aidev-verifier<br/>lint, typecheck, tests, curl, reports"]
  V -- "failures" --> I
  V -- "ready" --> H["Developer asks for push or PR"]
  H --> M["Human review and merge"]
```

Rules that do not bend (from [`AGENTS.md`](../AGENTS.md) for toolkit development and from the canonical golden-rules instruction for wired repositories):

**For wired repositories** (the managed `rules` region of the project's `AGENTS.md`):
- No code before an approved plan. Approval is two things: the developer's yes, and `approve.sh`, which writes an expiry timestamp. The agent cannot write that marker (guard G1).
- Every action is logged straight away in `<STORY-ID>/logs/`.
- Pushes and pull request writes need a fresh yes each time. Merging is never done by an agent. Automated assistant reviews are not requested by agents.
- Commits go through `./dgit.sh` with a Conventional Commit subject `type(scope): TICKET summary` (72 characters at most), staging files by name.
- A conflict between the docs and the request goes to an inconsistency file. The agent waits.

**For toolkit development** (using root `AGENTS.md`):
- No code before an approved plan in `projects-dev-notes/ai-dev/<STORY-ID>/plans/`.
- Every action is logged in the story's `logs/`.
- Pushes and pull request writes need a fresh yes each time. Merging is never done by an agent.
- Commits use Conventional Commit subject `type(scope): TICKET summary` with body explaining why, what changed, how proved.
- Protected files in `config/guards.conf` and human-owned story files (`<STORY-ID>.md`, human plans) are never modified.
- Toolkit test suites (`tests/phase*.sh`) run in Docker for verification.

### 11.3 The guards

[`aidev-guards.py`](../dev-tools/core/hooks/aidev-guards.py) reads the hook JSON on stdin and prints one decision. **Deny beats ask beats allow.** It accepts both the VS Code payload shape (`tool_name`, `tool_input`) and the Copilot CLI shape (`toolName`, `toolArgs`). The output holds a guard id and a reason, never a secret.

```mermaid
flowchart TB
  IN["Tool call (command, paths, arguments)"] --> A2{"class A secret<br/>path, command or value?"}
  A2 -- "yes" --> D["DENY"]
  A2 -- "no" --> A8{"automated review request,<br/>merge, add -A,<br/>host tooling,<br/>protected branch push?"}
  A8 -- "yes" --> D
  A8 -- "no" --> A5{"commit rules<br/>subject, raw commit,<br/>protected file, story file?"}
  A5 -- "violates" --> D
  A5 -- "ok" --> AS{"visible to others,<br/>stop containers,<br/>outside scope,<br/>no approval window?"}
  AS -- "yes" --> ASK["ASK the developer"]
  AS -- "no" --> OK["ALLOW"]
```

| Id | Decision | What it catches | Configured by |
| --- | --- | --- | --- |
| G1 | ask | A source edit while no valid approval marker exists. Writing the marker is denied. | `approve.sh` |
| G2 | deny | Class A: `.env` files (not `.example`, `.sample`, `.template`), keys, certificates, state files, cloud and SSH config, `.npmrc`/`.netrc`/`.pypirc`, the MCP user config, generated database passwords, environment dumps, `docker compose config` without `--quiet`, and secret-shaped values in arguments. | built-in list plus `secret` lines |
| G3 | ask | Anything others can see: `git push`, pull request or issue writes, `gh api` writes, `/deploy` comments, write-type MCP tools. | built in |
| G4 | deny | Merge (git, `gh pr merge`, MCP merge), plain `--force`, push to a protected branch, `git pull` without `--rebase`. | `branch` lines plus the project's default branch |
| G5 | deny | `git add -A` or `.`, raw `git commit` when `require-dgit yes`, a bad commit subject, a commit message that names the toolkit or story notes, edits of `protected` files and of human-owned `<STORY-ID>.md`. | `protected`, `require-dgit` |
| G6 | deny | Host tooling: package managers, runtimes, linters, test runners (`npm`, `node`, `python3`, `pip`, `composer`, `php`, `pytest`, ...). Allowed when the command goes through the toolkit scripts or `docker`. | `host-tool`, `allow-host-tool` |
| G7 | ask | Leaving scope: files matching an `ask` line, anything inside the toolkit outside the project's notes, another project's notes, stopping or removing containers. | `ask` lines |
| G8 | deny | An automated assistant review requested by an agent. The match is textual, so any tool argument that spells that command out is denied too, even in a document. | built in |
| G9 | warn | A secret-shaped string in the user's prompt. The hook shows a message asking the developer to rotate it. | built in |

### 11.4 The planner hard limit

[`aidev-planner-guard.py`](../dev-tools/core/hooks/aidev-planner-guard.py) is attached to the planner agent itself (frontmatter `hooks:`), so it applies only to that agent. It is an **allowlist**: anything unknown is denied.

| Area | Allowed | Everything else |
| --- | --- | --- |
| File edits | create or edit under `projects-dev-notes/<this project>/`, after following symlinks | denied, including `local-dev/`, human-owned story files and the approval marker |
| Reading | any file that is not class A | class A denied |
| Terminal | one command or a `|` pipe of: `cat head tail wc cut tr sort jq diff grep` (named files, no globs, no recursion), `ls find du stat echo pwd date basename dirname realpath`, read-only `git`/`dgit.sh` (`status log diff show blame grep ls-files ...`), `gh` view, list and search forms and `gh api` GET, `docker ps images logs`, `inspect --format`, network and volume `ls`/`inspect`, `compose ps logs config --quiet`, `curl` GET or HEAD, `env-view.sh`, `ai-dev verify` (CLI) or `install.sh --check` (checkout), `status.sh`, `ub.sh uml ir|render` with `--out` inside a story folder, and `mkdir -p` inside the notes folder | denied: `;`, `&&`, `||`, redirections, substitutions, variable expansion, background jobs, package managers, runtimes, builds, `sed`, `awk`, `xargs`, `tee`, `rm`, `cp`, `mv` and every other write |
| Tools | read, search, todo, loading skills | denied |

### 11.5 Reports

[report/](../dev-tools/core/report) renders acceptance reports. The verifier's harness writes `cases.jsonl` (one JSON object per case) and `spec.json` (criteria, players, constants); `report/run.sh <story>/scripts` runs in the probe container and writes `logs/<UTC>-<SCOPE>-<ENV>-<kind>.md` with a same-stem `.jsonl`. It fails when a criterion has no case or a case has no criterion. The format rules, including the rule that every HTTP call is shown with its full URL, full payload and full response, prettified and never truncated, are in [aidev-acceptance-evidence](../agent-kit/skills/aidev-acceptance-evidence/SKILL.md) and [aidev-document-writer](../agent-kit/skills/aidev-document-writer/SKILL.md).

### 11.6 The workbench

<a id="the-workbench"></a>[dev-tools/workbench/](../dev-tools/workbench) is the **one shared image for every tool the agent skills run**: the probe, the
report renderer, the ub-mode quality tools ([crapper](https://github.com/unclebob/crapper), [dryer](https://github.com/unclebob/dryer),
[mutator](https://github.com/unclebob/mutator)) and the architecture diagrams ([uml-viewer](https://github.com/unclebob/uml-viewer)
IR to Mermaid). Each project keeps its own application image.

The diagram shows where each command runs: tools that **run the project's tests** need the project's runtime and dependencies, so they
run in the project's own application image through the `ub` service; everything static runs in the workbench.

```mermaid
flowchart LR
  A["skills<br/>(aidev-quality-gates,<br/>aidev-architecture-diagrams)"] --> U["workbench/bin/ub.sh"]
  U -->|"crap, mutate"| S["ub service<br/>= the application image"]
  U -->|"dry, uml ir, uml render, gate report"| W["aidev-workbench"]
  P["probe.sh, report/run.sh"] --> W
  V[("aidev-workbench-tools<br/>/opt/ub")] -.->|read-only| S
  V -.->|read-only| W
```

| Piece | What it is |
| --- | --- |
| `aidev-workbench:local` | Alpine with bash, curl, jq, python3, git and uv (about 155 MB); rebuilt automatically when its inputs change |
| `aidev-workbench-tools` volume | filled on demand by `ub.sh init [--uml]`: self-contained Python for musl and glibc with the three tools (a launcher picks the one that matches the container), Java 21, the Clojure CLI and uml-viewer (about 395 MB) |
| `ub` service | written by `install.sh` into the git-excluded `docker-compose.override.ub.yaml` for languages with gates: extends the application service, keeps its image (`build: !reset null`), mounts the repository (and keeps `UB_KEEP_IMAGE_DIRS` such as `node_modules` from the image) and the tools volume read-only |
| knobs | `UB_*` in `local-dev/project.env`, defaults from `templates/languages/<language>.env` (`LANG_UB_*`); see skill `aidev-quality-gates` |

Built-in safety rules: the Vitest coverage provider is installed into a per-project volume, never into the project; a crapper run without
coverage fails instead of reporting 0 %; a Vitest config below the root without `--root` is refused; the first surviving mutant is checked
by hand and a false survivor stops the run; the diagram scan works on a temporary copy of the source. The gate report judges only the
functions a story changed (the scope rule of `aidev-ub-mode`). uml-viewer declares no licence: it is cloned into the local volume only.

### 11.7 The installer CLI and the tool strategies

<a id="the-installer-cli"></a>The `ai-dev` command ([dev-tools/core/bin/ai-dev](../dev-tools/core/bin/ai-dev)) is the Python installer in
[dev-tools/installer/](../dev-tools/installer). It renders one **canonical kit** into the native configuration of every supported tool and
writes it into the project as real files, so the configuration is reviewable in a pull request and works on a machine without the toolkit.

```mermaid
flowchart LR
  M["agent-kit/model/<br/>canonical kit"] --> S["strategies/<br/>one per tool"]
  S --> P["planner<br/>dedupe and conflict check"]
  P --> E["executor<br/>atomic writes, backups, lock"]
  E --> C["tool-native files"]
  E --> R["ai-dev/<br/>runtime folder"]
  W["wizard"] --> P
```

| Piece | What it does |
| --- | --- |
| `aidev_installer/strategies/` | one class per tool (`copilot`, `kilo`, `opencode`, `antigravity`, `cursor`, `claude`); `plan()` is pure and returns artifacts |
| `aidev_installer/plan.py` | merges the artifacts of every selected tool: identical files merge and record every owner, incompatible content is a hard conflict |
| `aidev_installer/executor.py` | writes atomically, backs up overwritten files into `ai-dev/backups/`, and writes `ai-dev/install.lock.json` last |
| `aidev_installer/wizard.py` | asks the questions, shows the plan and the diffs, and writes only after the developer confirms |
| `aidev_installer/migrate.py` | replaces a legacy symlink wiring with the rendered files and the runtime folder |
| `agent-kit/model/runtime.json` | the data that lists every file copied into the project's `ai-dev/` folder |

The **lock file** makes updates a three-way decision: the old hash says what ai-dev wrote, the disk says what the project has now, and the
new render says what the toolkit wants. Unchanged files are replaced, locally changed files are kept and reported, and a file that both
sides changed is written next to the original as `.ai-dev-new` and reported as a conflict. The per-tool output is documented in
[installer-tools.md](installer-tools.md).

#### Host dependencies

The `ai-dev` CLI wizard works without Docker, Ollama, or the vector stack. You only need Docker if you want to run applications
or the shared data stack.

##### Required (to wire any repository)

These are the only host tools you need to run `ai-dev`:

| Dependency | Minimum | Why |
|---|---|---|
| `git` | any | repositories, commits, the default branch |
| `bash` | any | the installer and runtime scripts |
| `python3` | 3.10 or newer | the `ai-dev` CLI and the guard hooks |

##### Required if you want to run applications (Docker)

| Dependency | Minimum | Why |
|---|---|---|
| Docker Engine | Compose 2.24 or newer | builds and runs the application, the data stack |
| `curl` | any | health checks, HTTP probes |
| `jq` | any | JSON output (`--json`) and the registry |

##### Optional (skip these if you only need tool configuration)

| Component | What it adds | You need it only if |
|---|---|---|
| Ollama + `nomic-embed-text:v1.5` | vector stack: code search, memory, MCP | you want semantic code search or the MCP servers |
| Postgres + pgvector (Docker) | shared database for compose-app projects | you want a database per project |

Install `--tools copilot,kilo,claude` on any git repository and you get committed, tool-native configuration plus guard hooks.
The data stack and vector stack are add-ons you enable later with `dev-tools/data/bin/up.sh` and `dev-tools/vector/bin/up.sh`.

#### CLI command reference

Entry point: `dev-tools/core/bin/ai-dev` (a bash shim that runs `python3 -m aidev_installer`). Run it from inside the repository you want to wire.

```text
ai-dev <command> [options]

  init        interactive wizard (default when TTY and no lock); non-interactive with --yes + flags
  update      re-render installed artifacts from the current toolkit (three-way decision against install.lock.json)
  verify      drift check, read-only; alias: check; --json
  uninstall   remove artifacts owned by ai-dev; --tool ID removes only one tool
  plan        print artifacts and diffs without writing (dry run)
  list-tools  list registered installation strategies with detection evidence
  doctor      python version, runtime path, toolkit version, guard self-test per dialect
```

Options (apply to every command that takes them):

| Option | Meaning |
|---|---|
| `--tools copilot,kilo,opencode,antigravity,cursor,claude` | comma-separated tools to install |
| `--components agents,skills,rules,hooks,mcp,commands` | comma-separated components to install |
| `--profile X` | force the project profile (compose-app, terraform, library, node, python, php, plain) |
| `--language Y` | force the language (nestjs-typescript, typescript, python, php, none) |
| `--gitignore[=local\|shared]` | exclude installed files from git (local = `.git/info/exclude`, shared = `.gitignore`); default is to commit them |
| `--yes` | accept confirmations; run non-interactively |
| `--dry-run` | show changes without writing |
| `--json` | emit machine-readable JSON |
| `--force` | replace unowned files |
| `--theirs` | prefer toolkit content on conflict |
| `--rewrite-jsonc` | allow JSONC comments to be discarded during rewrite |

Exit codes: `0` ok · `1` drift/conflict · `2` refused or bad usage.

---


## 12. Live evidence: real guard decisions

Produced on 2026-11-21 by sending a real hook payload to the guard on standard input. The test repository was a throw-away folder with `git init` and no approval marker; its path is a temporary folder. Nothing here is a class A or class B value.

Command shape (run from the toolkit root):

```bash
echo '<payload>' | AIDEV_HOME="$PWD" python3 dev-tools/core/hooks/aidev-guards.py
```

### 12.1 Host tooling is denied (G6)

Payload:

```json
{
  "hook_event_name": "PreToolUse",
  "tool_name": "run_in_terminal",
  "cwd": "/tmp/tmp.SC1WVyiVdK/demo-app",
  "tool_input": {
    "command": "npm test"
  }
}
```

Decision:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "G6: run project tooling inside Docker (docker compose exec <service> ...)"
  }
}
```

### 12.2 `git add -A` is denied (G5)

Payload:

```json
{
  "hook_event_name": "PreToolUse",
  "tool_name": "run_in_terminal",
  "cwd": "/tmp/tmp.SC1WVyiVdK/demo-app",
  "tool_input": {
    "command": "git add -A"
  }
}
```

Decision:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "G5: stage files by name, never git add -A or ."
  }
}
```

### 12.3 Reading `.env` is denied (G2)

Payload:

```json
{
  "hook_event_name": "PreToolUse",
  "tool_name": "read_file",
  "cwd": "/tmp/tmp.SC1WVyiVdK/demo-app",
  "tool_input": {
    "filePath": "/tmp/tmp.SC1WVyiVdK/demo-app/.env"
  }
}
```

Decision:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "G2: class-A secret file; use env-view.sh or hand the check to the developer"
  }
}
```

### 12.4 A source edit without approval asks (G1)

Payload:

```json
{
  "hook_event_name": "PreToolUse",
  "tool_name": "create_file",
  "cwd": "/tmp/tmp.SC1WVyiVdK/demo-app",
  "tool_input": {
    "filePath": "/tmp/tmp.SC1WVyiVdK/demo-app/src/app.ts",
    "content": "x"
  }
}
```

Decision:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "ask",
    "permissionDecisionReason": "G1: no recorded approval for source edits; run approve.sh after approving the plan"
  }
}
```

### 12.5 A push asks (G3)

Payload:

```json
{
  "hook_event_name": "PreToolUse",
  "tool_name": "run_in_terminal",
  "cwd": "/tmp/tmp.SC1WVyiVdK/demo-app",
  "tool_input": {
    "command": "git push origin feat/PROJ-1"
  }
}
```

Decision:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "ask",
    "permissionDecisionReason": "G3: push is visible to others; show the push summary and wait for yes"
  }
}
```

### 12.6 The planner limit

The same file edit as 12.4, sent to `aidev-planner-guard.py`:

```bash
echo '<payload of 12.4>' | AIDEV_HOME="$PWD" python3 dev-tools/core/hooks/aidev-planner-guard.py
```

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": "planner limit: /tmp/tmp.SC1WVyiVdK/demo-app/src/app.ts: outside the notes folder of this project. The planner writes only under ai-dev/projects-dev-notes/demo-app/"
  }
}
```

A read-only command, `git log --oneline | head`, is allowed:

```json
{
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "allow",
    "permissionDecisionReason": "planner limit: "
  }
}
```

---

## 13. How the toolkit proves itself

Each phase has a script in [tests/](../tests). They create throw-away repositories and containers with the prefix `spk`, and clean up. Run **one suite at a time**: two acceptance cases compare the list of Docker objects before and after, so any other Docker activity makes them fail.

| Suite | What it checks | Result at last run |
| --- | --- | --- |
| [check-isolation.sh](../tests/check-isolation.sh) | no other toolkit, company name, tunnel or machine path in any file; every `AIDEV_*` key documented | pass |
| [phase1-verify.sh](../tests/phase1-verify.sh) | installer, profiles, languages, links, exclude block, override, ports, foreign-toolkit refusal, `run.sh`, `dgit.sh`, `probe.sh`, report library | 169 of 169 |
| [phase2-verify.sh](../tests/phase2-verify.sh) | data stack: network, Postgres, extensions, seed, password file, opt-in services | 72 of 72 |
| [phase3-verify.sh](../tests/phase3-verify.sh) | vector stack: build, roots and refusals, exclusions, MCP tools through `call.sh`, registration | 138 of 138 |
| [phase4-guards.sh](../tests/phase4-guards.sh) | every guard G1 to G9 and the planner allowlist, with allow, ask and deny cases | 317 of 317 |
| [phase4-verify.sh](../tests/phase4-verify.sh) | kit structure: manifest, skills, instructions, agents, standards packs, front matter, links | 217 of 217 |
| [phase5-acceptance.sh](../tests/phase5-acceptance.sh) | three sample applications (Nest, Python, PHP): every command of each standards pack runs in a container; installer, run, network reachability between projects | 62 pass, 1 review |
| [phase6-docs.sh](../tests/phase6-docs.sh) | the README's five-command quick start, run verbatim, and the docs' links | 24 of 24 |

The one **review** case in acceptance is a check that needs a different toolkit's script, so it cannot run in an isolated checkout. It is reported as "review", not hidden.

---

## 14. Observations and open questions

| Item | Type | Who confirms |
| --- | --- | --- |
| Whether VS Code honours the `hooks:` frontmatter of an agent (the planner's hard limit relies on it). The hook itself is tested; the editor's use of it is not. | open question | tested in a fresh editor chat |
| The vector image is built from unpinned upstream sources, and the runtime download of one native dependency had to be disabled to build. | known risk | the maintainer, by pinning commits |
| `mcp-register.sh --apply` edits a class A file, so the developer runs it, not an agent. | by design | none |
| The guards match text, so a document that spells out a denied command (for example the automated-review one) is also denied when written by an agent. | by design | none |
| This document states test results as of the last run. Re-run the suites after a change. | note | whoever changes the toolkit |
| Compose `!override` needs Docker Compose 2.24 or newer. | prerequisite | `run.sh doctor` |

---

## 15. Reference tables

### 15.1 Settings of `config/ai-dev.env`

| Key | Default | Meaning |
| --- | --- | --- |
| `AIDEV_PREFIX` | `aidev` | name prefix of every container, volume, network, skill, agent and MCP entry |
| `AIDEV_NETWORK` | `aidev-net` | the shared Docker network |
| `AIDEV_SUBNET` | `172.31.200.0/24` | its subnet |
| `AIDEV_POSTGRES_PORT` | `25432` | host port of Postgres |
| `AIDEV_QDRANT_HTTP_PORT`, `AIDEV_QDRANT_GRPC_PORT` | `26333`, `26334` | host ports of Qdrant |
| `AIDEV_REDIS_PORT` | `26379` | host port of the optional Redis |
| `AIDEV_DYNAMODB_PORT` | `28000` | host port of the optional DynamoDB Local |
| `AIDEV_POSTGRES_IMAGE` | `pgvector/pgvector:pg17` | image, and so the major version |
| `AIDEV_API_PORT_RANGE`, `AIDEV_HEALTH_PORT_RANGE` | `5100-5199`, `5200-5299` | ranges handed out by the registry |
| `AIDEV_WORKSPACE_ROOTS` | empty | folders the vector stack may read (colon-separated) |
| `AIDEV_TICKET_REGEX` | `[A-Z][A-Z0-9]+-[0-9]+` | ticket pattern |
| `AIDEV_OLLAMA_PORT`, `AIDEV_EMBEDDING_MODEL`, `AIDEV_OLLAMA_HOST_IP` | `11434`, `nomic-embed-text:v1.5`, detected | embeddings |
| `AIDEV_UP_WAIT_SECONDS` | `60` | how long `run.sh up` waits for an HTTP answer |
| `AIDEV_DGIT_SERVICE`, `AIDEV_DGIT_WORKDIR`, `AIDEV_DGIT_NO_INSTALL` | auto, auto, `0` | `dgit.sh` overrides |
| `AIDEV_PROBE_IMAGE` | `aidev-workbench:local` | image of the probe container and the report renderer (the shared workbench) |
| `AIDEV_WORKBENCH_IMAGE`, `AIDEV_WORKBENCH_VOLUME` | `aidev-workbench:local`, `aidev-workbench-tools` | the one image for skill tools and the volume its heavy tools are installed into (`dev-tools/workbench/`) |

### 15.2 Settings of `config/guards.conf`

| Line | Meaning |
| --- | --- |
| `protected <glob>` | never modified by an agent (G5) |
| `secret <glob>` | never read or edited, added to the built-in class A list (G2) |
| `branch <name>` | never pushed to directly (G4); the project's default branch is added automatically |
| `ask <glob>` | edits always need the developer's yes (G7) |
| `host-tool <name>` | a command denied on the host, added to the built-in list (G6) |
| `allow-host-tool <name>` | a built-in host tool this project may run on the host |
| `require-dgit yes` | raw `git commit` is denied; commits go through `dgit.sh` (G5) |

### 15.3 Ports

| Port | Service | Bound to |
| --- | --- | --- |
| 25432 | Postgres | 127.0.0.1 |
| 26333, 26334 | Qdrant HTTP, gRPC | 127.0.0.1 |
| 26379 | Redis (opt-in) | 127.0.0.1 |
| 28000 | DynamoDB Local (opt-in) | 127.0.0.1 |
| 5100 to 5199 | application ports of wired projects | 127.0.0.1 via the override |
| 5200 to 5299 | health ports of wired projects | 127.0.0.1 via the override |
| 11434 | Ollama | host |

### 15.4 Data relationships

```mermaid
erDiagram
  PROJECT ||--o| PORT_ROW : "compose-app only"
  PROJECT ||--|| LOCAL_DEV_STATE : "has state folder"
  PROJECT ||--o{ STORY : "has stories"
  PROJECT ||--o| PG_DATABASE : "compose-app only"
  PROJECT ||--o| QDRANT_COLLECTION : "after reindex"
  PROJECT ||--o{ KIT_LINK : "chosen by profile and language"
  STORY ||--o{ LOG : "has logs"
  STORY ||--o{ PLAN : "has plans"
  PROJECT {
    string name "repository folder name"
    string profile "compose-app, terraform, library, node, python, php, plain"
    string language "nestjs-typescript, typescript, python, php, none"
  }
  PORT_ROW {
    string alias
    int api
    int health
  }
  LOCAL_DEV_STATE {
    file project_env
    file database_env
  }
```

### 15.5 Main commands

`core/` means `./ai-dev/dev-tools/core/bin/`, run from the repository root.

| Task | Command |
| --- | --- |
| Wire or repair a repository | `ai-dev init` (CLI) or `core/install.sh` (checkout) |
| Check for drift (read-only) | `ai-dev verify` (CLI) or `core/install.sh --check` (checkout) |
| Start the data stack | `ai-dev/dev-tools/data/bin/up.sh` |
| Create the project's database | `ai-dev/dev-tools/data/bin/seed.sh` |
| Start the application | `core/run.sh up` |
| Status, logs, stop, doctor | `core/run.sh status`, `logs`, `stop`, `doctor` |
| Git inside the container | `./dgit.sh <git args>` |
| Run a command next to the application | `core/probe.sh sh -c 'curl -s http://localhost:<port>/ \| jq'` |
| Start the vector stack, index the project | `ai-dev/dev-tools/vector/bin/up.sh`, then `reindex.sh` |
| Open an approval window after approving a plan | `ai-dev/dev-tools/core/hooks/approve.sh [minutes]` |
| Fill the workbench tools volume (once per machine) | `ai-dev/dev-tools/workbench/bin/ub.sh init --uml` |
| Quality gates for a story's changed functions | `ai-dev/dev-tools/workbench/bin/ub.sh gate --story <STORY-ID>` |
| Architecture diagram from the code | `ub.sh uml ir --policy <file> --out <dir>`, then `ub.sh uml render --ir <dir>/<name>.edn --out <file>.md` |

---

## 16. References

| Topic | File |
| --- | --- |
| Rules for every agent session | [AGENTS.md](../AGENTS.md) |
| Overview and five-command quick start | [README.md](../README.md) |
| Detailed install/run/vector-stack quick start | [quickstart.md](quickstart.md) |
| Step-by-step adoption | [adoption-guide.md](adoption-guide.md) |
| Terms | [glossary.md](glossary.md) |
| Add a language or standards pack | [add-a-standards-pack.md](add-a-standards-pack.md) |
| Core tools | [dev-tools/core/README.md](../dev-tools/core/README.md) |
| Data stack | [dev-tools/data/README.md](../dev-tools/data/README.md) |
| Vector stack | [dev-tools/vector/README.md](../dev-tools/vector/README.md) |
| Agent kit | [agent-kit/README.md](../agent-kit/README.md), [manifest.tsv](../agent-kit/manifest.tsv) |
| Guards | [aidev-guards.py](../dev-tools/core/hooks/aidev-guards.py), [aidev-planner-guard.py](../dev-tools/core/hooks/aidev-planner-guard.py), [guards.conf](../config/guards.conf) |
| Report library | [dev-tools/core/report/README.md](../dev-tools/core/report/README.md) |
| Sample applications | [examples/README.md](../examples/README.md) |
| Tests | [tests/](../tests) |
