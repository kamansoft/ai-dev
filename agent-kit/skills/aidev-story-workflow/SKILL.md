---
name: aidev-story-workflow
description: How to run a story or ticket in a repository wired to ai-dev - session startup checks, research order, writing and getting approval for a plan, handling documentation conflicts, logging every action, and final verification. Use whenever the task mentions a story, ticket, issue id (for example PROJ-123), plan, approval, logs, or "implement / validate / finish" work.
---

# Story workflow

A **story** is one ticket's (or named task's) worth of work. Its notes live in `ai-dev/projects-dev-notes/<project>/<STORY-ID>/`
(`<project>` = the repository folder name). The rules that always apply are in `ai-dev/AGENTS.md`; this skill is the procedure.

```mermaid
flowchart LR
  A[Startup checks] --> B[Research] --> C[Plan] --> D{Developer approves?}
  D -- changes --> C
  D -- yes --> E[Implement and log each action] --> F[Verify] --> G[Final log and report]
  C -. conflict with the docs .-> I[inconsistency file, wait for a decision]
```

## Procedure

1. **Startup (once per session)**: follow [startup](references/startup.md). Stop if the project's documentation is not current.
2. **Research**: follow [research](references/research.md): the vector stack first when it is up (skill `aidev-vector-stack`), never read files "to get oriented".
3. **Plan**: write `plans/<NN>-<slug>.md` from the template in [planning](references/planning.md), explained for a reader with no context (skill `aidev-document-writer`).
4. **Approval gate**: present the plan and wait for an explicit yes. No code, config or tracked-file edit before that. After the developer approves, they run `ai-dev/dev-tools/core/hooks/approve.sh` (a time-limited edit window); until then the guard hook asks on every source edit. You cannot write that marker yourself.
5. **Conflict with the docs?** Do not implement; follow [inconsistencies](references/inconsistencies.md).
6. **Implement** per the approved plan, one phase at a time (ask before each phase of a multi-phase plan). After **every** action write a log: [logs](references/logs.md).
7. **Verify**: follow [verification](references/verification.md). Reports: skill `aidev-acceptance-evidence`.
8. **Git** (commit, rebase, push, pull request): skill `aidev-git-workflow`. Never merge; never push without asking.

## Boundaries (from the golden rules)

- Stay in scope; log out-of-scope findings as observations and leave the code alone.
- Edit only this project's source, its `projects-dev-notes/<project>/`, and paths already in `.gitignore` or `.git/info/exclude`. Ask first for base compose files, CI configuration, Dockerfiles, `docs/`, dependency manifests.
- Everything else under `ai-dev/` is shared: read freely, change only with the developer's explicit confirmation. Other projects' notes folders are the strictest case.
- Never modify files listed as `protected` in `ai-dev/config/guards.conf`, or human-owned `<STORY-ID>.md` / human plans (a plan you drafted is yours to update).
- Never write `ai-dev/` paths or story notes into code comments or commit messages; ticket ids are fine.
- Ask when a requirement is unclear; do not guess.

## Check the setup

`ai-dev/dev-tools/core/bin/install.sh --check` is read-only and exits 1 on drift (missing links, exclude block, knobs). Tell the developer to run `install.sh` (without `--check`) to fix drift.
