## Context

`ai-dev` is a pure-Python CLI installer (~7,400 LOC, zero third-party dependencies) that renders a project-local
`ai-dev/` toolkit copy, six editor strategies, a lock file, three-way update, uninstall, drift check, and guard hooks.
Today's only entry point is `PYTHONPATH=<checkout>/dev-tools/installer python3 -m aidev_installer`, requiring a sibling
git checkout on every machine. `cli.py:_toolkit_root()` is a hardcoded four-level `parents[3]` walk that breaks the
moment the Python file is not at that exact depth inside a checkout. No `package.json`, no console-script, no shim exists.

Target state: `npm install -g @kamansoft/ai-dev` puts `ai-dev` on PATH. The package bundles all Python source and data
inside a `vendor/` snapshot. A Node launcher execs the host's `python3` against that snapshot. No PyPI dependency.

**Constraints:**
- Node >= 22, python3 >= 3.10 (already a documented prerequisite for guard hooks).
- npm package is `@kamansoft/ai-dev` under the `kamansoft` org.
- GitHub release tag is the versioning source of truth; `VERSION` file is a derived artifact.
- `distroot.py`'s dev-mode fallback must continue to work from a git checkout unchanged — no regression for toolkit
  contributors.
- Existing `--gitignore {no,local,shared}` flag and behavior are unchanged (backward compatible for all existing scripts).
- pip/PyPI is explicitly deferred (phase 5); no `pyproject.toml` created in this story.

## Goals / Non-Goals

**Goals:**
- `npm install -g @kamansoft/ai-dev` → `ai-dev` on PATH, works with no PyPI.
- `distroot.py` resolves correctly from both a git checkout and from the npm vendor snapshot, using the same code branch.
- Wizard gains two independent tracked-or-not choices (notes folder / rest of `ai-dev/`) with `.git/info/exclude`
  as the only exclusion target.
- `VERSION` becomes a generated artifact (written by the release step, never hand-edited).
- Docs updated to npm-first quick-start.

**Non-Goals:**
- PyPI / pip distribution (phase 5, separate approval).
- Vendoring a Python runtime (platform matrix too large; host python3 is already a prerequisite).
- Automated publishing (each tag, VERSION update, `npm publish` is a human-confirmed, one-time action per Golden Rule 4).
- Changing any existing wizard behavior for projects that do not opt into the new tracking flags.
- Migrating the toolkit's own historical `projects-dev-notes/<legacy-project>/` entries (phase 7, separate approval).

## Decisions

### D1 — Self-contained npm package (bundle Python source, exec host python3)

**Decision:** bundle `aidev_installer/` + data (`agent-kit/`, `dev-tools/`, `config/`, `VERSION`) inside `vendor/` as
ordinary npm package files; Node launcher sets `PYTHONPATH=vendor/` and execs the host `python3`.

**Alternatives considered:**
- *Thin npm wrapper that pip-installs from PyPI at first run* — rejected: makes npm depend on PyPI existing first;
  contradicts the developer's requirement to ship npm before PyPI.
- *Vendor a Python runtime (pyodide / embedded CPython)* — rejected: 50+ MB download, complex platform matrix, no win over
  the existing "python3 is already a prerequisite" documentation.
- *Node.js re-implementation of the installer* — rejected: 7,400 LOC Python with six strategies, three-way merge, guard
  hooks; duplication risk far outweighs any benefit.

**Why bundling works:** installer is pure stdlib, zero third-party Python deps (confirmed). `vendor/` is small
(Python source is text; data files are config/templates). `PYTHONPATH=vendor/` is sufficient to make `python3 -m
aidev_installer` find everything — no pip, no venv, no network.

### D2 — distroot.py sibling-layout branch serves both dev mode and npm vendor snapshot

**Decision:** `resolve_toolkit_root()`'s fallback branch walks up from `__file__` looking for a directory that contains
both `agent-kit` and `dev-tools` as siblings. The npm vendor snapshot is laid out so this branch finds `vendor/` exactly.
No separate "npm resolution branch" is needed in Python code.

**Why this works:** `PYTHONPATH=vendor/` puts `aidev_installer/` on the path as `vendor/aidev_installer/`. When Python
imports it, `__file__` resolves to `vendor/aidev_installer/distroot.py`. Walking up one level gives `vendor/`, which
contains `agent-kit/` and `dev-tools/` as siblings — exactly what the branch checks. This collapses two cases into one.

### D3 — Build script in Node (not Python)

**Decision:** `scripts/prepare-vendor.js` uses only Node built-in `fs` APIs (`fs.cpSync`, `fs.readFileSync`,
`fs.writeFileSync`).

**Alternative:** Python `shutil.copytree` — requires Python present to build the npm package; circular dependency for a
channel designed to minimize host prerequisites. Node is already required (it's an npm package); using it for the build
script keeps the pipeline self-sufficient.

### D4 — GitHub release tag as versioning source of truth; VERSION as derived artifact

**Decision:** a maintainer creates a tag (e.g., `0.1.0`, matching the existing no-`v`-prefix convention), then runs the
release step which: (1) reads the tag with `git describe --tags --exact-match`; (2) writes it into the repo-root `VERSION`
file and commits; (3) runs `npm run build` (which reads `VERSION` and bakes it into `vendor/VERSION` and
`package.json`); (4) `npm publish` (human-confirmed, Golden Rule 4). The repo already has exactly one tag, `0.1.0`,
matching today's `VERSION` file — the convention is already in use; this formalizes it.

**Why not read git describe at runtime:** the npm vendor snapshot has no `.git` directory; `git describe` would fail inside
an installed package. The version must be materialized into a file at build time. `VERSION` is that materialization.

### D5 — Mutual exclusivity of --gitignore and --track-* (reject, not "new flags win")

**Decision:** passing `--gitignore` together with `--track-notes` or `--track-ai-dev` raises `WizardError` immediately,
rather than silently letting the new flags override.

**Rationale:** a CI script unaware of the new flags that still passes `--gitignore local` should see an explicit error if
the invocation is now ambiguous, not have its intent silently overridden. Fail-loud matches the existing wizard principle.

### D6 — "Not tracked" uses only .git/info/exclude, never .gitignore

**Decision:** both new tracking choices, when "not tracked", write to `.git/info/exclude` exclusively. `.gitignore`
is not touched by these two new choices.

**Rationale:** `.gitignore` is itself a tracked, shared file. A pattern in `.gitignore` is visible to every clone and
collaborator even though the hidden files are not committed. The developer's correction was explicit: "excluded not
gitignored" — machine-local exclusion only.

## Risks / Trade-offs

- **[Risk] npm vendor snapshot grows stale** if `agent-kit/` or `dev-tools/` changes are not followed by an npm release.
  → Mitigation: `prepare-vendor.js` is run as part of every `npm run build` before `npm pack`/`npm publish`, so a
  publish always produces a fresh snapshot. The release checklist in `docs/packaging.md` (phase 3) makes this explicit.

- **[Risk] python3 version on host differs from what was tested** — the installer uses only stdlib (3.10+); no
  third-party dependency can introduce a version-specific assumption. `postinstall.js` checks the floor at install time.
  → Mitigation: `tests/phase9-npm.sh` exercises multiple `python3` point releases.

- **[Risk] .git/info/exclude not idempotent across multiple init runs** — the existing `_replace_managed_block` machinery
  already handles idempotent, region-delimited rewrites of this file for the `--gitignore local` case. Reusing it for the
  new tracking choices inherits that idempotency.
  → No additional risk beyond what today's `local` mode already has.

- **[Trade-off] npm-only for now; Python-first developers may not look on npm for a Python CLI** — intentional, developer-
  directed sequencing (developer's explicit preference). PyPI channel deferred to phase 5. Noted in the plan as an
  observation, not an oversight.

## Migration Plan

No migration is needed for projects already managed by `ai-dev`:
- `distroot.py`'s dev-mode fallback branch resolves to the same checkout root as today's `_toolkit_root()`.
- Both new tracking flags default to "tracked" (`yes`) when unset, reproducing today's behavior exactly.
- The `--gitignore` flag and all existing wizard behavior are unchanged.
- Phase 7 (separate approval) handles the toolkit's own pre-CLI `projects-dev-notes/<legacy>/` entries.

Release steps (each requires human confirmation per Golden Rule 4):
1. Create git tag (e.g. `0.1.0`) on the target commit.
2. Run release script: reads tag, writes `VERSION`, commits.
3. `npm run build` (runs `prepare-vendor.js`, bakes version).
4. `npm pack --dry-run` — inspect tarball; verify `VERSION`, `package.json` version, and tag agree.
5. `npm publish --access public` (explicit, one-time confirmation).

Rollback: `npm unpublish @kamansoft/ai-dev@<version>` (within the npm 72-hour window); revert the `VERSION` commit.

## Open Questions

- **Q-D (resolved):** GitHub release tag is the source of truth for versioning. `VERSION` file is derived.
- **Q-E (resolved):** flag names are `--track-notes` / `--track-ai-dev`; mutual-exclusivity with `--gitignore` raises
  `WizardError`.
- **Q-phase5:** when PyPI is built (phase 5, separate approval), `distroot.py`'s `importlib.resources` branch 2 is
  activated and `pyproject.toml` added. No decision needed now.
