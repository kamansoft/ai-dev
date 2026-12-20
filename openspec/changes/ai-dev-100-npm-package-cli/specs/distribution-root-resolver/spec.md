## ADDED Requirements

### Requirement: resolve_toolkit_root() returns a valid toolkit root
The system SHALL provide a module `aidev_installer/distroot.py` with a public function `resolve_toolkit_root() -> Path`
that returns the directory containing `agent-kit/`, `dev-tools/`, `config/`, and `VERSION`. Callers that previously called
`_toolkit_root()` in `cli.py` SHALL use `resolve_toolkit_root()` instead.

#### Scenario: Resolution succeeds from a git checkout
- **WHEN** `resolve_toolkit_root()` is called with no env override while running from a git checkout of the toolkit
- **THEN** it returns the checkout root (the directory containing `agent-kit/` and `dev-tools/` as siblings)

#### Scenario: Resolution succeeds from the npm vendor snapshot
- **WHEN** `resolve_toolkit_root()` is called with `PYTHONPATH` pointing at `vendor/` (where `agent-kit/` and `dev-tools/` are siblings of `aidev_installer/`)
- **THEN** it returns the `vendor/` directory

### Requirement: AIDEV_TOOLKIT_ROOT env var overrides resolution
When `AIDEV_TOOLKIT_ROOT` is set, `resolve_toolkit_root()` SHALL use its value as the toolkit root without walking the
filesystem. If the env value points to a directory that does not contain the required markers, it SHALL raise `WizardError`
with a clear message naming the invalid path.

#### Scenario: Env override with a valid path
- **WHEN** `AIDEV_TOOLKIT_ROOT` is set to a directory containing `agent-kit/`, `dev-tools/`, `config/`, and `VERSION`
- **THEN** `resolve_toolkit_root()` returns that directory without filesystem traversal

#### Scenario: Env override with an invalid path raises WizardError
- **WHEN** `AIDEV_TOOLKIT_ROOT` is set to a directory missing `agent-kit/`
- **THEN** `resolve_toolkit_root()` raises `WizardError` naming the path and the missing markers

### Requirement: Failure raises WizardError with actionable message
When no valid toolkit root is found through any resolution branch, `resolve_toolkit_root()` SHALL raise `WizardError`
with a message that names every path attempted and instructs the developer to set `AIDEV_TOOLKIT_ROOT`.

#### Scenario: All branches exhausted with no valid root
- **WHEN** `resolve_toolkit_root()` is called with no env override, no importlib data root, and no ancestor directory containing the required markers
- **THEN** it raises `WizardError` whose message lists every attempted path and says to set `AIDEV_TOOLKIT_ROOT`

### Requirement: importlib.resources branch is stubbed for phase 5
The module SHALL contain a branch (branch 2) that checks
`importlib.resources.files("aidev_installer") / "_data"` for the presence of the toolkit markers. This branch SHALL be
present in code (not omitted) but SHALL NOT be reachable until a `_data/` package-data directory is built by the future
PyPI packaging phase (phase 5). It SHALL be tested as "not reachable in dev mode or npm mode."

#### Scenario: importlib branch is inactive when _data/ is absent
- **WHEN** `resolve_toolkit_root()` is called in dev-mode or npm-installed mode where no `_data/` directory exists inside the installed package
- **THEN** the importlib branch is skipped and resolution continues to the sibling-layout branch

### Requirement: cli.py uses resolve_toolkit_root() exclusively
`cli.py` SHALL NOT contain the private `_toolkit_root()` function. Every call site that previously called `_toolkit_root()`
(`_install`, `_verify`, `_doctor`) SHALL call `resolve_toolkit_root()`. The public `run()` zero-arg entry point SHALL be
present in `cli.py` and call `main()`.

#### Scenario: cli.py _install uses resolve_toolkit_root
- **WHEN** `ai-dev init` is run from a valid toolkit root
- **THEN** `_install` resolves the toolkit root through `resolve_toolkit_root()` without calling `_toolkit_root()`

#### Scenario: run() raises SystemExit with main's return code
- **WHEN** `run()` is called
- **THEN** it calls `main()` and raises `SystemExit` with the integer result
