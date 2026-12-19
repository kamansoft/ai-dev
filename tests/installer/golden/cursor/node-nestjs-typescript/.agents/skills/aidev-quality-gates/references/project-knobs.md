# Project knobs

Set in `ai-dev/projects-dev-notes/<project>/local-dev/project.env`. `install.sh` appends the language defaults from
`dev-tools/core/templates/languages/<language>.env` (`LANG_UB_*`) and never overwrites a value. Values are read literally.

| Knob | Meaning | TypeScript / NestJS default | Python default |
| --- | --- | --- | --- |
| `UB_SRC` | source root the gates scan | `AIDEV_SOURCE_DIR` | `AIDEV_SOURCE_DIR` |
| `UB_TEST_CMD` | the unit-test command mutator runs per mutant | `npx vitest run` (add `--root <dir> --config <file>` when the Vitest config is below the repository root: rule H3) | `env PYTHONPATH=src python -m pytest -q -x` (the project's interpreter) |
| `UB_COVERAGE_CMD` | the command that writes `lcov.info` under `target/coverage/` | `npx vitest run --coverage.enabled --coverage.reporter=lcov --coverage.reportsDirectory=target/coverage/typescript` | installs `coverage` into a throwaway user site when missing, then `coverage run -m pytest` and `coverage lcov -o target/coverage/python/lcov.info` |
| `UB_APP_WORKDIR` | where the `ub` service mounts the repository | `/app` | `/app` |
| `UB_KEEP_IMAGE_DIRS` | folders of the image kept over that mount (anonymous volumes) | `node_modules` | (none) |
| `UB_CRAP_MAX`, `UB_DRY_MIN`, `UB_MUTATE_MAX_WORKERS` | thresholds and workers | `10`, `0.8`, `4` | same |
| `UB_APP_SERVICE`, `UB_APP_IMAGE` | the application service the `ub` service extends, and its image (never rebuilt by ub.sh) | `AIDEV_APP_SERVICE`, `<repository folder>-<service>` | same |
| `UB_BASE` | optional: the commit changes are compared with | merge-base with the default branch | same |

Machine-wide keys in `config/ai-dev.env`: `AIDEV_WORKBENCH_IMAGE` (`aidev-workbench:local`) and `AIDEV_WORKBENCH_VOLUME`
(`aidev-workbench-tools`).

## Notes per language

- **TypeScript:** the coverage provider `@vitest/coverage-v8`, matching the project's Vitest version, is installed once into the
  per-project volume `aidev-ub-node-<project>`, mounted at `/node_modules`. It is never installed into the project.
- **Python:** tests run with the project's interpreter in its image; the tools' own Python is never used for tests (an upstream
  mutator bug otherwise fails the baseline). `PYTHONPATH=src` is relative so it points into each mutator worker copy.
- **Projects without an application container** (libraries): point `UB_APP_IMAGE` at an image that has the language runtime and the
  dependencies, or run `ub.sh dry` and the diagrams only.
