---
name: aidev-git-workflow
description: How to commit, write commit messages, rebase a story branch onto the default branch, push, and open a pull request with a good description, and how to ask the developer for each remote action. Use for any commit, commit message, rebase, "update my branch", push, pull request creation or description, conflicts, or branch naming. Merging is never done by the agent.
---

# Git workflow

How-to only. Whether an action is allowed is a rule: **commits are allowed; pushes, pull request creation or edits and any other change visible to others need the developer's explicit "yes"; merging is never done by the agent; automated assistant reviews are never requested by an agent.**

```mermaid
flowchart LR
  B[type/TICKET branch] --> C[commit] --> R[rebase onto origin/default]
  R --> P{Developer says yes?}
  P -- no --> W[wait]
  P -- yes --> U[push, force-with-lease if already pushed] --> PR[open or update the pull request]
  PR --> H[A person reviews and merges]
```

## Branches

`feat/<TICKET>`, `fix/<TICKET>`, `chore/<TICKET>` (example `feat/PROJ-123`): prefix = change type, name = ticket id, no description suffix. Branch from the default branch and keep the branch current by rebasing. The default branch is `AIDEV_DEFAULT_BRANCH` in `ai-dev/projects-dev-notes/<project>/local-dev/project.env` (detected from `origin/HEAD` by `install.sh`).

## Procedures

| Task | Read |
| --- | --- |
| Write a commit message, choose its type, commit safely | [commit messages](references/commit-messages.md) |
| Write a pull request title and description | [pull request description](references/pr-description.md) |
| Bring the branch up to date with the default branch | [rebase](references/rebase.md) |
| Ask for a push or pull request | [remote actions](references/remote-actions.md) |

## Always

- Run git through `./dgit.sh` when that file exists in the repository root (the `compose-app` profile: the repository's git hooks need the toolchain that lives in its container); plain `git` otherwise. A project can also force this with `require-dgit yes` in `ai-dev/config/guards.local.conf`.
- Stage files by name; never `git add -A` or `git add .`.
- Run lint, typecheck, format check and tests in the container before committing; a failing check blocks the commit.
- Never put `ai-dev/` paths, story-note links, secrets, or internal hostnames in commit messages or pull request text. Ticket ids are fine.
- Never `git merge`, `git pull` without `--rebase`, plain `--force`, push to a protected branch, or `gh pr merge`.
- Log each commit hash in the story log.
