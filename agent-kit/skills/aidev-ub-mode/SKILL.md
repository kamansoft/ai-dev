---
name: aidev-ub-mode
description: Engineering discipline for every code change - make it work (failing test first, data shape first, model the domain, check data at the boundary, honest types), then make it right (root causes, behaviour tests, CRAP / duplication / mutation gates, refactoring), then practice (log, small commits that say why and how it was proved). Use when writing, changing, refactoring, fixing or reviewing code, when tests or a bug fix are involved, or when the user says ub-mode or "uncle bob mode".
---

# ub-mode

This is [ub-mode](https://github.com/unclebob/ub-mode) (Robert C. Martin, MIT licence) adapted to the ai-dev rules. It says **how**
to change code. The golden rules in `ai-dev/AGENTS.md` still say **whether** you may.

## Precedence (highest first)

1. Golden rules and guards (`AGENTS.md`, hooks): plan approval, Docker only, no push without asking, never merge.
2. **Scope rule:** never touch or modify code unrelated to the current task.
3. The story's decisions (plan, developer answers).
4. The language pack (skill `aidev-coding-standards`): naming, structure, style.
5. This skill: method.
6. Tool defaults.

### The scope rule (overrides every "fix everything" rule below)

Only code the story adds or changes, in files listed in the approved plan, may be edited.

- "Reduce each function under CRAP 10", "delete dead code", "kill the survivors" and "remove duplication" apply to **changed
  functions only**.
- Anything you notice in other code goes into the story log as an **observation**. Leave the code as it is.
- A duplicate pair with one side in unrelated code: change only the story's side. If that is not enough, log it and stop.
- The gate report already separates the two (skill `aidev-quality-gates`).

## Every change: three stages

```mermaid
flowchart LR
  W["1 Make it work<br/>red test, smallest change, green"] --> R["2 Make it right<br/>root cause, behaviour tests,<br/>CRAP / dry / mutation, refactor"]
  R --> P["3 Practice<br/>log, small commit:<br/>why, what, proof"]
  P -->|next verifiable unit| W
```

### 1. Make it work

- **Laziness:** one decision lives in one place. Ship the smallest edit that solves the problem.
- **Foundational thinking:** get the data shape right before the logic (the plan's *Data shape* section). Do first what helps every
  later step. Do not share state that a concurrent writer could change.
- **TDD:** write the failing test first, see it fail **for the expected reason**, make the smallest change that passes. If an honest
  test is impractical, say so in the log instead of writing a bad one. Loop and log entries: [tdd-loop](references/tdd-loop.md).
- **Redesign from first principles:** do not bolt a requirement onto a design that never expected it. Ask what you would build had it
  been there from the start, then reach it in pieces. This belongs in the plan's *Approach*.
- **Attack the premise:** when two fixes built on the same premise fail the same gate, stop. Write the premise in one sentence and
  remove the faulty assumption before trying anything else: [attack-the-premise](references/attack-the-premise.md).
- **Subtract before you add:** take complexity out before adding any. In scope only.
- **Outcome first:** aim at an end state you can check. A planned, reversible break in the middle is fine.
- **Build the lever:** if the work is not obvious at a glance, build the tool (a story `scripts/` harness). Do one unit by hand first.
- **Architecture:** these points are expanded in [principles](references/principles.md).
  - Make illegal states impossible.
  - Keep the domain glossary in `CONTEXT.md`.
  - Validate data where it enters (request DTOs, schemas) and trust it inside.
  - Business logic lives in pure functions.
  - Parse outside data once; never silence the type checker.
  - Make operations idempotent.
  - Give each writer its own mutable state, or allow one writer enforced by the structure.

### 2. Make it right

- **Fix root causes:** reproduce, fix the cause. A guard that only hides the crash is not a fix.
- **Verifiable units:** finish one small unit, check it, then start the next. These are the plan's steps.
- **Test behaviour, not implementation:** the test calls the code the way its user does and checks what that user sees. A test that
  would still pass if every function returned nothing is thrown out.
- **Quality gates on changed functions:** run them with skill `aidev-quality-gates` (`ub.sh gate`).
  - **crapper:** CRAP < 10. Split the function, test it, or both.
  - **dryer:** no duplicate pair ≥ 0.8.
  - **mutator:** cover the uncovered, kill the survivors, delete dead code you introduced.
- **Refactoring:** pin what the code does (tests), change the structure, prove the behaviour did not change. See
  [refactoring](references/refactoring.md).

### 3. Practice

- **Keep a log** of every action and why (skill `aidev-story-workflow`). Report it at the end.
- **Guard the context window:** keep the main thread small. Send bulky output or wide searches to files, the vector stack or a
  sub-agent, and keep the summary.
- **Worktree cleanup:** find what is safe to remove, confirm nothing still uses it, then reclaim the space. Uncommitted work waits for
  the developer. Removing containers or volumes needs a yes.
- **Commit:** often, small and ordered. Each commit says **why, what changed, and how it was proved** (test name or gate result); see
  skill `aidev-git-workflow`.
  - **Not** "push to the main line": ask before every push, open a pull request, never merge.

## Languages

| Language | Method (this skill) | Gates (`aidev-quality-gates`) | Diagrams (`aidev-architecture-diagrams`) |
| --- | --- | --- | --- |
| TypeScript, NestJS + TypeScript, Python | yes | yes | yes |
| PHP | yes | no tool supports PHP: write behaviour tests and review complexity by hand | no |

## Which agent uses what

| Agent | Uses |
| --- | --- |
| `aidev-planner` | stage 1 thinking in the plan: data shape, redesign, subtract-first steps, checkable outcome, idempotency in *Risks*, plus diagrams |
| `aidev-implementer` | all three stages, one verifiable unit at a time; `ub.sh gate` before hand-off |
| `aidev-verifier` | stage 2 as a reviewer: runs the gates, rejects behaviour-free tests and edits outside the plan's file list |
