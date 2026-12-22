"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const { pathToFileURL } = require("node:url");
const root = path.resolve(__dirname, "..");
const tooling = path.join(root, "dev-tools/release");
const policy = () => require(path.join(tooling, "policy.cjs"));
const head = "a".repeat(40);
const prior = "b".repeat(40);
const env = {
  GITHUB_ACTIONS: "true", GITHUB_REPOSITORY: "kamansoft/ai-dev",
  GITHUB_REF: "refs/heads/main", GITHUB_EVENT_NAME: "push", GITHUB_SHA: head,
};
const state = (overrides = {}) => ({
  head, remoteHead: head, tagVersion: "1.0.0", tagCommit: prior,
  registryVersion: "1.0.0", registryCommit: null, releaseExists: true,
  baseline: "1.0.0", ...overrides,
});

function preflightFixture(overrides = {}) {
  const value = state(overrides);
  return {
    git(args) {
      if (args[0] === "fetch") return "";
      if (args[0] === "tag") return `0.1.0\n${value.tagVersion}`;
      if (args[0] === "merge-base") return value.tagCommit;
      if (args[1] === "HEAD") return value.head;
      if (args[1] === "origin/main") return value.remoteHead;
      return value.tagCommit;
    },
    async readJson(url) {
      if (url.startsWith("https://registry.npmjs.org/")) {
        return { version: value.registryVersion, gitHead: value.registryCommit };
      }
      return value.releaseExists ? { tag_name: value.tagVersion, draft: false, prerelease: false } : null;
    },
  };
}
test("preflight integrates Git and public metadata for a new revision", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  const result = await preflight(env, preflightFixture());
  assert.equal(result.disposition, "ready");
  assert.equal(result.tagVersion, "1.0.0");
});
test("preflight integrates a completed same-commit rerun without another release", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  assert.equal((await preflight(env, preflightFixture({ tagCommit: head }))).disposition, "complete");
});
test("preflight refuses a different triggering SHA before metadata access", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  await assert.rejects(preflight({ ...env, GITHUB_SHA: prior }, preflightFixture()), /triggering.*SHA/i);
});
test("preflight does not hide a registry transport failure", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  const fixture = preflightFixture();
  fixture.readJson = async () => { throw Error("registry offline"); };
  await assert.rejects(preflight(env, fixture), /registry offline/);
});
test("preflight propagates partial GitHub publication", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  await assert.rejects(preflight(env, preflightFixture({ releaseExists: false })), /partial/i);
});
test("preflight refuses main advancing beyond the queued source", async () => {
  const { preflight } = require(path.join(tooling, "preflight.cjs"));
  await assert.rejects(preflight(env, preflightFixture({ remoteHead: prior })), /stale/i);
});

test("tagged validation derives the exact release version for completed reruns", () => {
  assert.equal(policy().versionForTags(["other-label", "1.0.1"]), "1.0.1");
  assert.equal(policy().versionForTags(["v1.0.1", "1.0.1"]), "1.0.1");
  assert.equal(policy().versionForTags(["other-label"]), null);
});
test("conflicting version tags cannot stamp a validation workspace", () => {
  const version = policy().versionForTags;
  assert.throws(() => version(["1.0.1", "1.0.2"]), /conflict/i);
});

test("release context accepts main pushes and main manual retries", () => {
  policy().assertContext(env);
  policy().assertContext({ ...env, GITHUB_EVENT_NAME: "workflow_dispatch" });
});

for (const [name, changes] of [
  ["pull requests", { GITHUB_EVENT_NAME: "pull_request" }],
  ["feature branches", { GITHUB_REF: "refs/heads/feature" }],
  ["fork repositories", { GITHUB_REPOSITORY: "fork/ai-dev" }],
  ["local execution", { GITHUB_ACTIONS: "false" }],
]) {
  test(`release context rejects ${name}`, () => {
    assert.throws(() => policy().assertContext({ ...env, ...changes }), /release context/i);
  });
}

for (const message of ["update", "docs: explain installation", "chore: maintain tools"]) {
  test(`unstructured or normally skipped change releases at least a patch: ${message}`, () => {
    assert.equal(policy().analyzeCommits({}, { commits: [{ message }] }), "patch");
  });
}

test("no new commits does not allocate a release", () => {
  assert.equal(policy().analyzeCommits({}, { commits: [] }), undefined);
});

for (const [message, expected] of [
  ["fix(cli): repair detection", "patch"],
  ["feat(cli): add another tool", "minor"],
  ["feat(cli): remove old API\n\nBREAKING CHANGE: old API is removed", "major"],
]) {
  test(`standard commit analysis retains ${expected} impact`, async () => {
    const fallback = policy().analyzeCommits({}, { commits: [{ message }] });
    const modulePath = require.resolve("@semantic-release/commit-analyzer", { paths: [tooling] });
    const analyzer = await import(pathToFileURL(modulePath).href);
    const standard = await analyzer.analyzeCommits({}, {
      cwd: root, commits: [{ message, hash: head }], logger: { log() {} },
    });
    const ranks = ["patch", "minor", "major"];
    const actual = ranks[Math.max(ranks.indexOf(fallback), ranks.indexOf(standard))];
    assert.equal(actual, expected);
  });
}

test("preflight permits a new revision after a complete baseline", () => {
  assert.equal(policy().assessState(state()), "ready");
});
test("a completed same-commit rerun is a no-op", () => {
  assert.equal(policy().assessState(state({ tagCommit: head })), "complete");
});
test("stale jobs cannot release older source", () => {
  assert.throws(() => policy().assessState(state({ remoteHead: prior })), /stale/i);
});
test("first automatic release requires the explicit 1.0.0 GitHub baseline", () => {
  assert.throws(() => policy().assessState(state({ tagVersion: "0.1.0" })), /baseline/i);
});
test("a tag without its npm publication requires same-version recovery", () => {
  assert.throws(() => policy().assessState(state({ tagVersion: "1.0.1" })), /partial|recover/i);
});
test("a missing GitHub release cannot masquerade as a completed rerun", () => {
  assert.throws(() => policy().assessState(state({ tagCommit: head, releaseExists: false })), /partial|recover/i);
});
test("npm ahead of Git tags blocks a version collision", () => {
  assert.throws(() => policy().assessState(state({ registryVersion: "1.0.1" })), /collision|disagree/i);
});
test("published non-baseline gitHead must match the version tag", () => {
  const assess = policy().assessState;
  assert.throws(() => assess(state({
    tagVersion: "1.0.1", registryVersion: "1.0.1", registryCommit: head,
  })), /collision|source/i);
});

function versionFixture() {
  const scratch = process.env.AIDEV_TEST_TMP || process.env.TMPDIR;
  assert.ok(scratch, "Use a story-local AIDEV_TEST_TMP or TMPDIR");
  fs.mkdirSync(scratch, { recursive: true });
  const directory = fs.mkdtempSync(path.join(scratch, "release-policy-"));
  fs.mkdirSync(path.join(directory, "dev-tools/installer/npm"), { recursive: true });
  fs.writeFileSync(path.join(directory, "VERSION"), "1.0.0\n");
  fs.writeFileSync(path.join(directory, "dev-tools/installer/npm/package.json"),
    '{"name":"@kamansoft/ai-dev","version":"1.0.0","license":"MIT"}\n');
  return directory;
}
test("stamping updates both build-workspace version authorities idempotently", () => {
  const stamp = policy().stampVersion;
  const directory = versionFixture();
  stamp(directory, "1.0.1");
  stamp(directory, "1.0.1");
  assert.equal(fs.readFileSync(path.join(directory, "VERSION"), "utf8"), "1.0.1\n");
  const pkg = JSON.parse(fs.readFileSync(path.join(directory, "dev-tools/installer/npm/package.json")));
  assert.equal(pkg.version, "1.0.1");
  assert.equal(pkg.license, "MIT");
});
for (const invalid of ["bad", "01.0.0", "1.0.1-beta.1", "0.9.0"]) {
  test(`stamping refuses invalid, prerelease or backwards latest version ${invalid}`, () => {
    const stamp = policy().stampVersion;
    const directory = versionFixture();
    assert.throws(() => stamp(directory, invalid), /version/i);
    assert.equal(fs.readFileSync(path.join(directory, "VERSION"), "utf8"), "1.0.0\n");
  });
}
test("stamping refuses mismatched existing authorities without writing", () => {
  const stamp = policy().stampVersion;
  const directory = versionFixture();
  fs.writeFileSync(path.join(directory, "VERSION"), "2.0.0\n");
  assert.throws(() => stamp(directory, "2.0.1"), /mismatch/i);
  assert.equal(fs.readFileSync(path.join(directory, "VERSION"), "utf8"), "2.0.0\n");
});
test("stamping refuses symlinked version inputs", () => {
  const stamp = policy().stampVersion;
  const directory = versionFixture();
  fs.renameSync(path.join(directory, "VERSION"), path.join(directory, "original-version"));
  fs.symlinkSync("original-version", path.join(directory, "VERSION"));
  assert.throws(() => stamp(directory, "1.0.1"), /symlink/i);
});
test("public metadata errors fail closed and only an explicit 404 means absent", async () => {
  const read = policy().readJson;
  assert.equal(await read("https://example.invalid", async () => ({ status: 404 })), null);
  await assert.rejects(read("https://example.invalid", async () => ({ status: 403, ok: false })), /403/);
  await assert.rejects(read("https://example.invalid", async () => { throw Error("offline"); }), /offline/);
});

const recovery = (overrides = {}) => ({
  version: "1.0.1", manifestCommit: head, tagCommit: head,
  artifactIntegrity: "sha512-synthetic", recordedIntegrity: "sha512-synthetic",
  publishedIntegrity: null, latestVersion: "1.0.0", ...overrides,
});
test("verified missing publication can recover the same tagged artifact", () => {
  assert.equal(policy().assessRecovery(recovery()), "publish-existing-artifact");
});
test("already published recovery is a no-op only for identical contents", () => {
  assert.equal(policy().assessRecovery(recovery({
    publishedIntegrity: "sha512-synthetic", latestVersion: "1.0.1",
  })), "already-published");
});
for (const [name, change] of [
  ["tag moved", { tagCommit: prior }],
  ["artifact changed", { artifactIntegrity: "sha512-other" }],
  ["version collision", { publishedIntegrity: "sha512-other" }],
  ["latest would regress", { latestVersion: "1.0.2" }],
  ["invalid version", { version: "../bad" }],
]) {
  test(`recovery refuses ${name}`, () => {
    const assess = policy().assessRecovery;
    assert.throws(() => assess(recovery(change)), /recover|collision|version|artifact|tag/i);
  });
}
