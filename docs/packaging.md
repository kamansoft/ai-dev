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

The builder validates versions; it does **not** bump the manifest, rewrite root VERSION, create tags or invoke a separate release script. Untagged local builds are allowed for testing. Before a public release, the maintainer must approve the version and reviewed revision; creating/pushing release tags is a separate approved action. Never reuse an already published name/version.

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

## First publication: private maintainer action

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

## Optional trusted publishing and dashboard approval

No GitHub publishing workflow is supplied by this change. Adding one requires separate approval. The existing Flatwave workflow is a reference, not an automatically enabled release policy.

After the package and a reviewed workflow exist, open the package's **Settings → Trusted publishing**, select **GitHub Actions**, and enter:

- Organization/user: `kamansoft`.
- Repository: `ai-dev`.
- Workflow filename: the exact approved filename, such as `npm-publish.yml`, without `.github/workflows/`.
- Environment: leave empty unless the workflow uses that exact GitHub environment.
- Permissions: prefer stage-only; explicitly allow `npm publish` only if direct releases are desired.

Use GitHub-hosted runners and `id-token: write`. Trusted publishing requires npm 11.5.1+ and Node 22.14.0+; staging requires npm 11.15.0+. No long-lived `NPM_TOKEN` is needed. Current npm documentation requires a new trusted publisher to complete its first successful publish within two days.

For staged releases, the workflow uses `npm stage publish`. The maintainer opens **Staged Packages** in npm account settings, reviews the package/version/contents, clicks **Approve**, and completes 2FA. Staging a new package creates a public `0.0.0-stage` placeholder, so even staging is a visible action requiring approval.

After trusted publishing works, select package **Settings → Publishing access → Require two-factor authentication and disallow tokens**, then **Update Package Settings**. This still permits OIDC trusted publishing.

Official references checked on 2026-12-20:

- [Scoped public packages](https://docs.npmjs.com/creating-and-publishing-scoped-public-packages/)
- [Trusted publishing](https://docs.npmjs.com/trusted-publishers/)
- [Staged publishing](https://docs.npmjs.com/staged-publishing/)
- [Trusted-publisher CLI alternative](https://docs.npmjs.com/cli/v11/commands/npm-trust/)
