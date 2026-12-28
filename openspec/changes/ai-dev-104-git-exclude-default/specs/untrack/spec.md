# Spec: untrack

## Capability

`--untrack <path>` (repeatable) runs `git rm --cached` on a known installed artifact and adds it to the exclude block.
Confirmation-gated unless `--yes`; skipped in dry-run mode.

## Requirements

- **R3.1**: `--untrack <path>` accepts one or more paths via repeatable flag.
- **R3.2**: The path must be an installed artifact known to `lock.artifacts`. Unknown paths are rejected with `WizardError`.
- **R3.3**: Runs `git rm --cached <path>` on the path; file remains on disk.
- **R3.4**: After `git rm --cached`, the path is added to the exclude block (not in `allow_track`, so default local-exclude covers it).
- **R3.5**: Already-untracked path (`git rm --cached` exits non-zero / "did not match") is treated as a no-op with informational message.
- **R3.6**: Directory prefix (e.g. `.claude/`) uses `git rm --cached -r <path>`.
- **R3.7**: Confirmation-gated unless `--yes` is passed: `"Untrack these files from git? [y/N]: "`. Abort on `n`.
- **R3.8**: Not applied during dry-run mode (prints what would be untracked, does not call `git rm --cached`).
- **R3.9**: `--untrack` is accepted by `init` and `update`.
- **R3.10**: `--untrack` is mutually exclusive with `--gitignore`.

## Test Scenarios

- `--untrack` path not in lock artifacts raises `WizardError`.
- `--untrack` path in lock → `git rm --cached` called; path in exclude block after.
- `--untrack` on already-untracked path → no error, informational message.
- `--dry-run --untrack .github/foo` → shows what would be untracked, does NOT call `git rm --cached`.
- `--untrack` without `--yes` in non-interactive mode shows prompt and respects `n` (abort).
- `--untrack --yes` skips confirmation.
