# Remote actions: asking

## Always ask first (any change other people can see)

Push, force-with-lease push, creating or editing a pull request, commenting, marking ready or closing, `gh api` writes, deleting a remote branch, `/deploy` comments. **Never**: merge (`gh pr merge`, `--auto`, `git merge`), push to a protected branch, plain `--force`, requesting an automated assistant review.

## How to ask

Show, then wait for an explicit yes:

```text
Push request
- Branch: feat/PROJ-123  ->  origin/feat/PROJ-123   (force-with-lease: yes/no, because ...)
- Commits (N): <hash> <subject> ...
- Files: created A, modified B, deleted C (list each with one line on what it does)
- Checks run: lint / typecheck / format / tests: pass
- Rebased onto origin/<base> at <hash>: yes
Shall I push?
```

For a pull request also show the title and the full description draft (skill `aidev-git-workflow`, pull request description) and the base branch.

## GitHub CLI

Use the host `gh`, which carries the developer's own login. Reading is free: `gh pr view <n>`, `gh pr list`, `gh pr checks`, `gh run view`, `gh issue view`. Writes (`gh pr create`, `gh pr edit`, `gh pr comment`, `gh api -X POST|PATCH|PUT|DELETE`) need the yes above. Never print or request the token (`gh auth token` is blocked): login and refresh are the developer's. If `gh` is not logged in, say so and stop.

Pull request creation after approval:

```bash
gh pr create --base <base> --head feat/<TICKET> --title "<type>(<scope>): <TICKET> <summary>" --body-file <path-to-description.md>
```

## After creating a pull request

Report the URL. Do not request reviewers or reviews automatically. Merging is done by people.
