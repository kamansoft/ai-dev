# ai-dev

A self-contained toolkit for AI-assisted software development on **any** project. It has two layers:

- **Agent kit:** what AI agents *load*. Skills (how to do a task), instructions (short rules by file type), agents (planner,
  implementer, verifier) and guard hooks (what is blocked or needs your yes), plus digests of public coding standards for
  NestJS + TypeScript, Python and PHP.
- **Harness:** what scripts *run*. The `ai-dev` CLI renders each AI tool's own configuration files in a repository, copies the
  runtime it needs, and wires the compose overrides, a shared network, a data stack (Postgres + pgvector), a vector stack (code
  index, embeddings, memory) and a report library.

Every piece of work is a **story** with its own notes folder (context, plans, logs, scripts, reports), so the history of a project
is readable by someone who never saw the ticket.

```mermaid
flowchart LR
  R["your git repo"] -->|"ai-dev init<br/>(rendered tool config, copied runtime)"| K["agent kit<br/>skills, agents, hooks"]
  R --> H["harness<br/>override, run, probe, report"]
  H --> N["aidev-net"]
  N --> D["aidev-postgres<br/>Postgres + pgvector"]
  N --> V["aidev-vector<br/>Qdrant, memory, MCP"]
  V --> O["host Ollama<br/>embeddings"]
  K --> P["projects-dev-notes/<project>/<story>/"]
```

Read the diagram left to right: a repository is wired once, agents load the kit, and the app joins one shared network
where the data and vector stacks run. Notes for each story land in `projects-dev-notes/`.

## Install dependencies

The toolkit needs only a few host tools; everything else runs in Docker.

| Dependency | Minimum | Why |
|---|---|---|
| Docker Engine | Compose 2.24 or newer | builds and runs the application, the data stack and the vector stack |
| `git` | any | repositories, commits, the default branch |
| `bash` | any | the installer and runtime scripts |
| `curl` | any | health checks, HTTP probes |
| `jq` | any | JSON output (`--json`) and the registry |
| `python3` | 3.10 or newer | the `ai-dev` CLI and the guard hooks |
| Ollama | `nomic-embed-text:v1.5` | the vector stack embeddings (host port 11434) |

The CLI renders configuration for Copilot, Kilo Code, OpenCode, Antigravity, Cursor and Claude Code. All builds, tests and API
calls run inside containers — never with host tooling.

### Debian / Ubuntu

```bash
sudo apt-get update && sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io docker-compose-plugin \
  git bash curl jq python3
```

### macOS (Homebrew)

```bash
brew install --cask docker
brew install git curl jq python3
```

Then start Docker Desktop, pull the embedding model once:

```bash
ollama pull nomic-embed-text:v1.5
```

## Wire a repository in 5 commands

The commands below wire a sample project that ships with the toolkit. Replace `/path/to/ai-dev` with the folder you cloned this into; for your own
project, skip the first line and `cd` into your repository instead. The rendered tool configuration is meant to be committed; the
machine-specific files stay excluded.

<!-- walkthrough:start -->
```bash
cp -r /path/to/ai-dev/examples/python-api ~/projects/python-api && cd ~/projects/python-api && git init -q -b main && git add . && git commit -qm "initial import"
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot
/path/to/ai-dev/dev-tools/core/bin/install.sh
/path/to/ai-dev/dev-tools/data/bin/up.sh && ./ai-dev/dev-tools/core/bin/run.sh up --build
curl -s "http://127.0.0.1:$(awk -F'\t' '$1=="python-api" {print $3}' /path/to/ai-dev/registry/ports.tsv)/db"
```
<!-- walkthrough:end -->

1. Copies the sample out of the toolkit (`ai-dev init` and `install.sh` work on the git repository you stand in) and makes its first commit.
2. **Installs** it: `ai-dev init` runs the wizard that renders the configuration of the chosen tools (`--tools copilot` here; the other five are `kilo`,
   `opencode`, `antigravity`, `cursor`, `claude`), copies the `ai-dev/` runtime it needs, and writes `ai-dev/install.lock.json`.
3. **Wires** the runtime: `install.sh` creates the notes folder, picks the profile and language, chooses host ports, writes the compose override and
   points `dgit.sh` at the copy inside the project.
4. Starts the **shared Postgres + pgvector** (once per machine; creates the network `aidev-net`) and then the **application** on that
   network: creates its database, builds the image, publishes its registry port.
5. Calls it: the answer is its database name and a pgvector value, proving it reached `aidev-postgres` by name.

### The `ai-dev` command

Entry point: `dev-tools/core/bin/ai-dev` (a 6-line bash shim that runs `python3 -m aidev_installer`). Run it from inside the repository you want to wire.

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

### Typical flow for an existing repository

```bash
cd ~/projects/your-repo
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot,kilo,claude
/path/to/ai-dev/dev-tools/core/bin/install.sh
/path/to/ai-dev/dev-tools/data/bin/up.sh
/path/to/ai-dev/dev-tools/core/bin/run.sh up --build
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

Every suite works on a copy under `tmp/` with throwaway names (prefix `spk*`) and removes what it created.
