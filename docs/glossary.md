# Glossary

Alphabetical. Each entry says what the thing is, why it exists, and where to look.

| Term | Meaning |
| --- | --- |
| **Agent** | A role an AI assistant plays, with its own tools and limits: `aidev-planner`, `aidev-implementer`, `aidev-verifier` (`agent-kit/agents/`). |
| **AI Fluency 4D Framework** | Anthropic's framework for human-AI collaboration with four competencies: Delegation, Description, Discernment, Diligence. See [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md) for how ai-dev operationalizes it. |
| **Alias** | The name a project has on the shared network (`aidev-net`), by default its repository folder name. Other projects call it as `http://<alias>:<port>`. |
| **Approval window** | A time-limited permission, opened by the developer with `approve.sh` after approving a plan, during which source edits no longer ask. The agent cannot write it. |
| **Artifact** | One planned output of a strategy: a whole file, a managed region inside a shared file, or a keyed JSON merge. The planner merges compatible artifacts and the executor writes them. |
| **Class A, B, C** | How sensitive a value is. **A**: infrastructure and service secrets (keys, tokens, `.env` secrets, generated passwords): never read, printed or copied by an agent. **B**: test-user credentials: readable for development requests, never put in anything that leaves the machine. **C**: metadata (names, ports): free. |
| **Compose override** | `docker-compose.override.yaml`, written by the installer, git-excluded. Docker merges it over the tracked compose file to join the shared network, publish registry ports and set the database variables. |
| **Context (`CONTEXT.md`)** | The one primer of a story: summary, players, glossary, workflow, diagrams, references. Everything else links to it. |
| **CRAP score** | Change Risk Anti-Patterns: `CC² × (1 − coverage)³ + CC` per function, where CC is the number of decision paths. A complex, untested function scores high. The quality gate wants < 10 for every function a story changes; computed by crapper through `ub.sh crap`. |
| **dgit.sh** | Runs git inside the application container so the repository's git hooks have the toolchain they need. |
| **dryer** | Finds functions with the same structure once names and literals are ignored, scored 0 to 1. The quality gate wants no pair ≥ 0.8 that touches a changed function (`ub.sh dry`). |
| **dev-mode toolkit root** | The folder of a checked-out copy of the ai-dev toolkit. The `dev-tools/core/bin/ai-dev` bash shim resolves it from its own location (`${BASH_SOURCE[0]}`) and runs `python3 -m aidev_installer` from it. Used by toolkit contributors; no npm install or vendor snapshot involved. |
| **distribution root** | The folder `distroot.py` resolves at runtime so the CLI finds its Python package, templates, VERSION and vendored files. It is `AIDEV_TOOLKIT_ROOT` when set, else an `importlib.resources` data root (deferred to the pip release), else a sibling-layout fallback that serves both a dev checkout and an npm vendor snapshot. |
| **Freshness** | Whether a project's code index is older than the files it indexed: `fresh`, `stale` (N files changed), `never`, `unknown`. |
| **Guard dialect** | The input and output shape one tool's hook protocol uses. The policy (G1 to G9) is shared; the dialect is `claude`, `copilot`, `cursor`, `antigravity` or `plugin-json`. |
| **Guards** | Hooks that decide allow, ask or deny for every tool call of an agent (see below). Configured by `config/guards.conf`. |
| **Hook** | A small program the editor runs before a tool call. It reads the call, prints a decision, and runs nothing of your project. |
| **Instruction** | A short file of rules attached to one file type (`**/*.py`), loaded when an agent touches such a file. |
| **Kit (agent kit)** | Skills, instructions, agents and hooks, linked into a repository by the installer (`agent-kit/`). |
| **Language** | `nestjs-typescript`, `typescript`, `python`, `php` or `none`; decides the standards pack and the folder the vector stack indexes. |
| **Lock file** | `ai-dev/install.lock.json` in the wired project: the selected tools and components plus the hash and owners of every installed artifact. It makes `update` a three-way decision and `uninstall` exact. |
| **MCP** | Model Context Protocol: how an editor's agent calls tools such as code search and memory. The vector stack provides three MCP servers. |
| **Mutation testing (mutator)** | Changes one operator at a time (a mutant, e.g. `<` to `<=`) and runs the tests. *Killed*: a test failed (good). *Survived*: no assertion noticed. *Uncovered*: no test reaches the line. The gate wants 0 survived and 0 uncovered in changed functions (`ub.sh mutate`). |
| **npm launcher** | `bin/ai-dev.js` inside the `@kamansoft/ai-dev` npm package. Spawns host `python3` with `PYTHONPATH` pointing at `vendor/aidev_installer` so a globally installed package can run the Python CLI without a checkout. |
| **Notes folder** | `projects-dev-notes/<project>/`: where stories, logs and reports of a project live. Git-ignored in the toolkit; read-only for other projects' agents. For toolkit development, the notes folder is `projects-dev-notes/ai-dev/`. |
| **Planner hard limit** | The planner may read freely but write only inside its project's notes folder, enforced by a hook. |
| **Probe** | A throwaway container with `curl`, `jq` and `python3` that joins the application's network namespace, so calls and JSON handling happen in Docker. |
| **Profile** | What kind of repository this is: `compose-app`, `terraform`, `library`, `node`, `python`, `php`, `plain`. Decides what the installer sets up. |
| **Quality gates** | crapper, dryer and mutator applied to the functions a story changed, by `dev-tools/workbench/bin/ub.sh gate`; the report goes into the story's `logs/`. TypeScript, NestJS and Python. Skill `aidev-quality-gates`. |
| **Registry (`ports.tsv`)** | The per-machine list of host ports given to each project, so two projects never fight over a port. |
| **Report library** | `dev-tools/core/report/`: turns a story's cases and criteria into an acceptance report with players, diagrams, results and full transcripts. |
| **Runtime folder** | The `ai-dev/` folder of a wired project: the copied runtime scripts, the vendored guard hooks, the project-owned guard policy and the lock file. It is a real folder, not a symlink, and it works without the toolkit checkout. |
| **Shared network (`aidev-net`)** | The Docker network every wired project and the shared stacks join, so they reach each other by name. |
| **Skill** | A folder of instructions for one kind of task, loaded when the task matches its description (`agent-kit/skills/`). |
| **Standards pack** | A digest of public coding standards for one language, with its sources, versions seen and enforcement commands (inside `aidev-coding-standards`). |
| **Story** | One ticket's (or named task's) worth of work, with its own folder of context, plans, logs, scripts and reports. |
| **Strategy** | The Python class that maps the canonical kit to one tool's native files (`dev-tools/installer/aidev_installer/strategies/`). A new tool is one strategy, one template folder and one golden test; the core never changes. |
| **ub-mode** | The method every code change follows: make it work (failing test first), make it right (behaviour tests, the quality gates, refactoring), practice (log, small commits that say how they were proved). Adapted from Robert C. Martin's ub-mode. Code unrelated to the task is never touched. Skill `aidev-ub-mode`. |
| **ub service** | A service in the git-excluded `docker-compose.override.ub.yaml`: the project's own application image (extended, never rebuilt) with the workbench tools mounted read-only. crapper and mutator run the project's tests there. |
| **uml-viewer** | Generates a description of the modules and their dependencies from the source; `ub.sh uml render` turns it into a Mermaid diagram with dependency-rule violations in red. Skill `aidev-architecture-diagrams`. |
| **Vector stack** | One container with Qdrant (code index) and three MCP servers: code search, general Qdrant, and a memory and wiki per project. |
| **vendor snapshot** | The `vendor/` directory built by `scripts/prepare-vendor.js` inside the npm package. Contains `aidev_installer/`, `agent-kit/`, `dev-tools/`, `config/` and `VERSION` — everything the CLI needs to render tool-native configuration inside a project. Nothing from `.git/` or outside `vendor/` is included. |
| **Workbench** | `aidev-workbench:local`, the ONE small image for every tool the skills run (probe, reports, quality tools, diagrams), plus the volume `aidev-workbench-tools` its heavy tools are installed into on demand. `dev-tools/workbench/`. |
| **Workspace roots** | The host folders the vector container may read, mounted read-only at the same path. Too broad a folder (home, `/`) is refused. |
| **Wizard** | The interactive part of `ai-dev init`: it asks for the tools, the components, the profile, the language, the git policy and the per-tool options, shows the plan, and only writes after the developer confirms. Every answer has a flag, so the same flow runs unattended in CI. |

## Guards

| Id | Decision | What it stops |
| --- | --- | --- |
| G1 | ask | a source edit with no approval window |
| G2 | deny | class A: `.env` files, keys, cloud and SSH config, generated passwords, environment dumps, `docker compose config`, the MCP user config |
| G3 | ask | anything others can see: push, pull request or issue writes, `gh api` writes, MCP tools that write |
| G4 | deny | merging, plain `--force`, pushing to a protected branch, `git pull` without `--rebase` |
| G5 | deny | `git add -A` or `.`, a malformed commit subject, a message naming the toolkit, protected files, human-owned story files |
| G6 | deny | project tooling on the host (package managers, runtimes, test and lint tools): run it in Docker |
| G7 | ask | leaving scope: files listed as `ask`, the shared toolkit, other projects' notes, stopping containers |
| G8 | deny | requesting an automated assistant review |
| G9 | warn | a credential-shaped string in your prompt |
