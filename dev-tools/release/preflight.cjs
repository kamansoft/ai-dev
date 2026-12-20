"use strict";

const { execFileSync } = require("node:child_process");
const path = require("node:path");
const semver = require("semver");
const policy = require("./policy.cjs");
const root = path.resolve(__dirname, "../..");

function git(args) {
  return execFileSync("git", ["-C", root, ...args], {
    encoding: "utf8", timeout: 120000, stdio: ["ignore", "pipe", "pipe"],
  }).trim();
}

async function preflight(env, { git: readGit = git, readJson = policy.readJson } = {}) {
  policy.assertContext(env);
  const head = readGit(["rev-parse", "HEAD"]);
  if (head !== env.GITHUB_SHA) {
    throw new Error("Checked-out source does not match the triggering GitHub SHA");
  }
  readGit(["fetch", "--tags", "origin", "refs/heads/main:refs/remotes/origin/main"]);
  const remoteHead = readGit(["rev-parse", "origin/main"]);
  const tags = readGit(["tag", "--list"]).split("\n")
    .filter((tag) => semver.valid(tag) === tag && !semver.prerelease(tag))
    .sort(semver.rcompare);
  const tagVersion = tags[0];
  if (!tagVersion || semver.lt(tagVersion, policy.baseline)) {
    throw new Error("Missing 1.0.0 baseline tag: complete the approved GitHub baseline setup first");
  }
  const tagCommit = readGit(["rev-parse", `${tagVersion}^{commit}`]);
  if (readGit(["merge-base", head, tagCommit]) !== tagCommit) {
    throw new Error("Latest release tag is not an ancestor of this revision; do not release stale source");
  }
  const registry = await readJson(
    `https://registry.npmjs.org/${encodeURIComponent(policy.packageName)}/latest`,
  );
  const release = await readJson(
    `https://api.github.com/repos/${policy.repository}/releases/tags/${tagVersion}`,
  );
  const state = {
    head, remoteHead, tagVersion, tagCommit, baseline: policy.baseline,
    registryVersion: registry?.version,
    registryCommit: registry?.gitHead,
    releaseExists: Boolean(release && !release.draft && !release.prerelease && release.tag_name === tagVersion),
  };
  return { ...state, disposition: policy.assessState(state) };
}

module.exports = { preflight };
