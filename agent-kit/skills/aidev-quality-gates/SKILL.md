---
name: aidev-quality-gates
description: Run and read ub-mode quality gates in Docker for functions a story changed - crapper (CRAP = complexity × missing coverage), dryer (structural duplication), mutator (mutation testing) via ub.sh. Use for CRAP, coverage, duplication, mutation, survivors, uncovered mutants, "quality gate", "ub.sh", before hand-off to verifier, or during verification. Trigger keywords: "quality gate", "CRAP", "duplication", "mutation", "survivors", "uncovered", "ub.sh gate".
---

# Quality Gates

Three upstream tools by Robert C. Martin (0BSD), wrapped by `ai-dev/dev-tools/workbench/bin/ub.sh`. **Never run on host** — guard denies `crapper`, `dryer`, `mutator`, `python3` there. Full harness: `ai-dev/dev-tools/workbench/README.md`.

| Gate | Tool | Passes (changed functions only) | Fix |
| --- | --- | --- | --- |
| Complexity × coverage | [crapper](references/crapper.md) | CRAP < `UB_CRAP_MAX` (10) | Test missing branches, or split function |
| Duplication | [dryer](references/dryer.md) | No pair ≥ `UB_DRY_MIN` (0.8) touches changed function | Extract shared shape; change only story's side |
| Test strength | [mutator](references/mutator.md) | 0 survived, 0 uncovered sites | Assert result mutant changes; delete dead code added |

Supported: TypeScript, NestJS+TypeScript, Python. PHP: no tool — write behaviour tests and review complexity by hand (skill `aidev-ub-mode`).

**Scope:** Only functions with changed lines since merge-base with default branch are judged. Problems in untouched functions = *observations only*. Never fix those in this story.

## Read First

Before running gates:
1. Read project's `local-dev/project.env` for `UB_*` knobs (`UB_CRAP_MAX`, `UB_DRY_MIN`, `UB_TEST_CMD`, `UB_COVERAGE_CMD`, `UB_APP_WORKDIR`, `UB_KEEP_IMAGE_DIRS`)
2. Check `docker-compose.override.ub.yaml` exists (git-excluded, created by `install.sh` for gated languages)
3. Ensure app image built: `core/run.sh up --build` once (crapper/mutator run in project's app image via `ub` service)

## Process

1. **Initialize** (once per machine):
   ```bash
   ./ai-dev/dev-tools/workbench/bin/ub.sh init              # tools volume (~2-3 min)
   ./ai-dev/dev-tools/workbench/bin/ub.sh init --uml        # for diagrams
   ```
2. **Run full gate** on story's changed files:
   ```bash
   U=./ai-dev/dev-tools/workbench/bin/ub.sh
   $U gate --story <STORY-ID>     # crap + dry + mutate, report in story's logs/
   ```
3. **Iterate single tools** while fixing:
   ```bash
   $U crap --changed
   $U dry --changed
   $U mutate <file.ts>
   ```

## Output Format

**Gate Report** (`logs/<date>-<STORY-ID>-quality.md`):
- One row per changed function: lines, CC, coverage %, CRAP, mutants killed/survived/uncovered, duplicates, verdict
- Exit codes:
  | Code | Meaning | Action |
  |------|---------|--------|
  | 0 | Gate passes | Log report path |
  | 1 | Gate fails | Fix, re-run |
  | 2 | Usage/config error (e.g., Vitest config below root, no `--root`) | Fix knob |
  | 3 | Crapper no coverage (H2) — scores invalid | Fix `UB_COVERAGE_CMD`, never report those numbers |
  | 4 | Mutation setup broken (H4) — "survivor" killed by hand | Fix `UB_TEST_CMD`, never report those survivors |

**Verdict Rules**:
- **CRAP ≥ 10**: If coverage <100%, test untested branches first. If CC alone ≥10, split function (extract decision)
- **Survived**: Tests run line but no assertion notices change → add assertion that would fail
- **Uncovered**: No test reaches line → add test, or remove dead code if story added it
- **Equivalent mutant**: Mutation with no observable effect → log `file:line, mutation, reason` (only accepted reason to leave survivor)

**Summary Table** (for verifier):
| Function | CRAP | Dup | Mutants | Verdict |
|----------|------|-----|---------|---------|
| file.ts:func | 8.2 | 0.3 | 5/0/0 | PASS |

## Rules

- Gates reported, not blocking by hook
- Before hand-off, implementer brings every changed function to pass OR writes reason per exception (equivalent mutant, generated code, framework glue)
- Verifier repeats gate, puts numbers in summary table
- Knobs/defaults per language: [project-knobs](references/project-knobs.md)
- crapper/mutator run in project's app image (`ub` service); dryer/diagrams in workbench

## Out of Scope

This skill does NOT:
- Fix untouched functions (observations only)
- Run on PHP (no tool support — use `aidev-ub-mode` for behaviour tests + manual complexity review)
- Block by hook (reported only; hook doesn't fail build)
- Run on host (guard denies host execution)
- Decide knobs (set in `project.env` or language template)

## References

- Harness: `ai-dev/dev-tools/workbench/README.md`
- Crapper: `references/crapper.md`
- Dryer: `references/dryer.md`
- Mutator: `references/mutator.md`
- Project knobs: `references/project-knobs.md`
- Ub-mode: `aidev-ub-mode`
