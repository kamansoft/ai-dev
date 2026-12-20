## 1. Distribution Root Resolver (distroot.py)

- [x] 1.1 Create `dev-tools/installer/aidev_installer/distroot.py` with `resolve_toolkit_root()` implementing three branches: (1) `AIDEV_TOOLKIT_ROOT` env override, (2) `importlib.resources` stub (inactive until `_data/` exists), (3) sibling-layout walk-up from `__file__`
- [x] 1.2 Add `_is_valid_toolkit_root(candidate: Path) -> bool` helper checking for `agent-kit`, `dev-tools`, `config`, and `VERSION` as siblings
- [x] 1.3 Ensure the `AIDEV_TOOLKIT_ROOT` branch raises `WizardError` with the invalid path when the env value does not satisfy `_is_valid_toolkit_root`
- [x] 1.4 Ensure the failure path raises `WizardError` listing every attempted path and instructing the developer to set `AIDEV_TOOLKIT_ROOT`
- [x] 1.5 Write unit tests for: (a) dev-mode / checkout resolution, (b) env override valid, (c) env override invalid raises WizardError, (d) sibling-layout from vendor/-style directory, (e) all branches exhausted raises WizardError with actionable message, (f) importlib branch is inactive when no `_data/` present

## 2. cli.py Refactor

- [x] 2.1 Add `from .distroot import resolve_toolkit_root` import to `cli.py`
- [x] 2.2 Replace `toolkit_root = _toolkit_root()` in `_install` with `resolve_toolkit_root()`
- [x] 2.3 Replace `toolkit_root = _toolkit_root()` in `_verify` with `resolve_toolkit_root()`
- [x] 2.4 Replace `toolkit_root = _toolkit_root()` in `_doctor` with `resolve_toolkit_root()`
- [x] 2.5 Delete the private `_toolkit_root()` function from `cli.py`
- [x] 2.6 Add `run()` zero-arg entry point: `def run() -> None: raise SystemExit(main())`
- [x] 2.7 Verify `tests/phase8-installer.sh` still passes after the refactor (dev-mode fallback branch must resolve the checkout root correctly)

## 3. Dev-mode Shim

- [x] 3.1 Create `dev-tools/core/bin/ai-dev` as an executable bash script that sets `PYTHONPATH` to `<checkout>/dev-tools/installer` (derived from `${BASH_SOURCE[0]}` walking up 4 levels) and execs `python3 -m aidev_installer "$@"`
- [x] 3.2 Set the file executable (`chmod +x`)
- [x] 3.3 Verify `./dev-tools/core/bin/ai-dev list-tools` exits 0 from the checkout root
- [x] 3.4 Verify the shim works when invoked from an arbitrary working directory (not the checkout root)

## 4. npm Package Scaffolding

- [x] 4.1 Create `dev-tools/installer/npm/package.json` with: `"name": "@kamansoft/ai-dev"`, `"version"` placeholder, `"bin": { "ai-dev": "bin/ai-dev.js" }`, `"engines": { "node": ">=22" }`, `"scripts": { "build": "node scripts/prepare-vendor.js" }`, `"files": ["bin/", "vendor/", "postinstall.js"]`, `"scripts": { ..., "postinstall": "node postinstall.js" }`
- [x] 4.2 Create `dev-tools/installer/npm/bin/ai-dev.js` (Node launcher): locate python3 (checking `AIDEV_PYTHON`, then `python3`, then `python`), verify >= 3.10, set `PYTHONPATH=<packageDir>/vendor`, `spawnSync` `python3 -m aidev_installer` with `stdio: "inherit"`, `cwd: process.cwd()`, exit with the child's status code
- [x] 4.3 Create `dev-tools/installer/npm/postinstall.js`: same python3 discovery and version check as the launcher; exit non-zero with a human-readable message if python3 is absent or too old; exit 0 silently if check passes
- [x] 4.4 Create `dev-tools/installer/npm/scripts/prepare-vendor.js`: (a) read version from `git describe --tags --exact-match`, fall back to repo-root `VERSION` file; (b) clean and re-create `vendor/` directory; (c) copy `agent-kit/`, `dev-tools/core/`, `dev-tools/data/`, `dev-tools/vector/`, `dev-tools/workbench/`, `config/`, `VERSION`, `dev-tools/installer/aidev_installer/` into `vendor/`; (d) write resolved version into `vendor/VERSION`; (e) update `package.json`'s `"version"` field with the resolved version
- [x] 4.5 Create `dev-tools/installer/npm/.gitignore` with entry `vendor/`
- [x] 4.6 Run `npm run build` from `dev-tools/installer/npm/` and verify `vendor/` is populated with all expected directories and files
- [x] 4.7 Run `npm pack --dry-run` from `dev-tools/installer/npm/` and verify the tarball includes `bin/ai-dev.js`, `postinstall.js`, and `vendor/` contents but not any source outside `vendor/`

## 5. npm End-to-End Verification (phase9-npm.sh)

- [x] 5.1 Create `tests/phase9-npm.sh` mirroring `phase8-installer.sh` structure: set up a scratch directory with no checkout on `PYTHONPATH` and no `AIDEV_TOOLKIT_ROOT` set
- [x] 5.2 Add test: `npm pack` the built tarball and globally install it in the scratch environment (simulating a machine with only node + python3, no ai-dev checkout)
- [x] 5.3 Add test scenario: `ai-dev list-tools` exits 0 through the npm-installed launcher
- [x] 5.4 Add test scenario: `ai-dev init --tools kilo --yes` runs and renders a project `ai-dev/` folder from the vendor snapshot
- [x] 5.5 Add test scenario: `ai-dev update` succeeds on the project initialized in 5.4
- [x] 5.6 Add test scenario: `ai-dev verify` exits 0 (no drift) on the project from 5.4
- [x] 5.7 Add test scenario: `ai-dev uninstall` removes the installed artifacts
- [x] 5.8 Add two-project independence test: initialize two separate project fixtures from the same globally-installed package; assert their rendered `ai-dev/` copies (`ai-dev/VERSION`, `ai-dev/install.lock.json`) are fully independent project-local paths

## 6. Git Tracking Choice Wizard (phase 2a)

- [x] 6.1 Add `track_notes: bool | None = None` and `track_ai_dev: bool | None = None` fields to `WizardConfig` in `wizard.py`
- [x] 6.2 Add `--track-notes {yes,no}` and `--track-ai-dev {yes,no}` optional CLI arguments to `build_parser()` in `cli.py`; map `yes`→`True`, `no`→`False`, absent→`None`
- [x] 6.3 Add mutual-exclusivity check in `_install` / `_verify`: if `--gitignore` is supplied together with either `--track-notes` or `--track-ai-dev`, raise `WizardError` naming the conflicting flags
- [x] 6.4 Add `_select_tracking` function in `wizard.py` that: returns stored lock values on `update` (if no override flags given); honors `--track-notes`/`--track-ai-dev` flags; defaults both to tracked when unset (fresh init keeps today's behavior unchanged, no new interactive prompt so existing wizard flows are unaffected)
- [x] 6.5 Integrate `_select_tracking` into the wizard's main selection flow after `_select_gitignore`
- [x] 6.6 Split `apply_gitignore_policy` (or add sibling function `apply_tracking_policy`) to compute two separate pattern sets: (a) notes folder path only, (b) all rendered artifact paths excluding the notes folder; write each independently into the managed block of `.git/info/exclude`; never write to `.gitignore`
- [x] 6.7 Add `track_notes: bool = True` and `track_ai_dev: bool = True` fields to `InstallLock` (defaults preserve today's behavior); ensure they are written to and read from `install.lock.json`
- [x] 6.8 Write unit tests for all four combinations (tracked/tracked, tracked/not, not/tracked, not/not): assert `.git/info/exclude` gets exactly the expected entries and `.gitignore` is NOT written to by the new tracking logic
- [x] 6.9 Write regression test: `ai-dev init --yes` with no tracking flags defaults both to tracked (no exclude entries written, matches today's behavior)
- [x] 6.10 Write regression test: `--gitignore local --yes` alone still works exactly as before (unchanged `local` mode behavior)
- [x] 6.11 Write regression test: `--gitignore local --track-notes no` raises `WizardError`

## 7. Documentation

- [x] 7.1 Update `README.md` quick-start steps to npm-first: `npm install -g @kamansoft/ai-dev`, `ai-dev init`, `./ai-dev/dev-tools/core/bin/install.sh`; keep checkout-based path as a secondary labeled section for toolkit contributors
- [x] 7.2 Update `docs/architecture.md` section 8: prose references npm-install → `ai-dev init` as the primary path; added subsection 8.8 for the dev-mode checkout path for contributors
- [x] 7.3 Update `docs/adoption-guide.md` with npm-first step-by-step for a first-time user; checkout path kept as a contributor note
- [x] 7.4 Create `docs/packaging.md` with the release flow: (1) create git tag, (2) run release script syncing `VERSION`, (3) `npm run build`, (4) `npm pack --dry-run` inspection checklist, (5) `npm publish` (explicitly marked as human-confirmed, one-time per Golden Rule 4); placeholder section for the future PyPI release procedure
- [x] 7.5 Update `docs/glossary.md` with entries for: *distribution root*, *dev-mode toolkit root*, *npm launcher*, *vendor snapshot*
- [x] 7.6 Add a note to `docs/architecture.md` section 4.5 distinguishing the toolkit's own `projects-dev-notes/ai-dev/` from every installed project's `projects-dev-notes/<project>/`

## 8. Verification and Release Dry Run (phase 4)

- [x] 8.1 Run `tests/check-isolation.sh` and all `tests/phase*.sh` (phases 1–9); confirm zero regressions
- [x] 8.2 Run `npm pack` from `dev-tools/installer/npm/`; inspect the tarball with `tar -tzf` and verify: `bin/ai-dev.js`, `postinstall.js`, `vendor/aidev_installer/`, `vendor/agent-kit/`, `vendor/dev-tools/`, `vendor/config/`, `vendor/VERSION` are present; no `.git/` or source outside `vendor/` is included
- [x] 8.3 Globally install the tarball in a scratch container (python3 >= 3.10 present, no ai-dev checkout, no PYTHONPATH); run `ai-dev list-tools` and `ai-dev init --tools kilo --yes` on a sample project; assert both succeed
- [x] 8.4 Repeat 8.3 with two different python3 point releases (e.g., 3.10 and 3.12) to catch any version-specific assumption
- [x] 8.5 Assert `VERSION` file content, `package.json`'s `"version"` field, and the git tag all agree before any publish step; mismatch fails loudly
- [x] 8.6 Log all verification runs in `projects-dev-notes/ai-dev/AI-DEV-100/logs/` with command, output, and pass/fail per Golden Rule 2
