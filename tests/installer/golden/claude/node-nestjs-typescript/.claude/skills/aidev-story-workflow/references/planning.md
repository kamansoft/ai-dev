# Planning

Plan files live in `ai-dev/projects-dev-notes/<project>/<STORY-ID>/plans/` (subtasks: `subtasks/<SUBTASK-ID>/plans/`). A story may have several plans, each scoped to one change. If requirements are too unclear to plan, read `docs/`; if still unclear, stop and ask.

## Required content

Every plan states: **Goal, Context** (players, business concepts, current workflow, inline or linked to `CONTEXT.md`), **Data shape** (tables, DTOs, schemas, before the logic), **Approach** (architecture, patterns, key decisions, and a *redesign* paragraph: what we would build had the requirement existed from the start, and how the steps get there), **Steps** (ordered, removals before additions, each a verifiable unit with a checkpoint), **Quality baseline** (when code changes: `ub.sh crap` / `dry` numbers of the functions to touch), **Files to change**, **Risks and open questions** (including whether each write path is idempotent). It includes at least the target workflow (`sequenceDiagram`) and a dependency graph of steps or components, plus an `erDiagram` when data changes and the generated as-is component diagram when the structure is touched (skill `aidev-architecture-diagrams`). Writing rules: skill `aidev-document-writer`. Method: skill `aidev-ub-mode`. Only files the story must change are listed (scope rule).

## Template

```markdown
# <STORY-ID> - <Short title>

## Goal
One or two sentences, plain language, who benefits.

## Context and current state
Players, concepts (link to ../CONTEXT.md), what exists today, with file paths. The generated as-is component diagram when the structure is touched.

## Data shape
Tables, DTOs, schemas and types the story adds or changes, before any logic (`erDiagram` when data changes).

## Approach
Decisions and why; alternatives considered. Redesign: what we would build had this requirement existed from the start, and how the steps reach it in pieces.

## Contract (if applicable)
Method, path, request and response schema, status codes, errors; or the public API of the library.

## Steps
1. ... (removals first; each step one verifiable unit: failing test, change, gate; checkpoint: what must be true before the next step)

## Quality baseline
`ub.sh crap` / `ub.sh dry` numbers of the functions to touch (skill `aidev-quality-gates`); old problems are observations, not work.

## Files to create
| # | File | Action | Location |

## Files to modify
| File | What changes | Why |

## Risks and open questions
Who must confirm each assumption. Is every write path idempotent (a re-run or a crash halfway ends in the same state)?
```

Reference existing files by relative path and cite the pattern each new file follows. Code follows the standards pack of the project's language (skill `aidev-coding-standards`).

## Approval gate

When the story file and plan exist, stop. Present the plan and ask for explicit approval; ask whether to implement directly or with the spec workflow the repository uses, if it has one. On requested changes: update the plan, re-present, wait. Do not start the next phase of a multi-phase plan without asking.
