# Commit messages

## Format

Conventional Commits, for commits **and** pull request titles. Types: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `ci`, `build`, `revert`. Tools that compute a version from commit types (release tooling) treat an unknown type as a patch, so choose the type honestly. Pull requests are usually squash-merged by people: the pull request title becomes the commit on the default branch.

```text
<type>(<scope>): <TICKET> <imperative summary, at most 72 characters in total>

<why, in 1-3 short lines>

- <what changed, one bullet per logical change>

Proof: <the tests or gate that show it works, e.g. "order.service.spec: 3 new cases; ub.sh gate pass">
Refs: <TICKET>
BREAKING CHANGE: <only when a contract breaks>
```

Example subject: `feat(orders): PROJ-123 add draft status and launch mode`. The `guards` hook rejects a subject that does not match this shape or is longer than 72 characters, and one that names the toolkit or story notes.

Every body says **why, what changed and how it was proved** (skill `aidev-ub-mode`, *commit*). Commits are small and ordered: one verifiable unit each, never a refactoring mixed with a behaviour change.

## Choosing the type

```mermaid
flowchart TD
  C[Staged change] --> B{Breaks a contract?}
  B -- yes --> BR["type! plus BREAKING CHANGE footer, ask the developer first"]
  B -- no --> N{New behavior for a user or service?}
  N -- yes --> FE[feat]
  N -- no --> X{Fixes wrong behavior?}
  X -- yes --> FI[fix]
  X -- no --> Y{Only tests, docs, CI or build?}
  Y -- tests --> TE[test]
  Y -- docs --> DO[docs]
  Y -- CI --> CI[ci]
  Y -- build or deps --> BU[build]
  Y -- no --> R{Restructure without behavior change?}
  R -- yes --> RE[refactor]
  R -- no --> CH[chore]
```

## How to commit

1. One logical change per commit.
2. `git status`, then stage by name: `git add <file> ...`.
3. Lint, typecheck, format check and tests inside the container (skill `aidev-local-env`).
4. `git commit -m "<subject>" -m "<body>"` (through `dgit.sh` when the project requires it).
5. Record the hash in the log.
6. Wrong message or forgotten file in an unpushed commit: `git commit --amend`. If it was pushed, rewriting needs the push approval flow.
