# Packaging and release flow

`ai-dev` ships as the npm package `@kamansoft/ai-dev`. pip/PyPI is deferred to phase 5 and is not part of this release.

## Source of truth: versioning

The git tag is the versioning source of truth. `VERSION` is a derived artifact written into the npm package by `scripts/prepare-vendor.js`
from `git describe --tags` (or from a `VERSION` file in the checkout). `package.json`'s `"version"` field must agree with the tag before any
publish step; a mismatch fails loudly (see section 8.5).

## Package layout

The package lives in `dev-tools/installer/npm/`:

| File | Purpose |
|---|---|
| `package.json` | `@kamansoft/ai-dev`, Node `>=22`, `bin/ai-dev.js`, `postinstall`, `prepare` build step |
| `bin/ai-dev.js` | npm launcher: spawns host `python3` with `PYTHONPATH` pointing at `vendor/aidev_installer` |
| `postinstall.js` | confirms `python3 >= 3.10` is present on the host |
| `scripts/prepare-vendor.js` | builds the `vendor/` snapshot from a git tag / `VERSION` |
| `.gitignore` | ignores `vendor/` (it is a build artifact, not source) |

The `vendor/` snapshot contains the Python implementation (`aidev_installer/`), the `agent-kit/`, `dev-tools/`, `config/` directories and
`VERSION` — everything the CLI needs to render tool-native configuration inside a project. Nothing outside `vendor/` and nothing from `.git/`
is included.

## Release flow

1. Create a git tag (e.g. `v1.0.0`).
2. Run the release script to sync `VERSION` from the tag.
3. `npm run build` — runs `scripts/prepare-vendor.js` to regenerate `vendor/`.
4. `npm pack --dry-run` — inspect the tarball checklist (section 8.2).
5. `npm publish` — **human-confirmed, one-time per release** (Golden Rule 4). Do not automate.

A placeholder section for the future pip/PyPI release procedure is left below; it is intentionally empty until phase 5.

### pip / PyPI (deferred, phase 5)

Not implemented. When phase 5 ships, add:

- `pyproject.toml` / `setup.py` for the Python package.
- An `importlib.resources`-based data-root branch in `distroot.py` (currently deferred).
- `twine` upload to PyPI, gated by human confirmation.

## Verification before publish

Assert `VERSION` file content, `package.json`'s `"version"` field, and the git tag all agree. A mismatch fails loudly.
