"use strict";

const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { execFileSync } = require("node:child_process");
const semver = require("semver");
const policy = require("./policy.cjs");
const root = path.resolve(__dirname, "../..");

function regularFile(filename) {
  if (fs.lstatSync(filename).isSymbolicLink() || !fs.lstatSync(filename).isFile()) {
    throw new Error("Recovery input must be a regular file, not a symlink");
  }
  return fs.readFileSync(filename);
}

async function inspect(directory) {
  const record = JSON.parse(regularFile(path.join(directory, "release-manifest.json")));
  if (record.repository !== policy.repository || record.name !== policy.packageName ||
      semver.valid(record.version) !== record.version || semver.prerelease(record.version) ||
      record.filename !== `kamansoft-ai-dev-${record.version}.tgz`) {
    throw new Error("Invalid recovery manifest identity, version or filename");
  }
  const tarball = path.join(directory, record.filename);
  const integrity = "sha512-" + crypto.createHash("sha512").update(regularFile(tarball)).digest("base64");
  const pkg = JSON.parse(execFileSync("tar", ["-xOzf", tarball, "package/package.json"], { encoding: "utf8" }));
  const version = execFileSync("tar", ["-xOzf", tarball, "package/vendor/VERSION"], { encoding: "utf8" }).trim();
  if (pkg.name !== record.name || pkg.version !== record.version || version !== record.version) {
    throw new Error("Recovery archive version authorities disagree");
  }
  const tagCommit = execFileSync("git", ["-C", root, "rev-parse", `${record.version}^{commit}`], {
    encoding: "utf8", stdio: ["ignore", "pipe", "pipe"],
  }).trim();
  const base = `https://registry.npmjs.org/${encodeURIComponent(record.name)}`;
  const published = await policy.readJson(`${base}/${record.version}`);
  const latest = await policy.readJson(`${base}/latest`);
  const release = await policy.readJson(
    `https://api.github.com/repos/${policy.repository}/releases/tags/${record.version}`,
  );
  return {
    version: record.version, gitHead: record.gitHead, filename: record.filename,
    integrity, githubReleaseExists: Boolean(release),
    disposition: policy.assessRecovery({
      version: record.version, manifestCommit: record.gitHead, tagCommit,
      artifactIntegrity: integrity, recordedIntegrity: record.integrity,
      publishedIntegrity: published?.dist?.integrity, latestVersion: latest?.version,
    }),
  };
}

module.exports = { inspect };
if (require.main === module) {
  if (!process.argv[2]) {
    console.error("Usage: node recover.cjs <downloaded-release-artifact-directory>; verification only");
    process.exitCode = 1;
  } else {
    inspect(path.resolve(process.argv[2])).then(
      (result) => console.log(JSON.stringify(result, null, 2)),
      (error) => { console.error(error.message); process.exitCode = 1; },
    );
  }
}
