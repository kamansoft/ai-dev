# Spec: git-exclude-default

## Capability

All installed files are git-excluded by default via `.git/info/exclude` (machine-local, never committed, `.gitignore` never touched).
Default changes from `gitignore: "no"` to `gitignore: "local"` on fresh installs.

## Requirements

- **R1.1**: After `ai-dev init` or `ai-dev update` on a fresh install (no existing lock), all rendered artifact paths are written to the managed block in `.git/info/exclude`.
- **R1.2**: Excluded files are not tracked (not in the git index) and not in `.gitignore` (shared file is never touched).
- **R1.3**: The default `gitignore` mode for fresh installs is `"local"` (previously `"no"`).
- **R1.4**: Existing installs with `gitignore: "no"` in their lock preserve that value on `update` (no breakage).
- **R1.5**: `--gitignore=no` explicitly opts into committing all artifacts (override of the new default).
- **R1.6**: `--gitignore=local` is equivalent to the new default (redundant but still accepted).
- **R1.7**: The managed block is delimited by `# >>> ai-dev:installed … >>>` / `# <<< ai-dev:installed <<<` and is written idempotently.

## Test Scenarios

- Fresh `ai-dev init --yes` → `install.lock.json` has `"gitignore": "local"`; `.git/info/exclude` has managed block covering all artifacts.
- `ai-dev update` with existing lock `gitignore: "no"` → value preserved as `"no"`, no exclude block written.
- `ai-dev init --yes --gitignore=no` → `gitignore: "no"` (explicit override works).
