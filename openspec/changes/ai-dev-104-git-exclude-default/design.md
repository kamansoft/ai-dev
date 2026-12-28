## Context

The `ai-dev` installer renders project-local artifacts and currently defaults to committing them all (`gitignore: "no"`).
The installer already has a partial tracking system (`--gitignore`, `--track-notes`, `--track-ai-dev`, `apply_gitignore_policy`,
`apply_tracking_policy`, `InstallLock.gitignore`/`track_notes`/`track_ai_dev`) but no default-exclusion behavior and no
selective path whitelisting or bulk untrack capability.

Target state: `ai-dev init --yes` excludes all installed files via `.git/info/exclude` by default; `--allow-track` whitelists
specific paths; `--untrack` removes individual tracked files; `--untrack-all` removes all installed files at once.

## Goals / Non-Goals

**Goals:**
- Default `gitignore` changes from `"no"` to `"local"` for fresh installs (breaking change; existing locks preserved on `update`)
- `--allow-track <path>` (repeatable, prefix-matched) subtracts matching paths from the exclude block
- `--untrack <path>` (repeatable) runs `git rm --cached` on known artifact paths, then excludes them
- `--untrack-all` runs `git rm --cached` on every artifact path in the lock in one shot
- `.gitignore` is never modified by any new tracking choice — invariant preserved
- `--gitignore` is mutually exclusive with `--allow-track`/`--untrack`/`--untrack-all`
- `--untrack`/`--untrack-all` are confirmation-gated unless `--yes`; skipped in dry-run mode

**Non-Goals:**
- Changing `.gitignore` (shared, committed file) — remains untouched
- Changing `--track-notes`/`--track-ai-dev` behavior — they remain operational alongside the new flags
- Changing `--gitignore` behavior — legacy flags work exactly as before

## Decisions

### D1 — New default: `gitignore: "local"` for fresh installs

**Decision:** `_select_gitignore` returns `"local"` instead of `"no"` when `old_lock is None`.

**Rationale:** Makes "git-exclude all installed files" the default. `--gitignore=no` opts into committing; `--allow-track` whitelists specific paths.

**Backward compatibility:** Existing locks with `gitignore: "no"` are reused on `update` — no breakage.

### D2 — `allow_track` whitelist with prefix matching

**Decision:** Add `allow_track: tuple[str, ...]` to `InstallLock`. Exclude block = `{all artifact paths} - {paths matching any allow_track prefix}`.

**Rationale:** Prefix matching covers use cases like `.claude/agents/` (all Claude agents) and `.kilo/` (all Kilo files). Exact prefix: `.claude/` does not match `.claude-other/`.

### D3 — `--untrack` runs `git rm --cached` + lock update

**Decision:** For each path: validate against `lock.artifacts`, run `git rm --cached`, remove from `allow_track` (so next exclude-block write includes it). File stays on disk.

**Rationale:** Only ai-dev-owned artifacts can be untracked. Already-untracked paths are no-ops. Confirmation-gated unless `--yes`; skipped in dry-run.

### D4 — Mutual exclusivity

**Decision:** `--gitignore` + `--allow-track`/`--untrack`/`--untrack-all` raises `WizardError`.

**Rationale:** `--gitignore=local`/`shared`/`no` write or remove the exclude block globally; selective tracking conflicts with that.

### D5 — `--untrack-all` is a one-shot flag, not stored

**Decision:** `--untrack-all` is not persisted in the lock. Future `update` runs keep everything excluded because the default is `gitignore: "local"` with empty `allow_track`.

**Rationale:** It's an operational convenience, not a persistent preference.

## Risks / Trade-offs

| Risk | Mitigation |
|------|------------|
| Breaking change to default | Existing locks preserved; document clearly in release notes |
| `git rm --cached` on untracked file | Caught, treated as no-op with informational message |
| `--allow-track` prefix too broad | Exact prefix match; trailing slash required for directory matching |
| Many existing tests assert `gitignore="no"` | Phase F enumerates and updates all affected tests |

## Migration Plan

No migration needed. Existing projects with `gitignore: "no"` in their lock keep that value on `update`. New installs get `gitignore: "local"` by default.

## Open Questions

None identified.
