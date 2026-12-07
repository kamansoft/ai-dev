---
name: aidev-story-workflow
description: Run a story/ticket in an ai-dev-wired repository - session startup, research, plan writing, approval gate, conflict handling, logging every action, final verification. Use when task mentions story, ticket, issue id (e.g., PROJ-123), plan, approval, logs, "implement", "validate", "finish". Trigger keywords: "story", "ticket", "plan", "approval", "log", "implement", "verify", "finish", "startup".
---

# Story Workflow

A **story** is one ticket's worth of work. Notes live in `ai-dev/projects-dev-notes/<project>/<STORY-ID>/` (`<project>` = repository folder name). Rules in `ai-dev/AGENTS.md`; this skill is the procedure.

```mermaid
flowchart LR
  A[Startup checks] --> B[Research] --> C[Plan] --> D{Developer approves?}
  D -- changes --> C
  D -- yes --> E[Implement + log each action] --> F[Verify] --> G[Final log + report]
  C -. conflict with docs .-> I[inconsistency file, wait]
```

## Read First

Before starting a story:
1. Read `ai-dev/AGENTS.md` (root for toolkit dev, `agent-kit/AGENTS.md` for wired repos)
2. Run `ai-dev/dev-tools/core/bin/install.sh --check` — stop if drift detected
3. Read existing `CONTEXT.md` in story folder if story exists
4. Read `<STORY-ID>.md` for human-owned requirements

## Process

### 1. Startup (once per session)
- Follow [startup](references/startup.md)
- Stop if project documentation not current

### 2. Research
- Follow [research](references/research.md)
- Vector stack first when up (skill `aidev-vector-stack`)
- Never read files "to get oriented"

### 3. Plan
- Write `plans/<NN>-<slug>.md` from [planning](references/planning.md) template
- Explain for reader with no context (skill `aidev-document-writer`)

### 4. Approval Gate
- Present plan, wait for explicit "yes"
- No code/config/tracked-file edit before approval
- Developer runs `ai-dev/dev-tools/core/hooks/approve.sh` (time-limited edit window)
- Until then, guard hook asks on every source edit
- Agent CANNOT write the approval marker

### 5. Conflict with Docs?
- Do NOT implement
- Follow [inconsistencies](references/inconsistencies.md)

### 6. Implement
- Per approved plan, one phase at a time
- Ask before each phase of multi-phase plan
- After EVERY action, write log: [logs](references/logs.md)

### 7. Verify
- Follow [verification](references/verification.md)
- Reports: skill `aidev-acceptance-evidence`

### 8. Git
- Commit, rebase, push, PR: skill `aidev-git-workflow`
- Never merge; never push without asking

## Output Format

**Plan File** (`plans/NN-<slug>.md`):
```markdown
# <STORY-ID> — <Short Title>

## Goal
## Context & Current State
## Approach
## Endpoint Contract (if applicable)
## Steps
## Files to Create | # | File | Action | Location |
## Files to Modify | file | what changes | why |
## Risks / Open Questions
```

**Log File** (`logs/YYYY-MM-DD-HHMM-<slug>.md`):
```markdown
# <Date> — <STORY-ID> — <slug>

## What Changed + Files
## Why
## Deviations from Plan
## Current State (in progress / blocked / done)
## Next Steps

## Verification Summary
| Check | Result |
|-------|--------|
| Code change applied | ✅ / ❌ |
| Unit tests | ✅ X/Y passed |
| Lint / typecheck | ✅ / ❌ |
| Curl validation | ✅ / ❌ |
| Docker verification | ✅ / ❌ |
```

**Story Folder Structure**:
```
<STORY-ID>/
├── <STORY-ID>.md       # Human-owned, never edited by agents
├── CONTEXT.md          # Agent-maintained primer
├── plans/              # NN-<slug>.md
├── logs/               # YYYY-MM-DD-HHMM-<slug>.md
├── scripts/            # Harnesses for verification
└── tmp/                # Scratch files (never /tmp or repo root)
```

## Rules

- Stay in scope; log out-of-scope findings as observations; leave code alone
- Edit only: project's source, its `projects-dev-notes/<project>/`, paths in `.gitignore`/`.git/info/exclude`
- Ask first for: base compose files, CI config, Dockerfiles, `docs/`, dependency manifests
- Everything under `ai-dev/` outside project's notes: shared — read freely, change only with explicit confirmation
- Other projects' notes folders: strictest case — read-only
- Never modify `protected` files in `config/guards.conf` or human-owned `<STORY-ID>.md`/human plans
- Never write `ai-dev/` paths or story notes in code comments or commit messages; ticket ids fine
- Ask when requirement unclear; do not guess

## Out of Scope

This skill does NOT:
- Edit human-owned `<STORY-ID>.md` or human plans
- Modify `ai-dev/` toolkit files outside the project's notes folder
- Push, merge, or open PRs without explicit developer yes
- Run code on host (everything in Docker)
- Fix drift automatically (run `install.sh` manually)
- Skip approval gate (guard G1 blocks source edits without approval window)

## Check Setup

`ai-dev/dev-tools/core/bin/install.sh --check` — read-only, exits 1 on drift (missing links, exclude block, knobs). Run `install.sh` to fix.

## References

- Startup: `references/startup.md`
- Research: `references/research.md`
- Planning: `references/planning.md`
- Logs: `references/logs.md`
- Verification: `references/verification.md`
- Inconsistencies: `references/inconsistencies.md`
- Git workflow: `aidev-git-workflow`
- Acceptance evidence: `aidev-acceptance-evidence`
- Document writer: `aidev-document-writer`
- Vector stack: `aidev-vector-stack`
