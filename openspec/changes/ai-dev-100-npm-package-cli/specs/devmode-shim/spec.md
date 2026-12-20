## ADDED Requirements

### Requirement: dev-tools/core/bin/ai-dev shim is executable and functional
The file `dev-tools/core/bin/ai-dev` SHALL exist in the toolkit source repository as an executable bash script. When run
from a toolkit git checkout, it SHALL set `PYTHONPATH` to include `dev-tools/installer/` (relative to the checkout root
derived from the script's own location) and exec `python3 -m aidev_installer` with all arguments passed through. It SHALL
NOT require the npm package to be installed.

#### Scenario: Shim runs ai-dev list-tools from a checkout
- **WHEN** a developer runs `./dev-tools/core/bin/ai-dev list-tools` from the toolkit checkout root with no npm package installed
- **THEN** the command exits 0 and prints the registered tool strategies

#### Scenario: Shim passes all arguments through
- **WHEN** `./dev-tools/core/bin/ai-dev init --tools kilo --yes --dry-run` is run from a project directory
- **THEN** `python3 -m aidev_installer init --tools kilo --yes --dry-run` is executed with `PYTHONPATH` set to the checkout's `dev-tools/installer/`

#### Scenario: Shim does not conflict with an installed npm package
- **WHEN** both the npm package is installed globally AND a contributor runs the checkout shim directly
- **WHEN** the shim is used (not the global `ai-dev` command)
- **THEN** only the checkout's Python source is used (via `PYTHONPATH`), not the npm vendor snapshot

### Requirement: Shim resolves its own toolkit root without hardcoded paths
The shim SHALL derive the toolkit checkout root from `${BASH_SOURCE[0]}` (walking up four levels: `bin/` → `core/` →
`dev-tools/` → checkout root) and SHALL NOT contain any hardcoded absolute paths.

#### Scenario: Shim works when invoked from any working directory
- **WHEN** the shim is invoked from a directory other than the toolkit checkout root
- **THEN** `PYTHONPATH` is correctly set to `<checkout>/dev-tools/installer` regardless of the caller's cwd
