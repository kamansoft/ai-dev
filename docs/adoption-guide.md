# Adoption guide

For someone who has never seen ai-dev. It takes you from "I have a repository" to "agents plan, implement and verify a story in it, and
every step is on paper". Terms you do not know are in the [glossary](glossary.md). For how ai-dev operationalizes the Anthropic AI Fluency 4D Framework, see [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md).

## 1. What you get, and what it will not do

```mermaid
flowchart TD
  A["Your repository"] -->|"ai-dev init<br/>renders config + copies runtime + wires compose-app"| B["ai-dev toolkit<br/>one strategy per AI tool"]
  B --> C["Agent kit<br/>planner, implementer, verifier,<br/>skills, standards, guards"]
  B --> D["Harness<br/>run, probe, dgit, report"]
  B --> E["Shared stacks<br/>Postgres + pgvector, vector index"]
  B --> F["projects-dev-notes/your-project/<br/>stories: context, plans, logs, reports"]
```

The `ai-dev` CLI renders **the configuration files each AI tool already reads** (agents, skills, rules, MCP servers, hooks) in your
repository, so they travel with the code and every teammate gets the same kit. The runtime it needs is copied into `ai-dev/` inside the
repository. The only files that are always excluded are the machine state: `ai-dev/backups/`, `ai-dev/local-dev/` and
`ai-dev/config/ai-dev.local.env` (a managed region of `.gitignore`). If you prefer the whole installed set to stay out of git, run
`ai-dev init --gitignore=local` (your `.git/info/exclude`) or `--gitignore=shared` (a managed region of `.gitignore`).

The CLI never edits a file it does not own, never touches your `.env`, and refuses a repository that another toolkit already wired.

## 2. Install the host dependencies

The `ai-dev` CLI wizard works without Docker, Ollama, or the vector stack. You only need Docker if you want to run applications or
the shared data stack.

### Required (to wire any repository)

These are the only host tools you need to run `ai-dev`:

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

Install `--tools copilot,kilo,claude` on any git repository and you get committed, tool-native configuration plus guard hooks.
The data stack and vector stack are add-ons you enable later with `ai-dev/dev-tools/data/bin/up.sh` and
`ai-dev/dev-tools/vector/bin/up.sh`.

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

## 3. Wire a repository

The `ai-dev` CLI is installed once per machine from npm (`npm install -g @kamansoft/ai-dev`), or run from a checkout via
`dev-tools/core/bin/ai-dev` (toolkit contributors only). For your own project:

```bash
# 1. Install the CLI once (per machine)
npm install -g @kamansoft/ai-dev

# 2. In your own repository, wire the toolkit configuration
cd ~/projects/your-repo
ai-dev init --yes --tools copilot,kilo,claude

# 3. Start the shared Postgres + pgvector stack (once per machine)
ai-dev/dev-tools/data/bin/up.sh

# 4. Build and start the application
./ai-dev/dev-tools/core/bin/run.sh up --build
```

The full quick start with a sample project is in the [README](../README.md#install-from-npm). Toolkit contributors working from a checkout
use `/path/to/ai-dev/dev-tools/core/bin/ai-dev init ...` instead.

### The `ai-dev` command

Entry point: `ai-dev` (installed globally from npm), or `dev-tools/core/bin/ai-dev` (the bash shim when running from a checkout). Run it
from inside the repository you want to wire.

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
| `--gitignore[=local\|shared]` | exclude installed files from git (local = `.git/info/exclude`, shared = `.gitignore`); default is now local exclusion |
| `--allow-track PATH` | remove a specific installed artifact path or folder prefix from the git-exclude block; repeatable; stored in the lock and re-applied on `update` |
| `--untrack PATH` | remove an installed artifact from git (`git rm --cached`) and add it to the git-exclude block; repeatable; requires confirmation unless `--yes` |
| `--untrack-all` | untrack all ai-dev-installed files from git at once, then exclude them all |
| `--track-notes {yes,no}` | mark/unmark the story-notes folder for git tracking (default: tracked; excluded via `.git/info/exclude` when no) |
| `--track-ai-dev {yes,no}` | mark/unmark the rest of `ai-dev/` for git tracking (default: tracked; excluded via `.git/info/exclude` when no) |
| `--yes` | accept confirmations; run non-interactively |
| `--dry-run` | show changes without writing |
| `--json` | emit machine-readable JSON |
| `--force` | replace unowned files |
| `--theirs` | prefer toolkit content on conflict |
| `--rewrite-jsonc` | allow JSONC comments to be discarded during rewrite |

Exit codes: `0` ok · `1` drift/conflict · `2` refused or bad usage.

`ai-dev init` asks (or takes `--yes`) which tools to install: `copilot`, `kilo`, `opencode`, `antigravity`, `cursor`, `claude`. The
[installer tools matrix](installer-tools.md) says what each one receives and what it cannot do. The wizard prints what it detected: the
**profile** (what kind of repository) and the **language** (which standards pack). Override a wrong guess with `--profile` / `--language`.

| It created | Where it lives | Why |
| --- | --- | --- |
| `.github/agents/`, `.github/skills/`, `.mcp.json` (Copilot), `.kilo/`, `opencode.json` (OpenCode), `.cursor/`, `.claude/` | in the repository | the configuration each tool reads; commit it |
| `AGENTS.md` (managed rules region) | in the repository | the rules every agent follows, in the format the tools expect |
| `ai-dev/` (runtime copy, `install.lock.json`, `VERSION`) | in the repository | the scripts the repository runs, and the lock that says what is installed |
| `ai-dev/backups/`, `ai-dev/local-dev/`, `ai-dev/config/ai-dev.local.env` | `.gitignore` (managed region) | machine state: backups, knobs and secrets |
| `docker-compose.override.yaml`, `docker-compose.override.ub.yaml`, `dgit.sh` | in the repository (or excluded with `--gitignore`) | joins the shared network, publishes your registry ports, points the database variables at the shared Postgres |
| `projects-dev-notes/<project>/` | the toolkit's notes folder | the notes of every story, and the tool's own `local-dev/` state |

## 4. Start the shared stacks (once per machine)

| Stack | Start | Gives you |
| --- | --- | --- |
| data | `ai-dev/dev-tools/data/bin/up.sh [--with redis,dynamodb]` | Postgres 17 + pgvector at `aidev-postgres:5432` for every project (one database each) |
| vector | `ai-dev/dev-tools/vector/bin/up.sh` | a Qdrant code index, memory and wiki, as MCP tools for your editor |

The first vector start builds an image (several minutes). It needs Ollama with `nomic-embed-text:v1.5`. Index a project with
`ai-dev/dev-tools/vector/bin/reindex.sh`; `status.sh` tells you whether the index is `fresh` or `stale`. Details: [data](../dev-tools/data/README.md),
[vector](../dev-tools/vector/README.md).

**Register the MCP tools once, yourself** (agents are blocked from doing it, because that file can hold other tools' credentials):

```bash
ai-dev/dev-tools/vector/bin/mcp-register.sh --check
ai-dev/dev-tools/vector/bin/mcp-register.sh --apply
```

Then restart the editor's MCP servers. Without them the agents fall back to built-in search; that works, just less sharply.

## 5. Work a story

A **story** is one ticket's worth of work, with a folder `projects-dev-notes/<project>/<STORY-ID>/`. The roles never overlap, and the
hooks enforce the limits, not the good manners of the agent.

```mermaid
sequenceDiagram
  participant Dev as Developer
  participant Pl as aidev-planner
  participant Im as aidev-implementer
  participant Ve as aidev-verifier
  Dev->>Pl: STORY-ID to plan
  Pl->>Pl: research, then write CONTEXT.md and plans/01-... (notes folder only)
  Pl->>Dev: plan and "approve?"
  Dev->>Dev: approve.sh (opens a timed edit window)
  Dev->>Im: implement phase 1
  Im->>Im: code in Docker, one log per action, commit by file name
  Im->>Ve: hand off
  Ve->>Ve: lint, typecheck, tests, standards review, request validation
  Ve->>Dev: report and "ready for review?"
  Dev->>Dev: push and open the pull request yourself, or say yes and the agent does
```

1. **Restart the editor chat** after installing, so it re-reads the agents. Pick `aidev-planner`, give it the story id.
2. Read the plan it writes. Say what to change, or approve. The planner can only write inside its notes folder (a hook, not a promise).
3. After you approve, open the edit window: `ai-dev/dev-tools/core/hooks/approve.sh` (240 minutes by default; `approve.sh --revoke` closes it).
   Until then every source edit asks you.
4. Pick `aidev-implementer` for one phase at a time; it asks before each. Then `aidev-verifier`.
5. Pushes, pull requests and merges are yours: the agents ask before the first two and never do the third.

**ub-mode and the quality gates.** Every code change follows the method of skill `aidev-ub-mode`: failing test first, behaviour tests,
small commits that say how they were proved. For TypeScript, NestJS and Python the implementer and the verifier also run the gates on the
functions the story changed:

```bash
ai-dev/dev-tools/workbench/bin/ub.sh init --uml          # once per machine: fills the tools volume (about 2-3 minutes)
ai-dev/dev-tools/workbench/bin/ub.sh gate --story <STORY-ID>
```

crapper and mutator run the project's tests inside the project's own application image (the git-excluded
`docker-compose.override.ub.yaml`); dryer and the architecture diagrams run in the shared workbench. Nothing is installed on the host.
Details: [the workbench README](../dev-tools/workbench/README.md).

What the guards stop (and why) is in [`config/guards.conf`](../config/guards.conf) and the [glossary](glossary.md#guards). Add your own protected files,
secret paths, protected branches and host-tool exceptions to `ai-dev/config/guards.local.conf` (git-excluded).

### 5.1 Working on the ai-dev toolkit itself

If you are developing **on the ai-dev toolkit** (this repository), the workflow is similar but with these differences:

- **AGENTS.md**: Use the root `AGENTS.md`, which is for toolkit development. A wired repository gets its rules from the managed `rules` region the installer renders into `AGENTS.md`.
- **Story notes**: Stories live in `projects-dev-notes/ai-dev/<STORY-ID>/` (not `<project>/`)
- **Scope**: You may modify `agent-kit/`, `dev-tools/`, `docs/`, `config/`, `examples/`, `tests/`, `registry/`, root files
- **Verification**: Run toolkit test suites `tests/phase1-verify.sh` through `tests/phase8-installer.sh` in Docker
- **No dgit.sh**: The toolkit root doesn't have `dgit.sh` (only wired projects do)
- **No compose-app**: Toolkit tests spin up throwaway stacks, not a persistent application

See `AGENTS.md` (root) for the complete toolkit development workflow.

## 6. Keep it healthy

| You want to | Do |
| --- | --- |
| see whether the installation drifted | `ai-dev verify` |
| see what would change | `ai-dev plan` (read-only; add `--json` for the machine-readable form) |
| re-render after a toolkit update | `ai-dev update` (backs up what it overwrites into `ai-dev/backups/`) |
| repair drift | `ai-dev update --force` (theirs) or `ai-dev update` after resolving the conflict yourself |
| change a name, a port or a path for one machine | copy the line from `config/ai-dev.env` into `config/ai-dev.local.env` (git-excluded); an exported variable beats both |
| see what runs and on which port | `ai-dev/dev-tools/core/bin/run.sh status`, `ai-dev/dev-tools/data/bin/status.sh`, `ai-dev/dev-tools/vector/bin/status.sh` |
| call the app from a container | `ai-dev/dev-tools/core/bin/probe.sh curl http://localhost:<port>/health` |
| move the toolkit folder | move it, then run `ai-dev update` in each wired repository (and `mcp-register.sh --apply`) |
| check the machine | `ai-dev doctor` |
| support another language | [add a standards pack](add-a-standards-pack.md) |

## 7. Remove ai-dev from a repository

```bash
/path/to/ai-dev/dev-tools/core/bin/ai-dev uninstall --yes
```

The uninstaller removes the files it installed, the managed regions it wrote (`.gitignore`, `.git/info/exclude`) and the runtime copy. It
keeps your story notes (they live in the toolkit's notes folder) and it never touches a file it does not own. Two things stay by hand:

1. `docker-compose.override.yaml` and `docker-compose.override.ub.yaml`: they may hold your own settings, so the uninstaller reports them
   and leaves them. Delete them when you want them gone.
2. `docker compose down` the project, and optionally drop its database (`ai-dev/dev-tools/data/bin/reset.sh <db> --yes`). The toolkit's own
   notes folder for the project (`projects-dev-notes/<project>/`) stays as well, if you want to keep the history.

## 8. When something is wrong

| Symptom | Likely cause and fix |
| --- | --- |
| `ai-dev init` exits 2 | the repository is already wired to another toolkit, or its folder name looks like a backup (`--force` if you mean it) |
| `ai-dev verify` exits 1 | drift: read what it names, then run `ai-dev update` |
| `ai-dev update` reports a conflict | the file changed on both sides: resolve it, or `ai-dev update --force` (theirs) |
| `ai-dev doctor` says a tool is missing | the tool is not installed on this machine; the configuration is still rendered for your teammates |
| `run.sh up` says the data stack is not running | `ai-dev/dev-tools/data/bin/up.sh` first, then `run.sh up` again |
| the application cannot reach the database | `run.sh doctor`; the application must be on `aidev-net` and use the `PGHOST` the override sets |
| `reindex.sh` refuses the folder | the vector container cannot read it: run `vector/bin/up.sh` from that repository, or set `AIDEV_WORKSPACE_ROOTS` |
| code search returns nothing | the index is `never` or `stale` (`vector/bin/status.sh`), or Ollama is not reachable from the container |
| an agent action is blocked | read the guard id in the message ([glossary](glossary.md#guards)); a block is final, the agent must tell you what it needed |
| `docker compose config` is blocked | it prints the database password; use `docker compose config --quiet` |
| the agents are not there after installing | restart the editor chat; agent files are read when a chat starts |
