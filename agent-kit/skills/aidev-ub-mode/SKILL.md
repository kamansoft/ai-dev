---
name: aidev-ub-mode
description: Engineering discipline for every code change - make it work (failing test first, data shape first, honest types), make it right (root causes, behaviour tests, CRAP/duplication/mutation gates, refactoring), practice (log, small commits with proof). Use when writing/changing/refactoring/fixing/reviewing code, when tests or bug fix involved, or user says "ub-mode" or "uncle bob mode". Trigger keywords: "ub-mode", "uncle bob", "TDD", "refactor", "quality gate", "CRAP", "mutation", "behaviour test".
---

# ub-mode

This is [ub-mode](https://github.com/unclebob/ub-mode) (Robert C. Martin, MIT) adapted to ai-dev rules. It says **how** to change code. Golden rules in `ai-dev/AGENTS.md` say **whether** you may.

## Read First

Before any code change:
1. Read the plan's **Data Shape** and **Approach** sections
2. Check existing tests for patterns (import style, assertion patterns, test structure)
3. Read the language standards pack (skill `aidev-coding-standards`)
4. Check `ub.sh status` for tools availability

## Process

### Precedence (highest first)
1. Golden rules + guards (`AGENTS.md`, hooks): plan approval, Docker only, no push without asking, never merge
2. **Scope rule:** Never touch code unrelated to current task
3. Story's decisions (plan, developer answers)
4. Language pack (`aidev-coding-standards`): naming, structure, style
5. This skill: method
6. Tool defaults

### The Scope Rule (overrides all "fix everything" rules)
- Only code the story adds/changes in files listed in approved plan may be edited
- "Reduce CRAP < 10", "delete dead code", "kill survivors", "remove duplication" → **changed functions only**
- Other code observations → log as **observation**; leave code alone
- Duplicate pair with one side unrelated → change only story's side; if insufficient, log and stop
- Gate report already separates the two (skill `aidev-quality-gates`)

### Every Change: Three Stages

```mermaid
flowchart LR
  W["1 Make it work<br/>red test, smallest change, green"] --> R["2 Make it right<br/>root cause, behaviour tests,<br/>CRAP/dry/mutation, refactor"]
  R --> P["3 Practice<br/>log, small commit:<br/>why, what, proof"]
  P -->|next verifiable unit| W
```

#### 1. Make It Work
- **Laziness:** One decision in one place. Smallest edit that solves the problem.
- **Foundational thinking:** Data shape right before logic (plan's *Data Shape*). Do first what helps every later step. No shared state concurrent writer could change.
- **TDD:** Write failing test first, see it fail **for expected reason**, smallest change to pass. If honest test impractical, log it instead of writing bad one. Loop: [tdd-loop](references/tdd-loop.md).
- **Redesign from first principles:** Don't bolt requirement onto design that never expected it. Ask what you'd build had it been there from start, then reach in pieces. In plan's *Approach*.
- **Attack the premise:** Two fixes on same premise fail same gate → stop. Write premise in one sentence, remove faulty assumption before trying else: [attack-the-premise](references/attack-the-premise.md).
- **Subtract before add:** Take complexity out before adding any. In scope only.
- **Outcome first:** Aim at checkable end state. Planned reversible break in middle is fine.
- **Build the lever:** Work not obvious at glance → build tool (story `scripts/` harness). Do one unit by hand first.
- **Architecture** ([principles](references/principles.md)):
  - Make illegal states impossible
  - Domain glossary in `CONTEXT.md`
  - Validate at boundary (DTOs, schemas), trust inside
  - Business logic in pure functions
  - Parse outside data once; never silence type checker
  - Operations idempotent
  - Each writer own mutable state, or one writer enforced by structure

#### 2. Make It Right
- **Fix root causes:** Reproduce, fix cause. Guard hiding crash ≠ fix.
- **Verifiable units:** Finish one small unit, check it, then next. Plan's steps.
- **Test behaviour, not implementation:** Test calls code as user does, checks what user sees. Test passing if function returned nothing → thrown out.
- **Quality gates on changed functions** (skill `aidev-quality-gates`, `ub.sh gate`):
  - **crapper:** CRAP < 10 → split function, test, or both
  - **dryer:** No duplicate pair ≥ 0.8
  - **mutator:** Cover uncovered, kill survivors, delete dead code added
- **Refactoring:** Pin behaviour (tests), change structure, prove behaviour unchanged. See [refactoring](references/refactoring.md).

#### 3. Practice
- **Log every action and why** (skill `aidev-story-workflow`). Report at end.
- **Guard context window:** Main thread small. Bulky output/wide searches → files, vector stack, sub-agent; keep summary.
- **Worktree cleanup:** Find safe to remove, confirm nothing uses it, reclaim. Uncommitted work waits for developer. Removing containers/volumes needs yes.
- **Commit:** Often, small, ordered. Each commit says **why, what changed, how proved** (test name or gate result). See `aidev-git-workflow`.
  - NOT "push to main line": ask before every push, open PR, never merge.

## Output Format

**Commit Message**:
```
type(scope): short description

- What changed
- Why it changed (if not obvious)
- How proved: test X passed, gate Y passed
```

**Log Entry** (per action):
```markdown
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

**Gate Report Row** (per changed function):
| Function | Lines | CC | Coverage% | CRAP | Dup | Mutants K/S/U | Verdict |
|----------|-------|-----|-----------|------|-----|---------------|---------|

## Rules

- Scope rule overrides all "fix everything" rules
- Golden rules win over ub-mode when they disagree
- Behaviour tests required; implementation tests rejected
- Quality gates on changed functions only
- PHP: method yes, gates no (no tool support — write behaviour tests, review complexity by hand)

## Out of Scope

This skill does NOT:
- Fix code outside the plan's file list
- Apply quality gates to untouched functions (observations only)
- Decide whether to push/merge (use `aidev-git-workflow`)
- Override golden rules or guards
- Rewrite existing code to lower CRAP unless story asks for it
- Silence type checker

## Languages

| Language | Method | Gates | Diagrams |
|----------|--------|-------|----------|
| TypeScript, NestJS+TypeScript, Python | yes | yes | yes |
| PHP | yes | no (write behaviour tests, review by hand) | no |

## Agent Usage

| Agent | Uses |
|-------|------|
| `aidev-planner` | Stage 1 in plan: data shape, redesign, subtract-first, checkable outcome, idempotency in Risks, diagrams |
| `aidev-implementer` | All 3 stages, one verifiable unit at a time; `ub.sh gate` before hand-off |
| `aidev-verifier` | Stage 2 reviewer: runs gates, rejects behaviour-free tests, rejects edits outside plan's file list |

## References

- TDD loop: `references/tdd-loop.md`
- Attack the premise: `references/attack-the-premise.md`
- Refactoring: `references/refactoring.md`
- Principles: `references/principles.md`
- Quality gates: `aidev-quality-gates`
- Architecture diagrams: `aidev-architecture-diagrams`
- Git workflow: `aidev-git-workflow`
- Story workflow: `aidev-story-workflow`
