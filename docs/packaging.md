# Packaging and release flow

This guide explains how a maintainer prepares and publishes `@kamansoft/ai-dev`. The npm launcher runs the bundled Python installer; pip/PyPI distribution is not implemented.

## Players and prerequisites

- **Maintainer:** approves the release version and every remote write; performs npm login and two-factor authentication (2FA) privately.
- **Builder:** `dev-tools/installer/npm/scripts/prepare-vendor.js`, invoked by `npm run build` and npm's `prepack` lifecycle.
- **npm registry:** `https://registry.npmjs.org/`, public destination under the `kamansoft` scope.
- **Docker:** runs builds, checks and publishing commands. Source builds require Git and Node 22+; installation/CLI smoke tests also require Bash and Python 3.10+.

Run source-build commands below **inside a Docker toolchain container**, from the repository root or the indicated package directory. Do not mount home directories, npm configuration or credentials into agent-run validation containers.

## Version contract

The root `VERSION` and `dev-tools/installer/npm/package.json` must contain the same valid semantic version. Any semantic-version tag exactly on HEAD must agree too. Both `v1.0.0` and `1.0.0` are accepted. Conflicting tags fail the build.

The builder validates versions; it does **not** bump the manifest, rewrite root VERSION or create tags. Untagged local builds are allowed for testing. In automated releases, semantic-release calculates the version and its prepare hook stamps root VERSION and the npm manifest in the **disposable CI workspace** before prepack runs. The bundled vendor/VERSION therefore matches the npm/GitHub release.

Checked-in version files are the development baseline, initially `1.0.0`, not a promise to contain the latest CI-generated patch. Git release tags and public npm metadata are authoritative for released versions. No bot version-sync commits are pushed to main; this avoids recursive releases and protected-branch bypasses. Validation of an already-tagged revision stamps its exact tag before packing, so completed workflow reruns remain valid. Never reuse a published name/version.

## Distribution boundary

The package lives in `dev-tools/installer/npm/`.

- `bin/ai-dev.js` finds Python and invokes `aidev_installer` from `vendor/`.
- `postinstall.js` checks that Python 3.10+ is installed.
- `vendor/` contains selected **Git-tracked** toolkit roots, templates, Python implementation, public configuration and VERSION.
- Package-root `README.md` and `LICENSE` are generated from the repository root.
- `publishConfig` declares public visibility and the npm registry.

Recent npm versions can require explicit install-script consent and warn about `allowScripts`. Follow the npm client's package-specific consent instructions if you want the postinstall prerequisite check to run. Do not enable scripts globally for every package. The launcher independently checks Python on every invocation, so it still reports a missing interpreter if install scripts were skipped.

New source assets must be tracked before they can ship. Local state, local overrides, environment-state directories, caches and dependencies are excluded before their contents are opened. Selected credential-shaped filenames, symlinks (including parent-directory symlinks), missing files and non-regular inputs cause failure. Git tracking is an inventory, not a secret scanner: maintainers must still review all intended public source.

Every pack rebuilds generated output. Do not use `--ignore-scripts` or disable lifecycle scripts when preparing a release from source. Concurrent builds in one directory are unsupported; use an isolated scratch checkout. Do not publish old vendor output from a developer checkout.

## Local verification

Use an isolated checkout containing only reviewed tracked inputs, not a recursive copy of local directories. Keep scratch data and evidence under the active story's `tmp/` and `logs/`.

Inside the Docker container, set `AIDEV_TEST_TMP` to that story's scratch directory, then run:

```bash
node --check dev-tools/installer/npm/scripts/prepare-vendor.js
node --check tests/npm-package.test.cjs
node --test tests/npm-package.test.cjs
bash tests/phase8-installer.sh
bash tests/phase9-npm.sh
```

The package test uses Node's built-in runner and synthetic Git fixtures. Phase 8 verifies the source installer; Phase 9 packs and installs the npm tarball and exercises init, verify, plan, update, independent project copies and uninstall.

Build the final candidate from the npm package directory, still inside Docker:

```bash
cd dev-tools/installer/npm
npm run build
npm pack --dry-run --json
npm pack --json --pack-destination "$RELEASE_DIR"
```

`RELEASE_DIR` must be an existing story-local artifact directory. Preserve the resulting tarball and JSON inventory. Confirm README, LICENSE, launcher, postinstall, Python package, runtime/templates and matching VERSION exist; confirm no credentials, state, local overrides, Python caches or Git metadata ship. Install that exact tarball in a fresh isolated container and verify CLI behaviour. Do not claim a local candidate is published.

## Manual publication: private maintainer action

**Stop for explicit human approval before uploading or publishing.** Agents must not read, copy or manage npm credentials. The maintainer uses a separate interactive Docker container with only the validated artifact directory mounted read-only. Login can store credentials in the container's ephemeral home, never in the mounted release directory.

Inside that maintainer-only container:

```bash
npm login --auth-type=web --registry=https://registry.npmjs.org/
npm whoami --registry=https://registry.npmjs.org/
npm publish ./kamansoft-ai-dev-1.0.0.tgz --access public --registry=https://registry.npmjs.org/
npm view @kamansoft/ai-dev version dist-tags --registry=https://registry.npmjs.org/
```

The filename is an example for version `1.0.0`; use the exact validated version. Open the login URL privately in your browser and complete 2FA. Publishing the tarball uploads the validated artifact rather than rebuilding from a potentially changed checkout.

The first successful publish creates the package; there is no normal dashboard tarball-upload step. Verify [the public page](https://www.npmjs.com/package/@kamansoft/ai-dev) and [Kamansoft packages](https://www.npmjs.com/settings/kamansoft/packages). Public scoped packages do not require a paid private-package subscription.

The release sequence keeps authentication outside automated local verification.

```mermaid
sequenceDiagram
    actor Maintainer
    participant Docker as Isolated Docker validation
    participant npm as npm registry
    Maintainer->>Docker: Approve local preparation
    Docker-->>Maintainer: Verified tarball and inventory
    Maintainer->>npm: Private login and 2FA
    Maintainer->>npm: Publish approved tarball
    npm-->>Maintainer: Public package version
```

Local validation alone never grants permission to publish.

## Automatic releases after main changes

The workflow is `.github/workflows/npm-publish.yml`; its private locked tooling is under `dev-tools/release/` and is not shipped in the npm package. It is not operational until the developer completes the one-time setup below and merges the reviewed workflow.

The validation job runs on pull requests and main pushes with read-only repository permission. It installs locked tools with dependency lifecycle scripts disabled, tests release policy/workflow behaviour, and runs the package tests plus installer Phases 8/9. The release job runs only for this repository's main push or main manual dispatch, after validation passes. Both jobs use Docker containers on GitHub-hosted runners.

Semantic-release preserves standard commit impact: `fix` produces a patch, `feat` a minor version, and a correctly formatted `BREAKING CHANGE` footer a major version. A tested fallback gives other nonempty changes, including docs/chore and plain `update` messages, at least a patch. Thus ordinary changes advance `1.0.0` → `1.0.1` → `1.0.2`, without requiring manual manifest bumps.

Release runs are queued without cancelling an in-flight publish. Up to 100 runs can wait; ordering is based on when runs enter GitHub's concurrency queue, not necessarily commit order. Stale source is rejected rather than published over newer main. After closely spaced merges, rerun the workflow on current main if an earlier revision was superseded; its next release includes changes since the previous tag. This is automatic current-main delivery, not a guarantee that every intermediate commit receives a distinct version.

The release preflight requires numeric tags, public npm metadata and GitHub releases to agree before allocating the next version. Complete same-commit reruns are no-ops. Partial publications and conflicts fail with recovery guidance instead of overwriting a package or silently consuming another version.

The default workflow token has `contents: write` and `id-token: write` only in the release job. No long-lived npm token, direct main push or automatic merge is used. Human merges activate the configured release policy; unrelated agent remote writes still require explicit approval.

## One-time activation

1. Verify that the already published `1.0.0` tarball corresponds to the reviewed source. Create the separately approved numeric GitHub tag/release `1.0.0` at the original reviewed main commit `485f0634341781a5b280cfa46214b4f2eb48875d`, not at a later workflow commit. Leave `0.1.0` untouched. npm `1.0.0` is already public; do not republish it.
2. Make the reviewed workflow available on main through the normal human-reviewed merge process.
3. Open the package's **Settings → Trusted publishing**, select **GitHub Actions**, and enter:

- Organization/user: `kamansoft`.
- Repository: `ai-dev`.
- Workflow filename: `npm-publish.yml`, without `.github/workflows/`.
- Environment: leave empty; this workflow does not declare an environment.
- Allowed actions: enable direct **`npm publish`**. Stage-only permissions require a human approval for every version and do not provide fully automatic availability.

4. Run **Validate and publish npm** manually from main if its initial run occurred before trust was configured. The first new version after the `1.0.0` baseline is determined by the merged commits; ordinary automation/docs changes produce `1.0.1`.
5. Verify the npm version, matching numeric GitHub tag/release, provenance and installation. Subsequent successful main changes use the same trust relationship automatically.

Trusted publishing requires npm 11.5.1+ and Node 22.14.0+. The pinned job image supplies Node 24 and a compatible npm; release dependencies are locked to a Node-24-compatible semantic-release version. No long-lived npm token is needed. Current npm documentation requires a new trusted publisher to complete its first successful publish within two days.

After trusted publishing works, select package **Settings → Publishing access → Require two-factor authentication and disallow tokens**, then **Update Package Settings**. This still permits OIDC trusted publishing.

## Retry and partial-publication recovery

Do not delete/move release tags or publish a different tarball with the same version. A workflow can fail after semantic-release creates the tag but before npm or GitHub finishes publishing.

The release job retains a versioned tarball, `release-manifest.json` (source commit and integrity) and public-state evidence for 14 days in a GitHub Actions artifact named after the source SHA/run attempt. Download that exact artifact. In a Docker toolchain container using this repository and fetched release tags, verify it read-only:

```bash
node dev-tools/release/recover.cjs "$DOWNLOADED_ARTIFACT_DIR"
```

This checks package identity, stable version, exact tag/source commit, archive package/vendor versions, integrity, existing npm contents and latest-version regression. It prints a disposition; it does **not** log in, publish or create a GitHub release.

- `already-published`: npm already has the identical artifact; do not publish again. Complete only a missing GitHub release at the existing tag, using the retained artifact and manifest, after explicit approval.
- `publish-existing-artifact`: after explicit recovery approval, the maintainer may privately publish that exact verified tarball as described above, then complete a missing GitHub release at its existing tag. Do not allocate a new version to conceal the incomplete release.
- Any verification error: stop and investigate. Never bypass a moved tag, changed artifact, content collision or newer npm latest.

Then rerun the normal main workflow to verify completion or publish subsequent pending changes. If npm is live but the GitHub release is missing, the normal runner intentionally stops until that matching release is completed.

For local checks, run `npm ci --prefix dev-tools/release --ignore-scripts --no-audit --no-fund` and `npm test --prefix dev-tools/release` inside Docker. Do not run semantic-release locally with real credentials, even with `--dry-run`: it verifies remote push permission.

Official references checked on 2026-12-20:

- [Scoped public packages](https://docs.npmjs.com/creating-and-publishing-scoped-public-packages/)
- [Trusted publishing](https://docs.npmjs.com/trusted-publishers/)
- [Staged publishing](https://docs.npmjs.com/staged-publishing/)
- [Trusted-publisher CLI alternative](https://docs.npmjs.com/cli/v11/commands/npm-trust/)
