---
name: aidev-quality-gates
description: How to run and read the ub-mode quality gates in Docker for the functions a story changed - crapper (CRAP = complexity × missing coverage), dryer (structural duplication) and mutator (mutation testing) through ai-dev/dev-tools/workbench/bin/ub.sh, the thresholds, how to fix a failure, and what to log. Use for CRAP, coverage, duplication, mutation, survivors, uncovered mutants, "quality gate", ub.sh, before hand-off to the verifier, or during verification.
---

# Quality gates

Three upstream tools by Robert C. Martin (0BSD), wrapped by the shared harness `ai-dev/dev-tools/workbench/bin/ub.sh`. Never run them
on the host: the guard denies `crapper`, `dryer`, `mutator` and `python3` there. Full harness reference:
`ai-dev/dev-tools/workbench/README.md`.

| Gate | Tool | Passes when (changed functions only) | Fix |
| --- | --- | --- | --- |
| Complexity × coverage | [crapper](references/crapper.md) | CRAP < `UB_CRAP_MAX` (10) | test the missing branches, or split the function |
| Duplication | [dryer](references/dryer.md) | no pair ≥ `UB_DRY_MIN` (0.8) touches a changed function | extract the shared shape; change only the story's side |
| Test strength | [mutator](references/mutator.md) | 0 survived and 0 uncovered sites | assert the result the mutant changes; delete dead code you added |

Supported languages: TypeScript, NestJS + TypeScript, Python. PHP has no tool. Write behaviour tests and review complexity by hand
(skill `aidev-ub-mode`).

**Scope:** only functions whose lines changed since the merge-base with the default branch are judged. The report lists problems in
untouched functions as *observations*. Never fix those in this story.

## Run it

From the repository root:

```bash
U=./ai-dev/dev-tools/workbench/bin/ub.sh
$U status                      # tools volume, compose file, knobs
$U init                        # once per machine (and init --uml for diagrams); ask the developer the first time (about 2-3 min)
$U gate --story <STORY-ID>     # crap + dry + mutate on the changed files, report in the story's logs/
$U crap --changed              # single tools while iterating
$U mutate src/orders/order.service.ts
```

Exit codes:

| Code | Meaning | Action |
| --- | --- | --- |
| 0 | gate passes | log the report path |
| 1 | gate fails | fix, then re-run |
| 2 | usage or configuration error, e.g. H3: Vitest config below the root but no `--root` | fix the knob |
| 3 | crapper produced no coverage (H2), so the scores are invalid | fix `UB_COVERAGE_CMD`, never report those numbers |
| 4 | mutation setup broken (H4): a "survivor" is killed when applied by hand | fix `UB_TEST_CMD`, never report those survivors |

crapper and mutator run the project's tests **inside the project's own application image** (the `ub` service of the git-excluded
`docker-compose.override.ub.yaml`). That image must be built: `ai-dev/dev-tools/core/bin/run.sh up --build` once, or ask the developer.

## Read the report

`logs/<date>-<STORY-ID>-quality.md` has one row per changed function: lines, CC, coverage %, CRAP, mutants killed / survived /
uncovered, duplicates, verdict.

- **CRAP ≥ 10:** if coverage is below 100 %, test the untested branches first. If CC alone is ≥ 10, split the function: extract the
  decision.
- **Survived:** the tests run the line but no assertion notices the change. Add the assertion that would fail.
- **Uncovered:** no test reaches the line. Add the test, or remove the code if the story added dead code.
- **Equivalent mutant:** a mutation with no observable effect. Log `file:line, mutation, reason`; that is the only accepted reason to
  leave a survivor.

## Policy

Gates are **reported, not blocking by hook**. Before hand-off the implementer brings every changed function to *pass*, or writes the
reason per exception (equivalent mutant, generated code, framework glue). The verifier repeats the gate and puts the numbers in the
summary table. Knobs and defaults per language: [project-knobs](references/project-knobs.md).
