# workbench

The **one shared container** for every tool the agent skills run. That covers the probe (curl, jq), the acceptance report renderer, the
ub-mode quality tools ([crapper](https://github.com/unclebob/crapper), [dryer](https://github.com/unclebob/dryer),
[mutator](https://github.com/unclebob/mutator)), and the architecture diagrams
([uml-viewer](https://github.com/unclebob/uml-viewer) IR to Mermaid).

Each project keeps its own application image.

## Players

| Player | What it is | Size |
| --- | --- | --- |
| `aidev-workbench:local` | Alpine image: bash, curl, jq, python3, git, uv. Built on first use and rebuilt when its inputs change (label `aidev.workbench.inputs`) | about 155 MB |
| `aidev-workbench-tools` volume (`/opt/ub`) | everything heavy, installed on demand: self-contained Python for **musl and glibc** with the three tools, launchers in `/opt/ub/bin`, and after `ub.sh init --uml` also Java 21, the Clojure CLI and uml-viewer | about 395 MB |
| `ub` service | the project's **own app image** plus the tools volume, read-only. It lives in the git-excluded `docker-compose.override.ub.yaml`, extends the app service of the tracked compose file, and is never rebuilt | none |
| `aidev-ub-node-<project>` volume | `@vitest/coverage-v8` matching the project's Vitest, mounted at `/node_modules`, so the project's `node_modules` is never written | about 10 MB |

## How it works

The diagram shows where each command runs. Commands that **run the project's tests** need the project's Node or Python and its
`node_modules`. They run in the app image through the `ub` service. Everything static runs in the workbench.

```mermaid
flowchart LR
  A["agent skill<br/>(aidev-quality-gates,<br/>aidev-architecture-diagrams)"] --> U["ub.sh"]
  U -->|"crap, mutate"| S["ub service<br/>= project app image"]
  U -->|"dry, uml ir, uml render, gate report"| W["aidev-workbench"]
  P["probe.sh, report/run.sh"] --> W
  V[("aidev-workbench-tools<br/>/opt/ub")] -.->|read-only| S
  V -.->|read-only| W
  S --> M[".metrics/, target/<br/>(git-excluded)"]
  W --> M
  W --> N["story notes<br/>(gate report, diagrams)"]
```

Takeaway: one small image, one tools volume, and no tool on the host. The project's tests always run in the project's own image.

## Commands

Run them from the repository root. Run `ub.sh init` once per machine and `ub.sh init --uml` once for diagrams.

| Command | Runs in | Writes |
| --- | --- | --- |
| `ub.sh init [--uml] [--update]` | workbench (root) | the tools volume |
| `ub.sh status` | - | nothing |
| `ub.sh compose [--refresh]` | host | `docker-compose.override.ub.yaml` |
| `ub.sh crap [--changed] [path…]` | app image | `.metrics/crap.edn`, `target/coverage/` |
| `ub.sh dry [--changed] [path…]` | workbench | `.metrics/dry.edn` |
| `ub.sh mutate [--changed] [path…]` | app image | `.metrics/mutate/` (workers under `target/` are removed by the tool) |
| `ub.sh gate [--story ID] [--base REV]` | both | the gate report, in the story's `logs/` when `--story` is given |
| `ub.sh uml ir --policy F --out DIR` | workbench, repository read-only | `<DIR>/<name>.edn` |
| `ub.sh uml render --ir F --out F.md [--metrics] [--component X] [--title T]` | workbench | Mermaid Markdown |

`--changed` means source files added or modified since the merge-base with the default branch, plus untracked ones, under `UB_SRC`,
with tests excluded. `UB_BASE` overrides the base.

## Project knobs (`local-dev/project.env`)

`install.sh` copies the language defaults (`LANG_UB_*` in `dev-tools/core/templates/languages/<language>.env`) once.

| Knob | Meaning | TypeScript / NestJS | Python |
| --- | --- | --- | --- |
| `UB_SRC` | source root | `AIDEV_SOURCE_DIR` | `AIDEV_SOURCE_DIR` |
| `UB_TEST_CMD` | the unit-test command mutator runs per mutant | `npx vitest run` | `env PYTHONPATH=src python -m pytest -q -x` |
| `UB_COVERAGE_CMD` | the command that writes LCOV under `target/coverage/` | `npx vitest run --coverage.enabled --coverage.reporter=lcov --coverage.reportsDirectory=target/coverage/typescript` | `coverage run -m pytest`, then `coverage lcov` (installs `coverage` into a throwaway user site when missing) |
| `UB_APP_WORKDIR`, `UB_KEEP_IMAGE_DIRS` | where the `ub` service mounts the repository, and image folders kept over that mount | `/app`, `node_modules` | `/app`, none |
| `UB_CRAP_MAX`, `UB_DRY_MIN`, `UB_MUTATE_MAX_WORKERS` | thresholds and workers | `10`, `0.8`, `4` | same |
| `UB_APP_SERVICE`, `UB_APP_IMAGE` | which application service and image the `ub` service extends | `AIDEV_APP_SERVICE`, `<repo folder>-<service>` | same |

## Safety rules built in

| Rule | What `ub.sh` does |
| --- | --- |
| H1 | installs the Vitest coverage provider into the `ub` node volume, matching the project's Vitest version, never into the project |
| H2 | fails (exit 3) when crapper produced no LCOV: crapper itself would report 0 % coverage with exit 0 |
| H3 | refuses a Vitest `UB_TEST_CMD` without `--root` when a Vitest config exists below the repository root but not at it: every mutant would falsely survive |
| H4 | after a run with survivors, re-applies the first survivor by hand, runs the tests and restores the file byte for byte. If the tests fail, the setup is broken (exit 4) |
| H5 | `uml ir` scans a temporary copy with NodeNext `./x.js` specifiers rewritten; the repository is mounted read-only |
| scope | the gate report judges only functions whose lines changed; problems in untouched functions are listed as observations |

## Versions and licences

`versions.env` pins every upstream commit. crapper, dryer and mutator are 0BSD and ub-mode is MIT. **uml-viewer declares no licence**,
so it is cloned into the local volume only, never copied into a kit or pushed anywhere.

More: [docs/architecture.md, §11.6 The workbench](../../docs/architecture.md#116-the-workbench), skills `aidev-quality-gates` and
`aidev-architecture-diagrams`, and `tests/phase7-quality.sh`.
