## Why

The `ai-dev` installer cannot be installed as a standalone command today — every project must have a sibling git clone of
this toolkit on the machine and reach it by absolute path or symlink. This prevents the natural workflow of "install once
globally, run `ai-dev init` in any project" and conflates the toolkit source tree with the runtime copy that belongs
per-project. Shipping `ai-dev` as an npm global package removes the checkout dependency, makes each project own its full
`ai-dev/` copy, and adds two new wizard options (per developer requirement) that let contributors choose whether the notes
folder and the runtime folder should each be git-tracked or locally-excluded.

## What Changes

- **New**: `dev-tools/installer/aidev_installer/distroot.py` — replaces the hardcoded `Path(__file__).parents[3]` root
  resolution in `cli.py` with a three-branch resolver (env override → sibling/vendor-layout → importlib.resources stub)
  that works both from a git checkout and from the npm-installed vendor snapshot.
- **Modified**: `dev-tools/installer/aidev_installer/cli.py` — three `_toolkit_root()` call sites replaced with
  `resolve_toolkit_root()`, the private function deleted, and a new zero-arg `run()` entry point added (reserved for the
  later PyPI console-script).
- **New**: `dev-tools/core/bin/ai-dev` — dev-mode bash shim (sets `PYTHONPATH`, execs `python3 -m aidev_installer`);
  closes the gap between docs referencing this file and it not existing on disk.
- **New**: `dev-tools/installer/npm/` package — `package.json` (`@kamansoft/ai-dev`, Node `>=22`), `bin/ai-dev.js` (Node
  launcher that execs host `python3` against the bundled vendor snapshot), `postinstall.js` (checks `python3 >= 3.10` at
  install time), `scripts/prepare-vendor.js` (build step: copies `agent-kit/`, `dev-tools/`, `config/`, `VERSION`,
  `aidev_installer/` into `vendor/`), `.gitignore` (excludes `vendor/` from the repo).
- **New**: `tests/phase9-npm.sh` — installed-distribution test suite mirroring `phase8-installer.sh` but running every
  scenario through the globally npm-installed `ai-dev` command in a scratch container with no checkout on `PYTHONPATH`.
- **Modified**: `dev-tools/installer/aidev_installer/wizard.py` — two new independent tracked-or-not wizard prompts: one
  for the notes folder (`ai-dev/projects-dev-notes/<project>/`), one for the rest of `ai-dev/`. Both default to tracked
  (today's behavior unchanged). "Not tracked" always writes to `.git/info/exclude`, never `.gitignore`.
- **Modified**: `dev-tools/installer/aidev_installer/context.py` / `WizardConfig` — two new optional fields
  (`--track-notes`, `--track-ai-dev`), defaulting to `None` (ask interactively or inherit from lock).
- **Modified**: `dev-tools/installer/aidev_installer/lock.py` / `InstallLock` — two new persisted fields so `update` and
  `verify` re-apply the tracked-or-not choices without re-asking.
- **Modified**: `agent-kit/model/runtime.json` — `notes.git` changes from the hardcoded `"keep"` to a value that the
  installer applies dynamically per the new wizard choice; no schema break for projects that do not opt in.
- **New**: docs — `docs/packaging.md` (release flow: tag → sync `VERSION` → `npm run build` → `npm publish`);
  `README.md`, `docs/architecture.md`, `docs/adoption-guide.md` updated to npm-first quick-start; `docs/glossary.md`
  gains *distribution root*, *dev-mode toolkit root*, *npm launcher*, *vendor snapshot*.
- **Versioning**: GitHub release tag is the source of truth; `VERSION` file is a derived artifact written by the release
  step, never hand-bumped; `package.json`'s `"version"` is generated from `VERSION` at `npm run build` time.
- pip/PyPI distribution is **deferred** (phase 5, separate approval after npm is live). No `pyproject.toml` created yet.

## Capabilities

### New Capabilities

- `npm-distribution`: Self-contained npm package (`@kamansoft/ai-dev`) that bundles the Python installer source as a
  vendor snapshot and uses a Node launcher to exec the host's `python3`; installs globally via `npm install -g`; ships
  first before any PyPI channel.
- `distribution-root-resolver`: `distroot.py` module with `resolve_toolkit_root()` — env override, sibling/vendor-layout
  fallback (serves both git checkout and npm vendor snapshot), and an `importlib.resources` stub for the later PyPI
  channel; replaces the hardcoded `parents[3]` walk in `cli.py`.
- `devmode-shim`: `dev-tools/core/bin/ai-dev` bash shim for toolkit contributors running from a checkout without
  installing the package.
- `git-tracking-choice`: Two new independent wizard prompts (`--track-notes`, `--track-ai-dev`) letting each project
  choose whether its notes folder and its `ai-dev/` runtime folder are git-tracked or locally git-excluded; "not tracked"
  always uses `.git/info/exclude`, never `.gitignore`; persisted in the install lock.

### Modified Capabilities

<!-- No existing spec-level requirement changes beyond what is captured as new capabilities above.
     The wizard's existing --gitignore flag and its local/shared/no behavior are unchanged. -->

## Impact

- **`dev-tools/installer/aidev_installer/`**: `cli.py` (call sites, new `run()`), `distroot.py` (new), `wizard.py`
  (two new prompts, `apply_gitignore_policy` split), `context.py` / `WizardConfig` (two new fields), `lock.py` /
  `InstallLock` (two new persisted fields).
- **`dev-tools/installer/npm/`**: entire new directory (new npm package); `vendor/` is git-ignored, rebuilt by
  `npm run build`.
- **`dev-tools/core/bin/ai-dev`**: new file, closes a documentation gap.
- **`agent-kit/model/runtime.json`**: `notes.git` field changes from static `"keep"` to installer-driven.
- **`VERSION`**: remains on disk but is now a derived artifact, written by the release step, not hand-edited.
- **`tests/phase9-npm.sh`**: new test suite, requires Docker + a scratch container with `python3 >= 3.10` and npm `>=22`.
- **Docs**: `README.md`, `docs/architecture.md`, `docs/adoption-guide.md`, `docs/glossary.md` (updated);
  `docs/packaging.md` (new).
- **No breaking change** to existing projects already managed by `ai-dev`: the `--gitignore` flag and all existing wizard
  behavior default to their current values; both new flags default to "tracked" (today's behavior); `distroot.py`'s
  dev-mode fallback branch resolves to the same checkout root as today's hardcoded `parents[3]`.
