# ub-mode principles, applied

Every upstream rule ([ub-mode SKILL.md](https://github.com/unclebob/ub-mode/blob/master/SKILL.md), MIT) with an example per
language. Each rule is **[upstream]** wording reduced, or **[ai-dev]** an adaptation. The scope rule of the skill always wins.

## Make it work

| # | Rule | In practice |
| --- | --- | --- |
| 1 | One decision lives in one place [upstream] | A business rule ("a closed order cannot be paid") is one function in the domain or service, called by every path. It is not repeated in the controller and the repository |
| 2 | Smallest edit that solves the problem [upstream] | No drive-by renames or reformatting; the formatter touches only the lines you changed |
| 3 | Data shape before logic [upstream] | The plan shows tables, DTOs or dataclasses and schemas (`erDiagram` when data changes) before any service code |
| 4 | Do first what helps every later phase [upstream] | Migration and schema first, then repository, then service, then controller or route |
| 5 | Do not share state a concurrent writer could change [upstream] | No module-level mutable caches in services; per-request data travels in arguments; races are solved by a transaction or a unique constraint |
| 6 | Failing test first, fails for the expected reason [upstream] | Run the single test in the container; the log quotes the failing assertion |
| 7 | No bad test when an honest one is impractical [upstream] | Log why, and cover the behaviour with a request validation instead |
| 8 | Redesign from first principles, deliver in pieces [upstream] | Plan *Approach*: "if this had existed from the start we would…", then steps that move there |
| 9 | Attack the premise after two failed fixes [upstream] | [attack-the-premise](attack-the-premise.md) |
| 10 | Subtract before you add [upstream] + scope [ai-dev] | Remove complexity **in the code you are changing** first; simplifying other code is an observation |
| 11 | Aim at a checkable end state [upstream] | The plan's *Goal* and acceptance criteria are checkable (status code, row, message) |
| 12 | Build the lever [upstream] | Repeated manual checks become `scripts/` harnesses in the story folder |
| 13 | Illegal states impossible [upstream] | TypeScript: discriminated unions and literal types instead of booleans plus optional fields. Python: `Enum`, `Literal`, frozen dataclasses. Plus database constraints |
| 14 | Keep a glossary [upstream] | `CONTEXT.md` glossary (skill `aidev-document-writer`) |
| 15 | Clear local code stays [upstream] | Do not "model" code that is already clear and local |
| 16 | Check data where it enters, trust it inside [upstream] | NestJS: DTO + `ValidationPipe`. Python: parse request bodies once (pydantic, dataclass constructors). Services never re-validate request shapes |
| 17 | Business logic in pure functions [upstream] | Decisions take inputs and return results: no request or response objects, no DB handle inside the decision |
| 18 | Make the illegal value impossible to write; parse once [upstream] | Branded or literal types for ids and statuses; outside data parsed once at the client edge |
| 19 | Do not silence the type checker [upstream] | No `@ts-ignore`, `any` or `!` to quiet an error; no `# type: ignore` or `cast` without a reason in Python |
| 20 | Idempotent operations [upstream] | A re-run or a crash halfway ends in the same state (upsert, idempotency keys, `ON CONFLICT`) |
| 21 | Separate before serializing shared state [upstream] | Each worker or job owns its rows; when one writer is needed, enforce it structurally (lock, single queue) |

## Make it right

| # | Rule | In practice |
| --- | --- | --- |
| 22 | Reproduce, fix the cause [upstream] | A failing test reproduces the bug before the fix; a `try/except` or `catch` that swallows the error is not a fix |
| 23 | One verifiable unit at a time [upstream] | One plan step, its tests green, its log, its commit |
| 24 | Test behaviour, not implementation [upstream] | Assert on the returned value, the status code or the stored row, not on "was called with" for private collaborators |
| 25 | CRAP < 10 [upstream] + changed functions only [ai-dev] | `ub.sh gate`; split a function (extract the decision) or add the missing branch tests |
| 26 | Duplication ≥ 0.8 removed [upstream] + scope [ai-dev] | Only the story's side of a pair changes |
| 27 | Cover the uncovered, kill the survivors, delete dead code [upstream] + scope [ai-dev] | In **changed** functions; an equivalent mutant is logged with its reason |
| 28 | Pin, change, prove [upstream] | [refactoring](refactoring.md) |

## Practice

| # | Rule | In practice |
| --- | --- | --- |
| 29 | Keep a log [upstream] | Already a golden rule: the story's `logs/` |
| 30 | Guard the context window [upstream] | Long outputs to files, wide searches to the vector stack or a sub-agent, summaries in the thread |
| 31 | Worktree cleanup [upstream] | Story `tmp/` and throwaway copies are yours; containers, volumes and other folders need a yes |
| 32 | Small ordered commits: why, what, proof [upstream] | Conventional Commit subject, body with why / what / proof |
| 33 | Push to the main line [upstream] | **Replaced [ai-dev]:** ask before every push, open a pull request, never merge |
