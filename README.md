# ai-dev

**AI-assisted software development, wired once per repository.**

`ai-dev` gives every repository its own committed, tool-native AI configuration: three agents (planner, implementer, verifier), skills, guard hooks, MCP servers, and story notes — rendered into the configuration files each AI editor already reads. The configuration travels with the code, so every teammate gets the same kit.

One command. Every tool. Every teammate.

---

## Why ai-dev

Most teams configure their AI editor by hand, one person at a time. The result:

- Different instructions for every developer and every tool
- Guard rules that live in documentation nobody reads
- AI work scattered across PRs, never tied to a story
- Package managers, tests, and API calls running on host machines instead of in isolated containers

`ai-dev` fixes all four. One command renders identical, enforced AI tooling into your repository — for every tool, every teammate.

**Five minutes to wire a repo. Zero configuration drift after that.**

---

## What you get, in one glance

| Before ai-dev | With ai-dev |
|---|---|
| Every developer configures their AI editor by hand | One command renders identical configuration for Copilot, Kilo Code, OpenCode, Antigravity, Cursor, and Claude Code |
| Guard rules are text that models can ignore | Guard hooks (G1–G9) are code that block dangerous calls — every tool call is gated |
| AI work is lost or scattered across PRs | Every story gets its own notes folder: context, plans, logs, reports |
| Host tooling runs package managers and tests on your machine | Everything runs in Docker — isolated, reproducible, never on your host |
| Vector search, memory, MCP require separate setup | Built-in RAG system: code indexed into a vector database (Qdrant), queried via MCP — opt-in, works standalone without it |

---

## AI tool compatibility

ai-dev renders the same three agents, skills, rules and guard policy into each tool's native configuration format. Not every tool supports every component: `commands` (slash commands) are only emitted for tools that have a native command concept.

| Tool | ID | Agents | Skills | Rules | Hooks | MCP | Commands | Notes |
|---|---|---|---|---|---|---|---|---|
| GitHub Copilot | `copilot` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | Skills at `.github/skills`; legacy `.vscode/mcp.json` optional |
| Kilo Code | `kilo` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | `.kilo/commands/`; permissions last-match-wins |
| OpenCode | `opencode` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Only V2 schema emitted |
| Antigravity | `antigravity` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | Rules ≤ 24000 bytes; hook fails open |
| Cursor | `cursor` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | Planner/verifier tool restriction limited |
| Claude Code | `claude` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | Own `.claude/skills` copy |

**Kilo Code, not Codex.** The `kilo` tool targets **Kilo Code** (https://kilocode.ai). There is no OpenAI Codex strategy in ai-dev; if you use Codex, select another supported tool.

See [docs/installer-tools.md](docs/installer-tools.md) for the exact file paths per tool, guard dialects, limitations, and how to add a new tool.

---

## Quick start

**Prerequisites:** `git`, `bash`, `python3` (3.10 or newer). The npm package includes a `postinstall` script that verifies Python at install time.

```bash
# 1. Allow install scripts for this package (one time per machine)
npm config set allow-scripts=@kamansoft/ai-dev --location=user

# 2. Install the CLI globally (one time per machine)
npm install --location=global @kamansoft/ai-dev

# 3. Verify the install
ai-dev doctor

# 4. In your own repository, wire the toolkit
cd ~/projects/your-repo
ai-dev init --yes --tools copilot,kilo,claude
```

That's it. `ai-dev init` renders the tool-native config, copies the runtime, wires the compose-app runtime (ports, override, `dgit.sh`), and writes the lock file. No separate install script needed.

For compose-app projects (applications with a `docker-compose.yaml`), `ai-dev init` also allocates host ports, writes `docker-compose.override.yaml`, and creates the `dgit.sh` shim. Then:

```bash
# 5. Start the shared data stack (once per machine)
ai-dev/dev-tools/data/bin/up.sh

# 6. Build and start the application
./ai-dev/dev-tools/core/bin/run.sh up --build
```

**For the complete step-by-step guide** — including how to install and configure the optional vector stack (Qdrant + aperio, semantic code search, memory, MCP) — see [docs/quickstart.md](docs/quickstart.md).

---

## How it works

`ai-dev` has two layers:

| Layer | What it does | When |
|---|---|---|
| **A. Tool-native config** | Renders each AI tool's own config (agents, skills, rules, hooks, MCP) so it travels with the code | `ai-dev init` — committed to the repo |
| **B. Project runtime** | Copies `ai-dev/` runtime copy (`run.sh`, `probe.sh`, guards, Docker data/vector stacks) and wires the compose-app runtime (ports, override, `dgit.sh`) | `ai-dev init` — machine state excluded from git |

The host-installed `ai-dev` command does all the work. Per-project `ai-dev init` only renders what is particular to that project — the AI extensions chosen, their configuration, and the compose-app runtime wiring.

```mermaid
flowchart LR
  DEV[["Developer<br/>editor + AI agents"]]
  subgraph REPO["Any repository"]
    LINK[["tool-native config<br/>.github/, .kilo/, .opencode/, .claude/, AGENTS.md"]]
    RUN[["ai-dev/ runtime copy<br/>run.sh, probe.sh, guards, local-dev/"]]
    EXTRA[["compose override<br/>ports.tsv, dgit.sh (compose-app)"]]
  end
  DEV --> LINK
  DEV --> RUN
  DEV --> EXTRA
```

---

## Named features

### Three agents, enforced by hooks

`aidev-planner`, `aidev-implementer`, `aidev-verifier` — each with non-overlapping roles and hook-enforced hard limits. The planner cannot edit source. The implementer cannot merge. The verifier checks evidence, not vibes.

### Guard hooks (G1–G9)

Every tool call is gated by a hook that reads the call and prints a decision: allow, ask, or deny. Configured by `config/guards.conf`. Secrets are never read by agents (Class A denied by guard G2).

### Story notes

Every story gets its own `projects-dev-notes/<STORY-ID>/` folder: context, plans, logs, reports. Human-owned requirements (never edited by agents) live alongside agent-maintained artifacts.

### Compose-app runtime wiring

For projects with a `docker-compose.yaml`:
- Host ports allocated from `registry/ports.tsv` (reuse or first-free)
- `docker-compose.override.yaml` rendered from the toolkit template (project extras untouched)
- `dgit.sh` shim for git-inside-container
- State folder + `env/database.env` for the shared data stack

### Everything in Docker

Builds, tests, and API calls run in containers — never on your host. The data stack (Postgres + pgvector) and vector stack (Qdrant + Ollama MCP) are shared per machine, networked over `aidev-net`.

### Optional vector stack

Semantic code search, memory, and MCP servers — opt-in, not required. The `ai-dev` CLI works standalone without Docker, Ollama, or the vector stack.

### RAG: retrieval-augmented generation

`ai-dev` provides a **RAG system** (retrieval-augmented generation) backed by a vector database. Code is indexed into a Qdrant collection with embeddings; the editor's AI agent queries Qdrant via MCP to retrieve relevant code chunks before generating answers. Aperio adds memory and wiki storage with the same embeddings. This grounds the agent's answers in your actual codebase — not just its training data — reducing hallucinations and freeing it from re-reading files. See [docs/architecture.md](docs/architecture.md#10-the-vector-stack-and-mcp) for the full RAG architecture.

---

## Requirements

### Required (to wire any repository)

| Dependency | Minimum | Why |
|---|---|---|
| `git` | any | repositories, commits, the default branch |
| `bash` | any | the installer and runtime scripts |
| `python3` | 3.10 or newer | the `ai-dev` CLI and the guard hooks |

### Required for running applications (Docker)

| Dependency | Minimum | Why |
|---|---|---|
| Docker Engine | Compose 2.24 or newer | builds and runs the application, the data stack |
| `curl` | any | health checks, HTTP probes |
| `jq` | any | JSON output (`--json`) and the registry |

### Optional (skip if you only need tool configuration)

| Component | What it adds | You need it only if |
|---|---|---|
| Ollama + `nomic-embed-text:v1.5` | vector stack: code search, memory, MCP | semantic code search or MCP servers |
| Postgres + pgvector (Docker) | shared database for compose-app projects | a database per project |

### Debian / Ubuntu

```bash
# Required host tools
sudo apt-get update && sudo apt-get install -y git bash python3

# For Docker and the optional stacks
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin curl jq
```

### macOS (Homebrew)

```bash
brew install git bash python3

# For Docker and the optional stacks
brew install --cask docker
brew install curl jq
```

Then start Docker Desktop. Ollama is optional — pull the embedding model only if you want the vector stack:

```bash
ollama pull nomic-embed-text:v1.5
```

---

## The `ai-dev` command

```text
ai-dev <command> [options]

  init        interactive wizard; non-interactive with --yes + flags
  update      re-render installed artifacts from the current toolkit
  verify      drift check, read-only; alias: check; --json
  uninstall   remove artifacts owned by ai-dev; --tool ID removes one tool
  plan        print artifacts and diffs without writing (dry run)
  list-tools  list registered installation strategies with detection evidence
  doctor      python version, runtime path, toolkit version, guard self-test per dialect
```

Options apply to every command that takes them: `--tools`, `--components`, `--profile`, `--language`, `--gitignore`, `--allow-track`, `--untrack`, `--untrack-all`, `--track-notes`, `--track-ai-dev`, `--yes`, `--dry-run`, `--json`, `--force`, `--theirs`, `--rewrite-jsonc`.

Exit codes: `0` ok · `1` drift/conflict · `2` refused or bad usage.

---

## Update from npm

```bash
# Check for updates
npm outdated -g @kamansoft/ai-dev

# Update to latest version
npm update --location=global @kamansoft/ai-dev

# Verify the update
ai-dev doctor
```

---

## Install from checkout (toolkit contributors)

If you are modifying the toolkit itself, or need a particular development revision, clone this repository and use the local entry point instead:

| # | Command | What it does |
|---|---------|--------------|
| 1 | `git clone <this-repo> ~/projects/ai-dev && cd ~/projects/ai-dev` | Clone the toolkit |
| 2 | `cp -r examples/python-api ~/projects/python-api && cd ~/projects/python-api && git init -q -b main && git add . && git commit -qm "initial import"` | Copy the sample out and commit it |
| 3 | `/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot` | Runs the wizard: renders Copilot configuration, copies the `ai-dev/` runtime, writes `ai-dev/install.lock.json`, and wires the compose-app runtime (host ports, compose override, `dgit.sh`) |
| 4 | `/path/to/ai-dev/dev-tools/data/bin/up.sh && ./ai-dev/dev-tools/core/bin/run.sh up --build` | Starts shared Postgres + pgvector (once per machine), then builds and starts the application |

```bash
# 2. Install the toolkit configuration and wire the runtime (checkout path)
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot

# 3. Start the shared data stack and the application
/path/to/ai-dev/dev-tools/data/bin/up.sh && ./ai-dev/dev-tools/core/bin/run.sh up --build

# 4. Call the application
curl -s "http://127.0.0.1:$(awk -F'\t' '$1=="python-api" {print $3}' /path/to/ai-dev/registry/ports.tsv)/db"
```

---

## Architecture

ai-dev has two layers: **tool-native config** (committed, travels with the code) and **project runtime** (machine state, excluded from git). Both are rendered by the host-installed `ai-dev` command. For the full picture — network, database flow, story lifecycle, guards, and the installer CLI — see [docs/architecture.md](docs/architecture.md).

**Key design decisions:**

1. **Git-excluded by default.** Installed files are written to `.git/info/exclude` (machine-local, not committed). Use `--allow-track <path>` to selectively commit specific configuration paths. Machine state (runtime copy, state folder, backups) is always excluded.
2. **Everything runs in Docker.** Builds, tests, and API calls run in containers — never on your host.
3. **Self-contained.** Own names (`aidev-`), own network, own ports, own data. No dependency on any other toolkit.
4. **One toolkit per repository.** The installer refuses a repository that is already wired to a different toolkit.
5. **Secrets are never read by agents.** Class A (infrastructure credentials) is never opened; class B (test users) only for development requests; class C (metadata) is free.
6. **Plan first.** No code before an approved plan; every action is logged.

---


## Where to go next

| Document | What it covers |
|---|---|
| [docs/quickstart.md](docs/quickstart.md) | Step-by-step quick start: install, wire your repo, run the app, and install the vector stack |
| [docs/adoption-guide.md](docs/adoption-guide.md) | Step-by-step adoption: what you get, install, wire, run, work a story, remove |
| [docs/architecture.md](docs/architecture.md) | Full system design: players, concepts, network, story lifecycle, RAG vector stack, installer CLI |
| [docs/installer-tools.md](docs/installer-tools.md) | What each AI tool receives, limitations, and the recipe for adding another |
| [docs/packaging.md](docs/packaging.md) | npm packaging, vendor snapshot, versioning |
| [docs/glossary.md](docs/glossary.md) | Alphabetical glossary of all terms |
| [docs/add-a-standards-pack.md](docs/add-a-standards-pack.md) | Adding a new language standards pack |

---

## AI Fluency 4D Framework Compliance

ai-dev operationalizes the [Anthropic AI Fluency 4D Framework](docs/ai-fluency-4d-compliance.md) (Delegation, Description, Discernment, Diligence) as executable architecture. See [docs/ai-fluency-4d-compliance.md](docs/ai-fluency-4d-compliance.md) for the detailed analysis.

---

## Layout

```text
ai-dev/
├── AGENTS.md            rules every agent follows
├── config/              ai-dev.env, guards.conf, index-excludes.txt
├── agent-kit/           skills, instructions, agents, hooks, manifest.tsv
├── dev-tools/           core (installer, launchers, guards, report), data, vector, workbench
├── docs/                quickstart, adoption guide, glossary, standards pack guide
├── registry/            ports.tsv per machine
├── examples/            three sample projects: NestJS, Python, PHP
├── projects-dev-notes/  one folder per wired project (git-ignored)
└── tests/               checks for this toolkit itself
```

---

## Verify the toolkit itself

| Suite | Proves | Needs |
| --- | --- | --- |
| `tests/check-isolation.sh` | no reference to other toolkits; every config key documented | nothing |
| `tests/phase1-verify.sh` | installer, profiles, links, ports, override, run, probe | Docker |
| `tests/phase8-installer.sh` | the `ai-dev` CLI: init, update, verify, uninstall, plan, list-tools, doctor | Docker |
| `tests/phase9-npm.sh` | the npm package: launcher, vendor snapshot, init/verify/uninstall from a fresh install | npm, python3 |
| `tests/phase4-guards.sh` | guards G1 to G9 with real hook payloads | python3 |

---

## License

This project is licensed under the [MIT License](LICENSE) — the most common simple and permissive open-source license (OSI-approved), used by Babel, .NET, and Rails.

Copyright (c) 2026 Kamansoft.
