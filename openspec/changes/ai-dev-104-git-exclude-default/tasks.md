## Phase A — Lock and context model (prerequisite for everything else)

- [ ] A1. `lock.py`: Add `allow_track: tuple[str, ...] = ()` to `InstallLock` dataclass
- [ ] A2. `lock.py`: Serialize `allow_track` in `LockStore.to_dict` as `"allow_track": list(lock.allow_track)`
- [ ] A3. `lock.py`: Deserialize `allow_track` in `lock_from_dict`; add `"allow_track"` to `optional` set; parse with `_string_tuple`
- [ ] A4. `lock.py`: Validate each `allow_track` entry is non-empty, not absolute, no `..`; raise `LockError` on violation
- [ ] A5. `context.py`: Add `allow_track: tuple[str, ...] = ()` and `untrack_all: bool = False` to `InstallContext`/`WizardConfig`
- [ ] A6. `plan.py`: Add `allow_track: tuple[str, ...] = ()` to `PlanMetadata`; thread through `planner.plan_artifacts` → `PlanMetadata` creation
- [ ] A7. `executor.py`: Thread `metadata.allow_track` to `InstallLock` writing after apply
- [ ] Test: `test_lock.py` — `allow_track` round-trips through JSON (empty default, non-empty list, absent field → default empty)
- [ ] Test: `test_lock.py` — absolute path in `allow_track` raises `LockError`
- [ ] Test: `test_lock.py` — path with `..` in `allow_track` raises `LockError`

## Phase B — CLI arguments

- [ ] B1. `cli.py`: Add `--allow-track` repeatable argument (action `"append"`) to common parser
- [ ] B2. `cli.py`: Add `--untrack` repeatable argument (action `"append"`) to common parser
- [ ] B3. `cli.py`: Add `--untrack-all` flag (action `"store_true"`) to common parser
- [ ] B4. `cli.py`: Add `allow_track=None, untrack=None, untrack_all=False` to `set_defaults`
- [ ] B5. `cli.py`: Add mutual exclusivity check for `--gitignore` + `--allow-track`/`--untrack`/`--untrack-all`
- [ ] B6. `cli.py`: Wire `allow_track`, `untrack`, `untrack_all` to `WizardConfig`
- [ ] Test: `test_cli.py` — `--allow-track` accepted and stored in `WizardConfig`
- [ ] Test: `test_cli.py` — `--allow-track` repeatable (two invocations accumulate)
- [ ] Test: `test_cli.py` — `--untrack` accepted
- [ ] Test: `test_cli.py` — `--untrack-all` accepted
- [ ] Test: `test_cli.py` — `--gitignore local --allow-track .kilo/` raises `WizardError`
- [ ] Test: `test_cli.py` — `--gitignore local --untrack-all` raises `WizardError`

## Phase C — Default gitignore change

- [ ] C1. `wizard.py`: `_select_gitignore()` default changes from `"no"` to `"local"` for fresh installs
- [ ] C2. `wizard.py`: Interactive prompt default marker changes from option 1 to option 2 ("Exclude installed files locally (default)")
- [ ] C3. Confirm non-interactive (`--yes`) paths produce `"local"` for fresh installs with no flags
- [ ] Test: `test_wizard.py` — Fresh `init --yes` with no flags → `gitignore: "local"`
- [ ] Test: `test_wizard.py` — `update` with existing lock `gitignore: "no"` → value preserved
- [ ] Test: `test_wizard.py` — `init --yes --gitignore=no` → `gitignore: "no"` (explicit override works)

## Phase D — `allow_track` prefix filtering in exclude block

- [ ] D1. `wizard.py`: Add `allow_track: tuple[str, ...]` to `WizardConfig` and `_Selection`
- [ ] D2. `wizard.py`: Add `allow_track: tuple[str, ...]` to `WizardResult`
- [ ] D3. `wizard.py`: `apply_gitignore_policy()` accepts and applies `allow_track` prefix filtering
- [ ] D4. `wizard.py`: `apply_tracking_policy()` applies same prefix-filter logic to `exclude_paths`
- [ ] D5. `wizard.py`: `_apply_and_verify()` threads `selection.allow_track` to policy calls
- [ ] D6. `wizard.py`: `_select_allow_track()` resolves from flag → stored lock → empty default
- [ ] D7. Wire `_select_allow_track` into `_resolve_selection`
- [ ] Test: `test_tracking_choice.py` — `allow_track=(".claude/",)` omits `.claude/agents/foo.md` from exclude block
- [ ] Test: `test_tracking_choice.py` — `allow_track=(".kilo/", ".claude/")` omits all matching paths
- [ ] Test: `test_tracking_choice.py` — `allow_track=()` excludes everything (new default)
- [ ] Test: `test_tracking_choice.py` — non-matching path still excluded
- [ ] Test: `test_tracking_choice.py` — exact-prefix: `".kilo"` does NOT match `.kilo-extra/foo`
- [ ] Test: `test_planner_executor.py` — after apply, exclude block contains all artifacts except allowed ones

## Phase E — `--untrack` and `--untrack-all` implementation

- [ ] E1. `wizard.py`: Add `untrack: tuple[str, ...]` and `untrack_all: bool` to `WizardConfig`
- [ ] E2. `wizard.py`: Add `git_rm_cached(root, paths, dry_run=False)` helper using `subprocess.run(["git", "rm", "--cached", ...])`
- [ ] E3. `wizard.py`: Add `_validate_untrack_paths(paths, lock)` validating against `lock.artifacts`
- [ ] E4. `wizard.py`: `_apply_untrack()` for `--untrack` — validation, confirmation, `git rm --cached`, exclude block update
- [ ] E5. `wizard.py`: `_apply_untrack_all()` for `--untrack-all` — iterate `lock.artifacts`, `git rm --cached` each, exclude all
- [ ] E6. `wizard.py`: `_apply_and_verify()` calls untrack steps after main apply, before gitignore-policy write
- [ ] E7. `cli.py`: After `run_wizard`, untrack operations reflected in JSON output changes
- [ ] Test: `test_wizard.py` — `--untrack` path not in lock artifacts raises `WizardError`
- [ ] Test: `test_wizard.py` — `--untrack` path in lock → `git rm --cached` called; path in exclude block after
- [ ] Test: `test_wizard.py` — `--untrack` already-untracked → no error, informational
- [ ] Test: `test_wizard.py` — `--dry-run --untrack .github/foo` → shows what would be untracked, no `git rm --cached`
- [ ] Test: `test_wizard.py` — `--untrack` without `--yes` prompts and aborts on `n`
- [ ] Test: `test_wizard.py` — `--untrack --yes` skips confirmation
- [ ] Test: `test_wizard.py` — `--untrack-all` untracks all artifact paths in lock
- [ ] Test: `test_wizard.py` — `--untrack-all` with `--yes` skips confirmation; without `--yes` prompts and aborts on `n`
- [ ] Test: `test_wizard.py` — `--dry-run --untrack-all` prints what would be untracked, no `git rm --cached`
- [ ] Test: `test_wizard.py` — `--gitignore local --untrack-all` raises `WizardError`
- [ ] Test: `test_wizard.py` — `--untrack-all` on already-untracked paths → no error, informational

## Phase F — Regression test updates

- [ ] F1. Update all tests asserting `gitignore == "no"` as fresh-init default to `"local"` (test_planner_executor.py, test_runtime_copy.py, test_runtime_state_resolution.py, strategy_harness.py, test_wizard.py)
- [ ] F2. `test_tracking_choice.py` — existing `track_notes=True, track_ai_dev=True` tests remain valid for old tracking API
- [ ] F3. `tests/phase8-installer.sh` and `tests/phase9-npm.sh` — update smoke tests: `"gitignore": "local"` expected for fresh installs without flags

## Phase G — Documentation (after F passes)

- [ ] G1. `docs/installer-tools.md` — add `--allow-track` and `--untrack`/`--untrack-all` to flag table; update git-policy default description
- [ ] G2. `docs/adoption-guide.md` — §1, §5 flags table, §8.6 exclude block updated
- [ ] G3. `docs/architecture.md` — §6 design decisions row, §8.6 exclude block, §15 reference table
- [ ] G4. `README.md` — options list and "Key design decisions" point 1 updated

## Verification

- [ ] V1. `python -m pytest tests/installer/ -v` passes with 0 failures
- [ ] V2. `bash tests/phase8-installer.sh` passes
- [ ] V3. `bash tests/phase9-npm.sh` passes
- [ ] V4. Fresh `ai-dev init --yes` → `install.lock.json` has `"gitignore": "local"` and `.git/info/exclude` has managed block
- [ ] V5. `ai-dev init --yes --allow-track .kilo/` → `.kilo/` absent from exclude block; others present
- [ ] V6. `ai-dev init --yes --untrack-all` → every artifact `git rm --cached`'d; all in exclude block
- [ ] V7. `ai-dev update` on `gitignore: "no"` lock → exclude block NOT written
- [ ] V8. All documentation sections updated and consistent
- [ ] V9. `bash tests/phase6-docs.sh` passes
