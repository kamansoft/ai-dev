# ai-dev

**AI-assisted software development, wired once per repository.**

`ai-dev` gives every repository its own committed, tool-native AI configuration: three agents (planner, implementer, verifier), skills,
guard hooks, MCP servers, and story notes — rendered into the configuration files each AI editor already reads (Copilot, Kilo Code,
OpenCode, Antigravity, Cursor, Claude Code). The configuration travels with the code, so every teammate gets the same kit.

### What you get, in one glance

| Before ai-dev | With ai-dev |
|---|---|
| Every developer configures their AI editor by hand | One command renders identical configuration for every tool |
| Guard rules are text that models can ignore | Guard hooks (G1–G9) are code that block dangerous calls |
| AI work is lost or scattered across PRs | Every story has its own notes folder (context, plans, logs, reports) |
| Host tooling runs package managers and tests on your machine | Everything runs in Docker |
| Vector search, memory, MCP require separate setup | Optional add-on — works standalone without it |

### Install from npm

`ai-dev` is installed **once per machine** (host), and all main functionality lives in that host-installed command. Then run `ai-dev init` inside any repository you want to wire. Per-project `ai-dev init` renders only the tool-native configuration for the AI extensions you choose (agents, skills, rules, hooks, MCP) — there is no per-project install script.

**Prerequisites:** `git`, `bash`, `python3` (3.10 or newer). The npm package includes a `postinstall` script that verifies Python at install time.

```bash
# 1. Allow install scripts for this package (one time per machine)
#    Required because the package runs postinstall.js to verify python3 >= 3.10.
npm config set allow-scripts=@kamansoft/ai-dev --location=user

# 2. Install the CLI globally (one time per machine)
#    npm 11.x uses --location=global instead of -g when no package.json is in cwd.
npm install --location=global @kamansoft/ai-dev

# 3. Verify the install
ai-dev doctor
ai-dev list-tools

# 4. In your own repository, wire the toolkit configuration
cd ~/projects/your-repo
ai-dev init --yes --tools copilot,kilo,claude
```

**No checkout required** — the `ai-dev` command pulls its Python implementation from its npm vendor snapshot, so a project only needs `git`, `bash`, `python3` (3.10+).

> **Note:** The package is published as `@kamansoft/ai-dev` on the npm registry. Installing from any directory works — you do not need to clone this repository or run from inside it. The `-g` flag combined with `--allow-scripts` fails on npm 11.x; use `--location=global` and set `allow-scripts` via `npm config` instead.
>
> In non-TTY / CI contexts, `ai-dev update` prompts interactively and fails without `--yes`. Always run `ai-dev update --yes` there.

## License

This project is licensed under the [MIT License](LICENSE) — the most common simple and permissive open-source license (OSI-approved), used by Babel, .NET, and Rails.

Copyright (c) 2026 Kamansoft.

### Update from npm

```bash
# Check for updates
npm outdated -g @kamansoft/ai-dev

# Update to latest version
npm update --location=global @kamansoft/ai-dev

# Or install a specific version
npm install --location=global @kamansoft/ai-dev@1.0.1

# Verify the update
ai-dev doctor
ai-dev list-tools
```

### Install from checkout (toolkit contributors)

If you are modifying the toolkit itself, or need a particular development revision, clone this repository and use the local entry point instead:

| # | Command | What it does |
|---|---------|--------------|
| 1 | `git clone <this-repo> ~/projects/ai-dev && cd ~/projects/ai-dev` | Clone the toolkit |
| 2 | `cp -r examples/python-api ~/projects/python-api && cd ~/projects/python-api && git init -q -b main && git add . && git commit -qm "initial import"` | Copy the sample out and commit it |
| 3 | `/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot` | Run the wizard: renders Copilot configuration, copies the `ai-dev/` runtime, writes `ai-dev/install.lock.json` |
| 4 | `/path/to/ai-dev/dev-tools/core/bin/install.sh` | Wires the runtime: picks profile/language, allocates host ports, writes the compose override and `dgit.sh` |
| 5 | `/path/to/ai-dev/dev-tools/data/bin/up.sh && ./ai-dev/dev-tools/core/bin/run.sh up --build` | Starts shared Postgres + pgvector (once per machine), then builds and starts the application on network `aidev-net` |

```bash
# 1. Clone the toolkit and copy the sample
cp -r /path/to/ai-dev/examples/python-api ~/projects/python-api && cd ~/projects/python-api && git init -q -b main && git add . && git commit -qm "initial import"

# 2. Install the toolkit configuration (checkout path)
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot

# 3. Wire the runtime
/path/to/ai-dev/dev-tools/core/bin/install.sh

# 4. Start the shared data stack and the application
/path/to/ai-dev/dev-tools/data/bin/up.sh && ./ai-dev/dev-tools/core/bin/run.sh up --build

# 5. Call the application
curl -s "http://127.0.0.1:$(awk -F'\t' '$1=="python-api" {print $3}' /path/to/ai-dev/registry/ports.tsv)/db"
```

**What just happened:** You went from a bare sample to a running application in one shot. Step 1 is the only one that touches your repo; steps 2–5 use the toolkit. The `ai-dev` CLI wizard works without Docker, Ollama, or the vector stack — those are add-ons you enable later only if you need them (see step 4's data stack and the optional section below).

## Host dependencies: required vs optional

### Required (to wire any repository)

These are the only host tools you need to install and run `ai-dev`:

| Dependency | Minimum | Why |
|---|---|---|
| `git` | any | repositories, commits, the default branch |
| `bash` | any | the installer and runtime scripts |
| `python3` | 3.10 or newer | the `ai-dev` CLI and the guard hooks |

### Required if you want to run applications (Docker)

| Dependency | Minimum | Why |
|---|---|---|
| Docker Engine | Compose 2.24 or newer | builds and runs the application, the data stack |
| `curl` | any | health checks, HTTP probes |
| `jq` | any | JSON output (`--json`) and the registry |

### Optional (skip these if you only need tool configuration)

| Component | What it adds | You need it only if |
|---|---|---|
| Ollama + `nomic-embed-text:v1.5` | vector stack: code search, memory, MCP | you want semantic code search or the MCP servers |
| Postgres + pgvector (Docker) | shared database for compose-app projects | you want a database per project |

**The `ai-dev` CLI wizard works without Docker, Ollama, or the vector stack.** Install `--tools copilot,kilo,claude` on any git
repository and you get committed, tool-native configuration plus guard hooks. The data stack and vector stack are add-ons you enable
later with `ai-dev/dev-tools/data/bin/up.sh` and `ai-dev/dev-tools/vector/bin/up.sh`.

### Debian / Ubuntu

Required host tools:

```bash
sudo apt-get update && sudo apt-get install -y \
  git bash python3
```

For Docker and the optional stacks:

```bash
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin curl jq
```

### macOS (Homebrew)

Required host tools:

```bash
brew install git bash python3
```

For Docker and the optional stacks:

```bash
brew install --cask docker
brew install curl jq
```

Then start Docker Desktop.

Ollama is optional — pull the embedding model only if you want the vector stack:

```bash
ollama pull nomic-embed-text:v1.5
```

## The `ai-dev` command

Entry point: `ai-dev` (installed globally from npm), or `dev-tools/core/bin/ai-dev` (the bash shim when running from a checkout). Run it from inside the repository you want to wire.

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
| `--track-notes {yes,no}` | mark/unmark the story-notes folder for git tracking (default: tracked; excluded via `.git/info/exclude` when no) |
| `--track-ai-dev {yes,no}` | mark/unmark the rest of `ai-dev/` for git tracking (default: tracked; excluded via `.git/info/exclude` when no) |
| `--yes` | accept confirmations; run non-interactively |
| `--dry-run` | show changes without writing |
| `--json` | emit machine-readable JSON |
| `--force` | replace unowned files |
| `--theirs` | prefer toolkit content on conflict |
| `--rewrite-jsonc` | allow JSONC comments to be discarded during rewrite |

Exit codes: `0` ok · `1` drift/conflict · `2` refused or bad usage.

### Typical flow for an existing repository

```bash
cd ~/projects/your-repo
ai-dev init --yes --tools copilot,kilo,claude
```

`ai-dev init` asks (or takes `--yes`) which tools to install. The wizard prints what it detected: the **profile** (what kind of
repository) and the **language** (which standards pack). Override a wrong guess with `--profile` / `--language`.

`ai-dev --help` lists the rest: `update`, `verify`, `plan`, `list-tools`, `doctor` and `uninstall`. The
[installer tools matrix](docs/installer-tools.md) says what each tool receives and what it cannot do.

`ai-dev verify` is read-only and exits 1 when installed artifacts drifted from the lock. `ai-dev update` re-renders from the
current toolkit and applies the three-way update decision (unchanged → nothing, locally edited → kept and reported, both sides
changed → written next to the original as `.ai-dev-new` and reported as a conflict). `ai-dev uninstall --yes` removes everything
ai-dev installed and leaves your story notes untouched.

## Principles

1. **Plan first.** No code before an approved plan; every action is logged.
2. **Only what the tools read is tracked.** The installer renders each tool's own configuration files (they belong in the repository,
   next to the code they govern) and keeps every machine-specific file — the runtime copy, the state folder, the backups — excluded.
3. **Everything runs in Docker.** Builds, tests and API calls run in containers, never with host tooling.
4. **Self-contained.** Own names (`aidev-`), own network, own ports, own data. No dependency on any other toolkit.
5. **One toolkit per repository.** The installer refuses a repository that is already wired to a different toolkit.
6. **Secrets are never read by agents.** Class A (infrastructure credentials) is never opened; class B (test users) only for
   development requests; class C (metadata) is free.
7. **Write for a reader with no context.** Every artifact explains its players, concepts and workflow, with diagrams.

## Architecture at a glance

ai-dev is **one folder per machine** reached from every repository through a single symlink. It provides three AI agents (planner, implementer, verifier), guard hooks, shared Docker containers and per-project story notes — without adding tracked files to any repository.

```mermaid
flowchart LR
  DEV[["Developer<br/>editor + AI agents"]]
  subgraph REPO["Any repository<br/>(one per project)"]
    LINK[["ai-dev symlink<br/>kit links<br/>compose override"]]
    APP[["application container<br/>(compose-app profile only)"]]
  end
  subgraph TK["ai-dev folder<br/>(one per machine)"]
    CORE[["dev-tools/core<br/>install, run, guards, report"]]
    KIT[["agent-kit<br/>skills, agents, instructions"]]
    CFG[["config<br/>ai-dev.env, guards.conf"]]
    NOTES[["projects-dev-notes/<project><br/>story notes + local-dev state"]]
  end
  subgraph STACKS["Shared containers<br/>(start once per machine)"]
    DATA[["aidev-postgres<br/>:25432 (+ pgvector)"]]
    VEC[["aidev-vector<br/>Qdrant :26333 + MCP"]]
  end
  NET((("Docker network<br/>aidev-net")))
  OLL["Ollama on host<br/>:11434"]

  DEV --> CORE
  DEV --> KIT
  CORE --> LINK
  CORE --> NOTES
  CFG --> CORE
  APP --- NET
  DATA --- NET
  VEC --- NET
  VEC --> OLL
  DEV -. "MCP over docker exec" .-> VEC
```

**Three ideas hold it together:**

1. **One copy of the tooling**, reached from every repository through one symlink.
2. **One private Docker network** (`aidev-net`) so wired applications and shared stacks reach each other by name.
3. **Everything runs in Docker**, and the rules are enforced by hooks (guards G1–G9), not by text.

### Where to read the full architecture

The detailed architecture lives in **[docs/architecture.md](docs/architecture.md)**. It covers:

- [**The system on one page**](docs/architecture.md#2-the-system-on-one-page) — players, concepts and the full Mermaid diagrams for the network, database flow, story lifecycle, guards and the installer CLI.
- [**How a repository gets wired**](docs/architecture.md#8-how-a-repository-gets-wired) — `ai-dev init` renders tool-native config, `install.sh` wires ports, override and `dgit.sh`.
- [**Running an application**](docs/architecture.md#9-running-an-application-network-database-ports) — `aidev-net`, the compose override, per-project databases and the port registry.
- [**The vector stack and MCP**](docs/architecture.md#10-the-vector-stack-and-mcp) — Qdrant, Ollama, embeddings and the three MCP servers.
- [**The agent layer**](docs/architecture.md#11-the-agent-layer-kit-guards-planner-limit-story-lifecycle) — agents, guards G1–G9, the planner hard limit, reports and the workbench.
- [**Live evidence**](docs/architecture.md#12-live-evidence-real-guard-decisions) — real guard decisions produced by running the hooks.

## AI Fluency 4D Framework Compliance

The ai-dev toolkit **operationalizes the Anthropic AI Fluency 4D Framework** (Delegation, Description, Discernment, Diligence) as executable architecture with enforcement and auditability. See the detailed analysis: [AI Fluency 4D Compliance](docs/ai-fluency-4d-compliance.md).

| 4D Competency | How ai-dev Implements It |
|---------------|--------------------------|
| **Delegation** | Three specialized agents (`aidev-planner`, `aidev-implementer`, `aidev-verifier`) with non-overlapping roles and hook-enforced hard limits; profile/language detection loads only relevant skills; approval gate before any code change. |
| **Description** | Structured plan templates, agent specifications, skill triggers, ub-mode method, Docker-only launchers, guard rules as performance specs, language-specific coding standards packs. |
| **Discernment** | Quality gates on changed functions (CRAP < 10, no duplicate ≥ 0.8, 0 survived/uncovered mutants); behaviour tests required; standards review of diffs; full HTTP transcripts in acceptance reports; log every action; architecture diagram validation; guard decisions on every tool call. |
| **Diligence** | Self-contained toolkit (own network, ports, data); only the tools' own configuration is tracked, machine state stays excluded; secrets never read by agents (Class A denied by guard G2); everything runs in Docker; complete audit trails; self-contained reports; human gates for push/PR/merge; protected files never modified. |

The three modes of human-AI interaction map directly to ai-dev workflows:
- **Automation** → `aidev-implementer`, `ub.sh gate`, `probe.sh`
- **Augmentation** → `aidev-planner` + developer, `aidev-verifier` + developer
- **Agency** → Skills (`aidev-vector-stack`, `aidev-quality-gates`, `aidev-architecture-diagrams`) configuring persistent AI capabilities

## Layout

```text
ai-dev/
├── AGENTS.md            rules every agent follows
├── config/              ai-dev.env (names, ports, roots), guards.conf (what the guards protect), index-excludes.txt
├── agent-kit/           skills (with the standards packs), instructions, agents, hooks, manifest.tsv
├── dev-tools/           core (installer, launchers, guard hooks, report library), data, vector, workbench (the one image for skill tools)
├── docs/                adoption guide, glossary, how to add a standards pack
├── registry/            ports.tsv per machine (created from ports.tsv.example)
├── examples/            three sample projects: NestJS, Python, PHP
├── projects-dev-notes/  one folder per wired project (git-ignored)
└── tests/               checks for this toolkit itself
```

Each tool has its own README: [core](dev-tools/core/README.md), [data](dev-tools/data/README.md), [vector](dev-tools/vector/README.md),
[workbench](dev-tools/workbench/README.md), [agent kit](agent-kit/README.md), [report library](dev-tools/core/report/README.md),
[examples](examples/README.md).

## Location

`ai-dev` can live anywhere. Scripts find their home from their own location, or from `AIDEV_HOME` when it is set. A wired repository keeps
its own copy of the runtime under `ai-dev/`; that copy records the toolkit that produced it in `ai-dev/VERSION`, and falls back to its own
`local-dev/` folder when the toolkit is no longer on the machine. After moving the toolkit, run `ai-dev update` in each wired repository
(and `mcp-register.sh --apply` if you registered the MCP entries).

## Verify the toolkit itself

| Suite | Proves | Needs |
| --- | --- | --- |
| `tests/check-isolation.sh` | no reference to other toolkits, companies or machine paths; every config key documented | nothing |
| `tests/phase1-verify.sh` | installer, profiles, links, ports, override, run, probe, report | Docker |
| `tests/phase2-verify.sh` | the data stack and a project using it | Docker |
| `tests/phase3-verify.sh` | the vector stack, MCP register, indexing, memory | Docker, Ollama |
| `tests/phase4-guards.sh` | guards G1 to G9 and the planner's hard limit, with real hook payloads | python3 |
| `tests/phase4-verify.sh` | the kit, every link, every Mermaid diagram, the install into six repository kinds | Docker |
| `tests/phase5-acceptance.sh` | end-to-end acceptance of the ten criteria, rendered as a report | Docker, Ollama |
| `tests/phase6-docs.sh` | the five commands above, run exactly as written | Docker |
| `tests/phase7-quality.sh` | the workbench and the ub-mode tools (crapper, dryer, mutator, uml-viewer) on the NestJS and Python samples, inside their own images | Docker |
| `tests/phase8-installer.sh` | the `ai-dev` CLI: init, update, verify, uninstall, plan, list-tools, doctor | Docker |
| `tests/phase9-npm.sh` | the npm package: launcher, vendor snapshot, init/verify/uninstall from a fresh install | npm, python3 |

Every suite works on a copy under `tmp/` with throwaway names (prefix `spk*`) and removes what it created.
