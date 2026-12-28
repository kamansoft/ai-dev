# Spec: allow-track

## Capability

`--allow-track <path>` (repeatable, prefix-matched) removes specific installed artifact paths or folder prefixes from the exclude block.
Allowed paths are stored in `install.lock.json` and re-applied on `ai-dev update`.

## Requirements

- **R2.1**: `--allow-track <path>` accepts one or more paths via repeatable flag (e.g. `--allow-track .claude/agents --allow-track .kilo/`).
- **R2.2**: Paths are matched as prefixes against the artifact list in the lock (e.g. `.claude/` removes all `.claude/...` artifacts from the block).
- **R2.3**: Allowed paths are stored in `install.lock.json` under `allow_track` and re-applied on `update`.
- **R2.4**: `--allow-track` is accepted by `init` and `update`.
- **R2.5**: `--allow-track` is mutually exclusive with `--gitignore`.
- **R2.6**: Prefix matching is exact-prefix: `.kilo` does NOT match `.kilo-extra/foo`; `.kilo/` matches `.kilo/anything`.
- **R2.7**: Paths not matching any `allow_track` prefix remain in the exclude block.

## Test Scenarios

- `allow_track=(".claude/",)` omits `.claude/agents/foo.md` from exclude block; all other artifacts still excluded.
- `allow_track=(".kilo/", ".claude/")` omits all matching paths.
- `allow_track=()` excludes everything (new default).
- Path that doesn't match any prefix is still excluded.
- Prefix matching is exact-prefix: `".kilo"` does NOT match `.kilo-extra/foo`.
