---
name: aidev-git-workflow
description: Commit, write commit messages, rebase onto default branch, push, open pull requests with good descriptions, ask developer for each remote action. Use for commit, commit message, rebase, "update my branch", push, PR creation/description, conflicts, branch naming. Merging never done by agent. Trigger keywords: "commit", "push", "pull request", "rebase", "branch", "git workflow", "commit message", "PR".
---

# Git Workflow

**Rules:** Commits allowed. Pushes, PR creation/edits, and any change visible to others need developer's explicit "yes". Merging never done by agent. Automated assistant reviews never requested by agent.

## Read First

Before any git action:
1. Read `AIDEV_DEFAULT_BRANCH` from `ai-dev/projects-dev-notes/<project>/local-dev/project.env`
2. Check existing branch naming in the repository
3. Read recent commits for message style and structure
4. Run `./dgit.sh status` (or `git status`) to see current state

## Process

### Branch Naming
```
feat/<TICKET> | fix/<TICKET> | chore/<TICKET>
```
Example: `feat/PROJ-123` (prefix = change type, name = ticket id, no description suffix). Branch from default branch; keep current by rebasing.

### Commit
1. Stage files **by name**; never `git add -A` or `git add .`
2. Run lint, typecheck, format check, tests in container; failing check blocks commit
3. Write commit message (see format below)
4. Commit through `./dgit.sh` when it exists (compose-app profile); plain `git` otherwise
5. Log commit hash in story log

### Rebase
1. Rebase onto `origin/<default-branch>` (never `git pull` without `--rebase`)
2. Resolve conflicts; run tests after rebase

### Push & Pull Request
1. Ask developer for explicit "yes" before push
2. Push with `force-with-lease` if already pushed
3. Open/update PR with description (see format below)
4. Ask developer for explicit "yes" before PR creation/edit
5. Human reviews and merges — agent never merges, never requests automated review

## Output Format

**Commit Message** (Conventional Commits):
```
type(scope): short description

- What changed
- Why it changed (if not obvious)
```
- Type: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`
- Scope: affected module name
- Short description: ≤50 chars, lowercase, present tense
- Bullets: concise, no fluff
- Never combine unrelated changes in one commit
- Log each commit hash in story log

**Pull Request Description**:
```markdown
## Summary
<What this PR does, linked to ticket>

## Changes
- File/module: what changed
- File/module: what changed

## Testing
- Test command run
- Test results

## Checklist
- [ ] Lint passes
- [ ] Typecheck passes
- [ ] Tests pass
- [ ] No ai-dev paths, story links, secrets, internal hostnames
- [ ] Ticket id in title
```

## Rules

- Stage by name only; never `git add -A` or `git add .`
- Run all checks in container before commit; failing check blocks commit
- Never `git merge`, `git pull` without `--rebase`, plain `--force`, push to protected branch, `gh pr merge`
- Never put `ai-dev/` paths, story-note links, secrets, internal hostnames in commit messages or PR text
- Ticket ids are fine in commit messages and PR text
- Use `./dgit.sh` when it exists (compose-app); plain `git` otherwise
- Project can force dgit with `require-dgit yes` in `config/guards.local.conf`

## Out of Scope

This skill does NOT:
- Merge branches (never done by agent)
- Push without explicit developer "yes"
- Create PR without explicit developer "yes"
- Request automated assistant reviews
- Write `ai-dev/` paths or story notes in commit messages/PR text
- Decide ticket IDs (comes from story)
- Handle `git pull` without `--rebase`

## References

- Commit messages: `references/commit-messages.md`
- PR description: `references/pr-description.md`
- Rebase: `references/rebase.md`
- Remote actions: `references/remote-actions.md`
