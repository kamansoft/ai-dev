# Plan: Rebase current branch onto main

## Goal
Update branch `feat/cli-install` with the latest changes from `main` using `git rebase`, so branch commits are replayed on top of main.

## Current state (read-only context)
- Current branch: `feat/cli-install`, HEAD at `aaf54b4 intial state` (1 commit ahead of initial commit)
- `main` at `9d15b3f`
- Remote: `origin` = `git@github.com:kamansoft/ai-dev.git`, `origin/HEAD -> origin/main`
- Untracked: `dev-tools/core/lib/` (not part of any branch; rebase does not touch untracked files)

## Decisions
1. Sync local `main` first: `git fetch origin` then `git rebase main` (or `git pull --rebase origin main` while on main) so local main matches origin/main.
2. Checkout `feat/cli-install` and run `git rebase main`.
3. If conflicts occur: resolve in working tree, `git add <resolved>`, `git rebase --continue`; repeat until done. `git rebase --abort` to bail out and restore pre-rebase state.
4. Do NOT force-push after rebase unless the user explicitly approves (history is rewritten; push requires separate confirmation per repo rules).

## Risks
- Merge/rebase conflicts between branch commits and main.
- Rewriting branch history requires force-push to update `origin/feat/cli-install` — treat as out of scope without explicit approval.
- Untracked `dev-tools/core/lib/` is unaffected by rebase; confirm it is intentional/gitignored so it doesn't confuse later operations.

## Validation
- `git status` clean (no in-progress rebase, no conflict markers).
- `git log --oneline main..feat/cli-install` shows only this branch's commits; `feat/cli-install` contains main's commits as base.
- Working tree builds/lints unchanged relative to pre-rebase (no source files modified by the rebase itself).

## Open question
- Should the rebased branch be force-pushed to `origin/feat/cli-install`? Requires explicit user confirmation before any push.
