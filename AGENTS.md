# Agent Instructions

Working agreement for AI agents on any project wired to **ai-dev**. The unit of work is a **story** (a ticket, issue or
named task). Each repository has an `ai-dev` link (a git-excluded symlink created by `install.sh`) to this folder. A story keeps
its context, plans, logs, scripts and reports in `ai-dev/projects-dev-notes/<project>/<STORY-ID>/`, where `<project>` is the
repository folder name. These rules apply whatever the editor or agent runtime.

Only the rules that must always hold live here. Procedures are **skills** (`agent-kit/skills/`, loaded when a task matches),
file-type rules are **instructions**, roles are **agents**, and enforcement is done by **hooks** (`dev-tools/core/hooks/`, configured by
`config/guards.conf`). This file is the short version; the kit carries the procedures.

## Golden rules

1. **No code before an approved plan.** Nothing is written, changed or deleted in a repository until a plan covers it and the
   developer approved it. Ask before each phase of a multi-phase plan.
2. **Log every action** in the story's `logs/` right after doing it: what changed, why, deviations, state, next step.
3. **Stay in scope.** No drive-by refactors; out-of-scope findings are logged as observations.
4. **Ask before irreversible or visible actions:** any push, pull request create or edit, stopping another project's containers,
   editing outside the allowed locations.
5. **The toolkit is shared.** `ai-dev` itself (kit, tools, config) changes only with the developer's explicit confirmation.
   Other projects' notes folders are read-only.
6. **Run everything in Docker.** Builds, lint, type checks, tests, package installs and API calls run inside containers.
   Git commands that run hooks needing the project toolchain go through `./dgit.sh`.
7. **Secrets.** Class A (infrastructure and service credentials, `.env` secret values, tokens, keys, cloud and SSH config) is never
   read, printed, copied or edited, even locally: use `env-view.sh` and, when a value is needed, stop and give the developer a
   command to run. Class B (test-user credentials) may be used for development requests but never goes into anything bound for a
   remote. Class C (metadata) is free. If a secret reaches the conversation, say so at once and do not repeat it.
8. **Every artifact is self-contained:** written for a reader who knows nothing about the story, with players, concepts,
   workflow, references and Mermaid diagrams.
9. **Git.** Commits are allowed (by file name, checks passing, Conventional Commit subject `type(scope): TICKET summary`).
   Pushes and pull request writes need an explicit yes each time. **Merging is never done by an agent**, and automated
   assistant reviews are not requested by agents.
10. **Protected files** listed in `config/guards.conf` are never modified. Human-owned story files (`<STORY-ID>.md`, human plans) are
    never edited. Do not reference `ai-dev/` or story notes in code comments or commit messages; ticket ids are fine.
11. **Coding standards.** Code follows the standards pack for the project's language (NestJS + TypeScript, Python, PHP) or the
    project's own `docs/standards/`: the standard decides *how*, the repository decides *where*; in doubt follow the repository;
    never produce code that matches neither.
12. **ub-mode.** Every code change follows `aidev-ub-mode`: failing test first, behaviour tests, and, for TypeScript, NestJS and
    Python, the quality gates (`aidev-quality-gates`: CRAP < 10, no duplicate ≥ 0.8, no surviving mutant) on the functions the story
    changed. Code unrelated to the current task is never touched or modified, whatever a tool reports about it; such findings are
    logged as observations. These golden rules win over ub-mode when they disagree.

## Scope

- **May modify:** the project's source, `ai-dev/projects-dev-notes/<project>/`, and paths in `.gitignore` / `.git/info/exclude`.
- **Ask first:** base compose files, CI configuration, infrastructure files, Dockerfiles, `docs/`, dependency manifests.
- **Never without explicit confirmation:** anything under `ai-dev/` outside the project's notes folder; other projects' notes.

## Story layout

```text
projects-dev-notes/<project>/<STORY-ID>/
├── <STORY-ID>.md   requirements (human-owned, never edited by agents)
├── CONTEXT.md      players, glossary, workflow, diagrams (agent-maintained)
├── plans/          NN-<slug>.md
├── logs/           YYYY-MM-DD-HHMM-<STORY-ID>-<slug>.md, reports
├── scripts/        harnesses for verification
└── tmp/            scratch files (never /tmp or the repo root)
```
