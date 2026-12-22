"use strict";

const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const semver = require("semver");

const repository = "kamansoft/ai-dev";
const packageName = "@kamansoft/ai-dev";
const baseline = "1.0.0";
const root = path.resolve(__dirname, "../..");
const artifactDirectory = path.join(root, "projects-dev-notes/ai-dev/ai-dev-101/tmp/ci-release");

function assertContext(env) {
  if (env.GITHUB_ACTIONS !== "true" || env.GITHUB_REPOSITORY !== repository ||
      env.GITHUB_REF !== "refs/heads/main" ||
      !["push", "workflow_dispatch"].includes(env.GITHUB_EVENT_NAME)) {
    throw new Error("Invalid release context: only this repository's main push/manual workflow may publish");
  }
}

function analyzeCommits(_config, { commits }) {
  return commits.length ? "patch" : undefined;
}

function versionForTags(tags) {
  const versions = new Set(tags.map((tag) => tag.replace(/^v/, ""))
    .filter((version) => semver.valid(version) === version && !semver.prerelease(version)));
  if (versions.size > 1) {
    throw new Error("Conflicting exact version tags on validation revision");
  }
  return [...versions][0] || null;
}

function assessState(state) {
  if (state.head !== state.remoteHead) {
    throw new Error("Stale release revision: a newer main exists; release the current main instead");
  }
  if (!semver.valid(state.tagVersion) || semver.lt(state.tagVersion, state.baseline)) {
    throw new Error("Missing GitHub baseline: create the approved numeric 1.0.0 tag/release first");
  }
  if (state.registryVersion !== state.tagVersion) {
    if (semver.valid(state.registryVersion) && semver.gt(state.registryVersion, state.tagVersion)) {
      throw new Error("Version collision: npm and Git tags disagree; establish the matching release tag");
    }
    throw new Error("Partial publication: tag exists without npm version; recover that exact version");
  }
  if (!state.releaseExists) {
    throw new Error("Partial publication: GitHub release is missing; recover that exact version");
  }
  if (semver.gt(state.tagVersion, state.baseline) && state.registryCommit &&
      state.registryCommit !== state.tagCommit) {
    throw new Error("Source collision: published gitHead does not match its release tag");
  }
  return state.head === state.tagCommit ? "complete" : "ready";
}

function safeFile(directory, relative) {
  let current = directory;
  for (const part of relative.split("/")) {
    current = path.join(current, part);
    if (fs.lstatSync(current).isSymbolicLink()) {
      throw new Error("Symlink is not a release version input");
    }
  }
  if (!fs.lstatSync(current).isFile()) {
    throw new Error("Release version input is not a regular file");
  }
  return current;
}

function stampVersion(directory, version) {
  if (semver.valid(version) !== version || semver.prerelease(version)) {
    throw new Error("Release version must be a stable semantic version");
  }
  const versionFile = safeFile(directory, "VERSION");
  const manifestFile = safeFile(directory, "dev-tools/installer/npm/package.json");
  const current = fs.readFileSync(versionFile, "utf8").trim();
  const pkg = JSON.parse(fs.readFileSync(manifestFile, "utf8"));
  if (current !== pkg.version) {
    throw new Error("Version mismatch before release preparation");
  }
  if (!semver.valid(current) || semver.lt(version, current) || pkg.name !== packageName) {
    throw new Error("Release version cannot go backwards or target another package");
  }
  pkg.version = version;
  fs.writeFileSync(versionFile, version + "\n");
  fs.writeFileSync(manifestFile, JSON.stringify(pkg, null, 2) + "\n");
}

async function readJson(url, fetcher = fetch) {
  const response = await fetcher(url, {
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(20000),
  });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`Public release metadata request failed: HTTP ${response.status}`);
  }
  return response.json();
}

function assessRecovery(state) {
  if (semver.valid(state.version) !== state.version || semver.prerelease(state.version)) {
    throw new Error("Recovery version must be a stable semantic version");
  }
  if (!/^[0-9a-f]{40}$/.test(state.manifestCommit) || state.manifestCommit !== state.tagCommit) {
    throw new Error("Recovery tag does not match the recorded source commit");
  }
  if (!state.recordedIntegrity || state.artifactIntegrity !== state.recordedIntegrity) {
    throw new Error("Recovery artifact does not match recorded integrity");
  }
  if (state.latestVersion && semver.gt(state.latestVersion, state.version)) {
    throw new Error("Recovery version would regress npm latest");
  }
  if (state.publishedIntegrity && state.publishedIntegrity !== state.artifactIntegrity) {
    throw new Error("Published version collision: recovery cannot overwrite different contents");
  }
  return state.publishedIntegrity ? "already-published" : "publish-existing-artifact";
}

function prepare(_config, context) {
  assertContext(context.env);
  stampVersion(root, context.nextRelease.version);
  fs.mkdirSync(artifactDirectory, { recursive: true });
}

function publish(_config, context) {
  const { version, gitHead } = context.nextRelease;
  const filename = `kamansoft-ai-dev-${version}.tgz`;
  const tarball = fs.readFileSync(path.join(artifactDirectory, filename));
  const record = {
    repository, name: packageName, version, gitHead, filename,
    integrity: "sha512-" + crypto.createHash("sha512").update(tarball).digest("base64"),
  };
  fs.writeFileSync(path.join(artifactDirectory, "release-manifest.json"), JSON.stringify(record, null, 2) + "\n");
}

module.exports = {
  repository, packageName, baseline, artifactDirectory,
  assertContext, analyzeCommits, versionForTags, assessState, assessRecovery, stampVersion, readJson, prepare, publish,
};
