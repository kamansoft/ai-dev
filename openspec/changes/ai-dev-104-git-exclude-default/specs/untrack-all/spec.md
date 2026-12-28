# Spec: untrack-all

## Capability

`--untrack-all` (flag, no path argument) runs `git rm --cached` on every installed artifact path in the lock in a single invocation,
then excludes them all. Confirmation-gated unless `--yes`; skipped in dry-run mode. Not stored as a persistent lock field.

## Requirements

- **R4.1**: `--untrack-all` is a flag (takes no path argument).
- **R4.2**: Runs `git rm --cached` on every artifact path in `lock.artifacts`.
- **R4.3**: Paths not currently tracked are treated as no-ops (already untracked — informational only).
- **R4.4**: After untracking, all artifacts are added to the exclude block (empty `allow_track` → default local-exclude covers all).
- **R4.5**: Confirmation-gated unless `--yes` is passed: `"Untrack all ai-dev-installed files from git? [y/N]: "`.
- **R4.6**: Not applied during dry-run mode (prints what would be untracked, does not call `git rm --cached`).
- **R4.7**: Accepted by `init` and `update`.
- **R4.8**: Mutually exclusive with `--gitignore`.
- **R4.9**: Not stored as a persistent lock field — one-shot action. Future `update` runs keep everything excluded because default is `gitignore: "local"` with empty `allow_track`.

## Test Scenarios

- `--untrack-all` untracks all artifact paths in the lock (mock `git rm --cached` called for each).
- `--untrack-all` with `--yes` skips confirmation; without `--yes` in non-interactive mode prompts and aborts on `n`.
- `--dry-run --untrack-all` prints what would be untracked, does NOT call `git rm --cached`.
- `--gitignore local --untrack-all` raises `WizardError`.
- `--untrack-all` on already-untracked paths → no error, informational message.
