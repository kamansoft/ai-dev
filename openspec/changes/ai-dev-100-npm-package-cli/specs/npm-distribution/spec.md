## ADDED Requirements

### Requirement: Package is globally installable via npm
The system SHALL provide an npm package named `@kamansoft/ai-dev` that a developer installs once per host machine with
`npm install -g @kamansoft/ai-dev`. After installation, the `ai-dev` command SHALL be available on the system PATH.

#### Scenario: Global install makes ai-dev available
- **WHEN** a developer runs `npm install -g @kamansoft/ai-dev` on a host with Node >= 22 and python3 >= 3.10
- **THEN** the `ai-dev` command is available on PATH and `ai-dev list-tools` exits with code 0

#### Scenario: Install fails clearly when python3 is absent
- **WHEN** `npm install -g @kamansoft/ai-dev` runs on a host with no `python3` on PATH
- **THEN** `postinstall.js` exits non-zero and prints a human-readable message naming python3 as the missing prerequisite and the minimum version required (3.10)

#### Scenario: Install fails clearly when python3 is too old
- **WHEN** `npm install -g @kamansoft/ai-dev` runs on a host with `python3` present but older than 3.10
- **THEN** `postinstall.js` exits non-zero and prints the detected version alongside the required minimum

### Requirement: Package bundles Python source as vendor snapshot
The npm package SHALL bundle the `aidev_installer` Python package and all data it needs (`agent-kit/`, `dev-tools/`,
`config/`, `VERSION`) as ordinary npm package files inside a `vendor/` directory. The bundled Python source SHALL be used
directly by the Node launcher without a pip install step.

#### Scenario: No pip or PyPI dependency at install or first run
- **WHEN** `ai-dev init` is run on a machine that has no pip, no venv, and no network access to PyPI
- **THEN** the command succeeds, rendering the project's `ai-dev/` folder from the bundled vendor snapshot

#### Scenario: vendor/ is a build artifact, not committed
- **WHEN** a developer clones the toolkit source repository
- **THEN** `dev-tools/installer/npm/vendor/` does not exist and is listed in `dev-tools/installer/npm/.gitignore`

### Requirement: Node launcher execs host python3 with PYTHONPATH
The Node launcher (`bin/ai-dev.js`) SHALL locate a usable `python3` (checking `AIDEV_PYTHON` env var first, then `python3`,
then `python`), set `PYTHONPATH` to the `vendor/` directory, and exec `python3 -m aidev_installer` passing all CLI
arguments unchanged. The launcher SHALL run with `cwd` set to the caller's working directory, never to `__dirname`.

#### Scenario: Launcher passes arguments through unchanged
- **WHEN** a developer runs `ai-dev init --tools kilo --yes`
- **THEN** the Node launcher execs `python3 -m aidev_installer init --tools kilo --yes` with `PYTHONPATH` pointing at the vendor snapshot

#### Scenario: AIDEV_PYTHON override is respected
- **WHEN** a developer sets `AIDEV_PYTHON=/usr/local/bin/python3.12` and runs `ai-dev list-tools`
- **THEN** the launcher uses `/usr/local/bin/python3.12` instead of the default `python3`

#### Scenario: Launcher exits with the same code as Python
- **WHEN** `python3 -m aidev_installer` exits with code 1 (e.g., wizard error)
- **THEN** `ai-dev` exits with code 1

### Requirement: Build step produces the vendor snapshot from source
A build script (`scripts/prepare-vendor.js`, invoked by `npm run build`) SHALL copy `agent-kit/`, the relevant
`dev-tools/` subtrees (excluding `dev-tools/installer`), `config/`, `VERSION`, and `dev-tools/installer/aidev_installer/`
into `dev-tools/installer/npm/vendor/`. The script SHALL read the version from the git tag (`git describe --tags
--exact-match`) when available, fall back to the `VERSION` file, and write the resolved version into `vendor/VERSION` and
update `package.json`'s `"version"` field before packaging.

#### Scenario: Build from a tagged commit produces a versioned vendor snapshot
- **WHEN** `npm run build` is run from a commit tagged `0.1.0`
- **THEN** `vendor/VERSION` contains `0.1.0`, `package.json`'s `"version"` field equals `0.1.0`, and `vendor/aidev_installer/` contains all Python source files

#### Scenario: Build from an untagged commit uses VERSION file as fallback
- **WHEN** `npm run build` is run from a commit with no exact tag
- **THEN** `vendor/VERSION` and `package.json`'s `"version"` are taken from the repo-root `VERSION` file

### Requirement: Node engine floor is >= 22
The package's `package.json` SHALL declare `"engines": { "node": ">=22" }`. The launcher and postinstall script SHALL use
only Node.js built-in modules available in Node 22 (`node:fs`, `node:child_process`, `node:path`).

#### Scenario: Engine field is present in published package
- **WHEN** `npm pack --dry-run` is run
- **THEN** the output confirms `package.json` contains `"engines": { "node": ">=22" }`
