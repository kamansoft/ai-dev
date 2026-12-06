# ai-dev

A self-contained toolkit for AI-assisted software development on **any** project. It has two layers:

- **Agent kit:** what AI agents *load*. Skills (how to do a task), instructions (short rules by file type), agents (planner,
  implementer, verifier) and guard hooks (what is blocked or needs your yes), plus digests of public coding standards for
  NestJS + TypeScript, Python and PHP.
- **Harness:** what scripts *run*. An installer that wires a repository without changing any tracked file, compose overrides,
  a shared network, a data stack (Postgres + pgvector), a vector stack (code index, embeddings, memory) and a report library.

Every piece of work is a **story** with its own notes folder (context, plans, logs, scripts, reports), so the history of a project
is readable by someone who never saw the ticket.

```mermaid
flowchart LR
  R["your git repo"] -->|"install.sh<br/>(untracked links, excluded files)"| K["agent kit<br/>skills, agents, hooks"]
  R --> H["harness<br/>override, run, probe, report"]
  H --> N["aidev-net"]
  N --> D["aidev-postgres<br/>Postgres + pgvector"]
  N --> V["aidev-vector<br/>Qdrant, memory, MCP"]
  V --> O["host Ollama<br/>embeddings"]
  K --> P["projects-dev-notes/&lt;project&gt;/&lt;story&gt;/"]
```

Read the diagram left to right: a repository is wired once, agents load the kit, and the app joins one shared network
where the data and vector stacks run. Notes for each story land in `projects-dev-notes/`.

## Requirements

Docker Engine with Compose 2.24 or newer, `git`, `bash`, `curl`, `jq`, and `python3` (only for the guard hooks, which read a tool call and
print a decision; they run nothing of your project). The vector stack also needs [Ollama](https://ollama.com) on the host with the embedding
model (`ollama pull nomic-embed-text:v1.5`), listening on all interfaces. The agents are written for VS Code Copilot and the Copilot CLI.

## Wire a repository in 5 commands

The commands below wire a sample project that ships with the toolkit. Replace `/path/to/ai-dev` with the folder you cloned this into; for your own
project, skip the first line and `cd` into your repository instead. Nothing tracked in the repository changes.

<!-- walkthrough:start -->
```bash
cp -r /path/to/ai-dev/examples/python-api ~/projects/python-api && cd ~/projects/python-api && git init -q -b main && git add . && git commit -qm "initial import"
/path/to/ai-dev/dev-tools/core/bin/install.sh
/path/to/ai-dev/dev-tools/data/bin/up.sh
./ai-dev/dev-tools/core/bin/run.sh up --build
curl -s "http://127.0.0.1:$(awk -F'\t' '$1=="python-api" {print $3}' ai-dev/registry/ports.tsv)/db"
```
<!-- walkthrough:end -->

1. Copies the sample out of the toolkit (`install.sh` wires the git repository you stand in) and makes its first commit.
2. **Wires** it: links `ai-dev` to the toolkit, hides every new file in `.git/info/exclude`, creates its notes folder, picks its profile and
   language, chooses host ports, writes a compose override, and links the agent kit items that fit (`git status` stays empty).
3. Starts the **shared Postgres + pgvector** (once per machine; creates the network `aidev-net`).
4. **Starts the application** on that network: creates its database, builds the image, publishes its registry port.
5. Calls it: the answer is its database name and a pgvector value, proving it reached `aidev-postgres` by name.

Next: [the adoption guide](docs/adoption-guide.md) (vector stack, MCP, working a story, moving, removing),
[how it all works together](docs/architecture.md), the
[glossary](docs/glossary.md), and [how to add a standards pack](docs/add-a-standards-pack.md).

## Principles

1. **Plan first.** No code before an approved plan; every action is logged.
2. **Nothing tracked changes.** The installer adds only symlinks and git-excluded files to a repository.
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
| **Diligence** | Self-contained toolkit (own network, ports, data); nothing tracked changes; secrets never read by agents (Class A denied by guard G2); everything runs in Docker; complete audit trails; self-contained reports; human gates for push/PR/merge; protected files never modified. |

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

`ai-dev` can live anywhere. Scripts find their home from their own location, or from `AIDEV_HOME` when it is set. After moving
the folder, run `install.sh` again in each wired repository (and `mcp-register.sh --apply` if you registered the MCP entries).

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

Every suite works on a copy under `tmp/` with throwaway names (prefix `spk*`) and removes what it created.
