## Why

The `ai-dev` installer currently defaults to committing all installed files (`gitignore: "no"`). There is no easy way to
exclude all ai-dev-installed artifacts from git by default, nor a way to selectively allow tracking of specific paths, nor
a one-shot way to untrack all ai-dev-installed files at once. This change makes git-exclusion the default and adds
`--allow-track`, `--untrack`, and `--untrack-all` flags for selective control.

## What Changes

- **Modified**: `dev-tools/installer/aidev_installer/context.py` — add `allow_track` and `untrack_all` fields to `InstallContext`/`WizardConfig`
- **Modified**: `dev-tools/installer/aidev_installer/lock.py` — add `allow_track: tuple[str, ...] = ()` to `InstallLock` with serialization/deserialization and validation
- **Modified**: `dev-tools/installer/aidev_installer/wizard.py` — change default `gitignore` to `"local"` for fresh installs; add `allow_track` prefix filtering in `apply_gitignore_policy`/`apply_tracking_policy`; add `git_rm_cached` helper; add `_apply_untrack` step for `--untrack` and `--untrack-all`; add `_select_allow_track` resolution
- **Modified**: `dev-tools/installer/aidev_installer/cli.py` — add `--allow-track` (repeatable), `--untrack` (repeatable), `--untrack-all` (flag) arguments; add mutual exclusivity check with `--gitignore`; wire flags to `WizardConfig`
- **Modified**: `dev-tools/installer/aidev_installer/plan.py` — add `allow_track` to `PlanMetadata`
- **Modified**: `dev-tools/installer/aidev_installer/executor.py` — thread `metadata.allow_track` to lock writing
- **Modified**: `tests/installer/test_lock.py` — add `allow_track` round-trip and validation tests
- **Modified**: `tests/installer/test_cli.py` — update `gitignore` default assertions; add `--allow-track`/`--untrack`/`--untrack-all` tests
- **Modified**: `tests/installer/test_wizard.py` — update default gitignore assertions; add untrack tests
- **Modified**: `tests/installer/test_tracking_choice.py` — add `allow_track` prefix filtering tests
- **Modified**: `tests/installer/test_planner_executor.py` — update default assertions; add integration tests
- **Modified**: `docs/installer-tools.md`, `docs/adoption-guide.md`, `docs/architecture.md`, `README.md` — document new flags and default change

## Capabilities

### New Capabilities

- **git-exclude-default**: All installed files are git-excluded by default via `.git/info/exclude` (machine-local, never committed, `.gitignore` never touched). Default changes from `gitignore: "no"` to `gitignore: "local"` on fresh installs.
- **allow-track**: `--allow-track <path>` (repeatable, prefix-matched) removes specific installed artifact paths or folder prefixes from the exclude block, stored in the lock and re-applied on `update`.
- **untrack**: `--untrack <path>` (repeatable) runs `git rm --cached` on a known installed artifact and adds it to the exclude block; confirmation-gated unless `--yes`.
- **untrack-all**: `--untrack-all` (flag) runs `git rm --cached` on every installed artifact path in the lock in a single invocation; confirmation-gated unless `--yes`; skipped in dry-run mode.

### Modified Capabilities

- The default gitignore mode on fresh init changes from `"no"` to `"local"` — a breaking change for new installs; existing locks preserve their stored value on `update`.
- `--gitignore` is mutually exclusive with `--allow-track`, `--untrack`, and `--untrack-all`.

## Impact

- `dev-tools/installer/aidev_installer/` — all modules listed above
- `tests/installer/` — test updates and new test coverage
- `docs/` and `README.md` — documentation updates (after implementation verified)
- No breaking change for existing projects with a lock file (stored `gitignore` value is reused on `update`)
