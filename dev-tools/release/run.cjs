"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const policy = require("./policy.cjs");
const { preflight } = require("./preflight.cjs");
const semver = require("semver");
const root = path.resolve(__dirname, "../..");

async function main() {
  policy.assertContext(process.env);
  fs.mkdirSync(policy.artifactDirectory, { recursive: true });
  const state = await preflight(process.env);
  fs.writeFileSync(`${policy.artifactDirectory}/preflight.json`, JSON.stringify(state, null, 2) + "\n");
  if (state.disposition === "complete") {
    console.log(`Version ${state.tagVersion} is already completely released; nothing to publish`);
    return;
  }

  const nextVersion = semver.inc(state.tagVersion, "patch");
  const pkgRoot = path.join(root, "dev-tools/installer/npm");
  const authToken = process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";
  const authUrl = `https://x-access-token:${authToken}@github.com/${policy.repository}.git`;

  // Stamp version in VERSION and package.json
  policy.stampVersion(root, nextVersion);

  // Build tarball via npm pack
  execFileSync("npm", ["pack", "--pack-destination", policy.artifactDirectory], {
    cwd: pkgRoot, stdio: "inherit",
  });

  // Write release manifest
  policy.publish(null, { nextRelease: { version: nextVersion, gitHead: state.head } });

  // Publish to npm
  execFileSync("npm", ["publish", path.join(policy.artifactDirectory, `kamansoft-ai-dev-${nextVersion}.tgz`), "--access", "public"], {
    cwd: root, stdio: "inherit",
    env: { ...process.env, NPM_TOKEN: process.env.NPM_TOKEN },
  });

  // Create git tag
  execFileSync("git", ["tag", nextVersion], { cwd: root, stdio: "inherit" });

  // Configure git remote with auth and push tag
  execFileSync("git", ["remote", "set-url", "origin", authUrl], { cwd: root, stdio: "inherit" });
  execFileSync("git", ["push", "origin", nextVersion], { cwd: root, stdio: "inherit" });

  // Create GitHub release via REST API
  const releaseBody = `Release ${nextVersion}\n`;
  await fetch(`https://api.github.com/repos/${policy.repository}/releases`, {
    method: "POST",
    headers: {
      Authorization: `token ${authToken}`,
      Accept: "application/vnd.github+json",
    },
    body: JSON.stringify({
      tag_name: nextVersion,
      target_commitish: state.head,
      name: nextVersion,
      body: releaseBody,
    }),
  });

  // Verify release is complete
  const published = await preflight(process.env);
  if (published.disposition !== "complete") {
    throw new Error("Release command completed without a matching public npm/GitHub release");
  }
  fs.writeFileSync(`${policy.artifactDirectory}/published.json`, JSON.stringify(published, null, 2) + "\n");
}
main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
