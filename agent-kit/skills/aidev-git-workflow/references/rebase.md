# Rebasing onto the default branch

Keep a story branch current by rebasing. The base is the repository's **default branch** (`AIDEV_DEFAULT_BRANCH` in the project's `project.env`, else `git symbolic-ref refs/remotes/origin/HEAD`). Below, `<base>` = that name. Merging the base into the story branch is not used.

```mermaid
flowchart TD
  P0[status clean?] -- no --> P0a[commit or ask, never stash silently]
  P0 -- yes --> F[fetch origin]
  F --> R[rebase onto origin/base]
  R --> K{Conflicts?}
  K -- no --> V[review, run checks]
  K -- yes --> T{Whose code?}
  T -- unrelated to the story --> TB[take base]
  T -- story-owned --> TS[story wins]
  T -- ambiguous --> ASK[stop and ask]
  TB --> C[continue]
  TS --> C
  C --> K
  V --> L[log the rebase with old and new hashes]
  L --> G{Branch already pushed?}
  G -- no --> DONE[done]
  G -- yes --> FP["ask, then push with --force-with-lease"]
```

## Commands (prefix with `ai-dev/dev-tools/core/bin/dgit.sh` instead of `git` when the project requires it)

```bash
git status                                            # clean? otherwise commit or ask
git fetch origin
git rev-list --left-right --count origin/<base>...HEAD   # behind / ahead
git rebase origin/<base>
# on conflict: edit, then
git add <resolved-file>
git rebase --continue                                 # or: git rebase --abort
git log --oneline -5
```

## Conflict rules

- Unrelated to the story: take the base version.
- In story-owned code: the story wins.
- Ambiguous: stop and ask the developer; do not guess.

After resolving, review the resolved files, rebuild and run the checks to confirm nothing broke (skill `aidev-local-env`), then log: old and new hashes, conflicting files, decisions.

## Pushing a rebased branch

A rebase of a pushed branch rewrites history, so the push is a force push: ask first (see remote actions). Use `--force-with-lease`, never plain `--force`. For a branch not yet pushed the only push is the first normal one, which also asks.

## Stacked branches

If the branch is based on another story branch, rebase onto that branch first, then onto `<base>` once it merges; ask when the parent is not clear.
