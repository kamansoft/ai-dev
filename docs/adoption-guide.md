# Adoption guide

For someone who has never seen ai-dev. It takes you from "I have a repository" to "agents plan, implement and verify a story in it, and
every step is on paper". Terms you do not know are in the [glossary](glossary.md). For how ai-dev operationalizes the Anthropic AI Fluency 4D Framework, see [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md).

## 1. What you get, and what it will not do

```mermaid
flowchart TD
  A["Your repository<br/>(untouched, tracked files)"] -. "symlink ai-dev,<br/>git-excluded files" .-> B["ai-dev toolkit"]
  B --> C["Agent kit<br/>planner, implementer, verifier,<br/>skills, standards, guards"]
  B --> D["Harness<br/>run, probe, dgit, report"]
  B --> E["Shared stacks<br/>Postgres + pgvector, vector index"]
  B --> F["projects-dev-notes/your-project/<br/>stories: context, plans, logs, reports"]
```

The dotted line is the point: the installer adds only a symlink and files that git ignores through `.git/info/exclude` (not `.gitignore`, which is
tracked). It never edits a tracked file, never touches your `.env`, and refuses a repository that another toolkit already wired.

## 2. Wire a repository

The five commands are in the [README](../README.md#wire-a-repository-in-5-commands). For your own project:

```bash
cd ~/projects/your-repo
/path/to/ai-dev/dev-tools/core/bin/install.sh          # wire it (safe to repeat)
/path/to/ai-dev/dev-tools/core/bin/install.sh --check  # read-only; exit 1 when something drifted
```

The installer prints what it found: the **profile** (what kind of repository) and the **language** (which standards pack). Override a wrong
guess with `--profile` / `--language`; the choice is stored in `ai-dev/projects-dev-notes/<project>/local-dev/project.env` and kept.

| It created | Where it hides | Why |
| --- | --- | --- |
| `ai-dev` (symlink to the toolkit) | `.git/info/exclude` | every path below goes through it, so the toolkit can live anywhere |
| `.github/skills/aidev-*`, `agents/`, `instructions/`, `hooks/` (symlinks) | `.git/info/exclude` | the agent kit, chosen by profile and language |
| `docker-compose.override.yaml` (compose projects) | `.git/info/exclude` | joins the shared network, publishes your registry ports, points the database variables at the shared Postgres |
| `docker-compose.override.ub.yaml` (languages with quality gates) | `.git/info/exclude` | the `ub` service: your application image with the repository and the workbench tools mounted, used only by `ub.sh` (§4) |
| `dgit.sh` (compose projects) | `.git/info/exclude` | runs git inside the application container so your repository's git hooks have their toolchain |
| `ai-dev/projects-dev-notes/<project>/` | outside your repository | the notes of every story, and the tool's own `local-dev/` state |

## 3. Start the shared stacks (once per machine)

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

## 4. Work a story

A **story** is one ticket's worth of work, with a folder `ai-dev/projects-dev-notes/<project>/<STORY-ID>/`. The roles never overlap, and the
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

1. **Restart the editor chat** after wiring, so it re-reads the agents. Pick `aidev-planner`, give it the story id.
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
`docker-compose.override.ub.yaml`); dryer and the architecture diagrams run in the shared workbench. Nothing is installed on the host and
nothing tracked changes. Details: [the workbench README](../dev-tools/workbench/README.md).

What the guards stop (and why) is in [`config/guards.conf`](../config/guards.conf) and the [glossary](glossary.md#guards). Add your own protected files,
secret paths, protected branches and host-tool exceptions to `config/guards.local.conf` (git-ignored).

### 4.1 Working on the ai-dev toolkit itself

If you are developing **on the ai-dev toolkit** (this repository), the workflow is similar but with these differences:

- **AGENTS.md**: Use the root `AGENTS.md` (not `agent-kit/AGENTS.md`), which is for toolkit development
- **Story notes**: Stories live in `projects-dev-notes/ai-dev/<STORY-ID>/` (not `<project>/`)
- **Scope**: You may modify `agent-kit/`, `dev-tools/`, `docs/`, `config/`, `examples/`, `tests/`, `registry/`, root files
- **Verification**: Run toolkit test suites `tests/phase1-verify.sh` through `tests/phase7-quality.sh` in Docker
- **No dgit.sh**: The toolkit root doesn't have `dgit.sh` (only wired projects do)
- **No compose-app**: Toolkit tests spin up throwaway stacks, not a persistent application

See `AGENTS.md` (root) for the complete toolkit development workflow.

## 5. Keep it healthy

| You want to | Do |
| --- | --- |
| see whether the wiring drifted | `ai-dev/dev-tools/core/bin/install.sh --check` |
| repair drift | `install.sh` (and `install.sh --refresh` to rewrite the managed parts of the compose override) |
| change a name, a port or a path for one machine | copy the line from `config/ai-dev.env` into `config/ai-dev.local.env` (git-ignored); an exported variable beats both |
| see what runs and on which port | `ai-dev/dev-tools/core/bin/run.sh status`, `ai-dev/dev-tools/data/bin/status.sh`, `ai-dev/dev-tools/vector/bin/status.sh` |
| call the app from a container | `ai-dev/dev-tools/core/bin/probe.sh curl http://localhost:<port>/health` |
| move the toolkit folder | move it, then run `install.sh` in each wired repository (and `mcp-register.sh --apply`) |
| support another language | [add a standards pack](add-a-standards-pack.md) |

## 6. Remove ai-dev from a repository

There is no uninstaller on purpose: everything it created is listed above and none of it is tracked. To remove it:

1. `docker compose down` the project, then delete the `ai-dev` link, `dgit.sh`, `docker-compose.override.yaml`, `docker-compose.override.ub.yaml` (when present) and the `aidev-*` links under `.github/`.
2. Delete the block between `# >>> ai-dev managed` and `# <<< ai-dev managed` in `.git/info/exclude`.
3. Optional: keep or delete `ai-dev/projects-dev-notes/<project>/` (your stories; the toolkit never deletes them) and the project's database
   (`ai-dev/dev-tools/data/bin/reset.sh <db> --yes`).

## 7. When something is wrong

| Symptom | Likely cause and fix |
| --- | --- |
| `install.sh` exits 2 | the repository is already wired to another toolkit, or its folder name looks like a backup (`--force` if you mean it) |
| `install.sh --check` exits 1 | drift: read what it names, then run `install.sh` |
| `run.sh up` says the data stack is not running | `ai-dev/dev-tools/data/bin/up.sh` first, then `run.sh up` again |
| the application cannot reach the database | `run.sh doctor`; the application must be on `aidev-net` and use the `PGHOST` the override sets |
| `reindex.sh` refuses the folder | the vector container cannot read it: run `vector/bin/up.sh` from that repository, or set `AIDEV_WORKSPACE_ROOTS` |
| code search returns nothing | the index is `never` or `stale` (`vector/bin/status.sh`), or Ollama is not reachable from the container |
| an agent action is blocked | read the guard id in the message ([glossary](glossary.md#guards)); a block is final, the agent must tell you what it needed |
| `docker compose config` is blocked | it prints the database password; use `docker compose config --quiet` |
| the agents are not there after wiring | restart the editor chat; agent files are read when a chat starts |
