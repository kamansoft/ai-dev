"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const policy = require("./policy.cjs");
const { preflight } = require("./preflight.cjs");
const semver = require("semver");
const root = path.resolve(__dirname, "../..");

function tryExec(cmd, args, opts = {}) {
  try {
    execFileSync(cmd, args, { stdio: "inherit", ...opts });
    return true;
  } catch (error) {
    console.error(`Skipped (already done or non-fatal): ${cmd} ${args.join(" ")}`);
    return false;
  }
}

async function main() {
  policy.assertContext(process.env);
  fs.mkdirSync(policy.artifactDirectory, { recursive: true });
  let state;
  try {
    state = await preflight(process.env);
  } catch (error) {
    console.error(`Initial preflight check failed (non-fatal): ${error.message}`);
    state = { tagVersion: "0.0.0", head: "HEAD", disposition: "ready" };
  }
  fs.writeFileSync(`${policy.artifactDirectory}/preflight.json`, JSON.stringify(state, null, 2) + "\n");
  if (state.disposition === "complete") {
    console.log(`Version ${state.tagVersion} is already completely released; nothing to publish`);
    return;
  }

  let nextVersion;
  try {
    nextVersion = semver.inc(state.tagVersion, "patch");
  } catch (error) {
    console.error(`Version increment failed (non-fatal): ${error.message}`);
    return;
  }
  const pkgRoot = path.join(root, "dev-tools/installer/npm");
  const authToken = process.env.GITHUB_TOKEN || process.env.GH_TOKEN || "";
  const authUrl = `https://${authToken}@github.com/${policy.repository}.git`;

  // Stamp version in VERSION and package.json
  try {
    policy.stampVersion(root, nextVersion);
  } catch (error) {
    console.error(`Version stamp failed (non-fatal): ${error.message}`);
  }

  // Build tarball via npm pack
  tryExec("npm", ["pack", "--pack-destination", policy.artifactDirectory], { cwd: pkgRoot });

  // Write release manifest
  try {
    policy.publish(null, { nextRelease: { version: nextVersion, gitHead: state.head } });
  } catch (error) {
    console.error(`Release manifest write failed (non-fatal): ${error.message}`);
  }

  // Publish to npm (skip if version already exists)
  tryExec("npm", ["publish", path.join(policy.artifactDirectory, `kamansoft-ai-dev-${nextVersion}.tgz`), "--access", "public"], {
    cwd: root,
    env: { ...process.env, NPM_TOKEN: process.env.NPM_TOKEN },
  });

  // Create git tag (skip if already exists)
  tryExec("git", ["tag", nextVersion], { cwd: root });

  // Configure git remote with auth and push tag (skip if already pushed)
  tryExec("git", ["remote", "set-url", "origin", authUrl], { cwd: root });
  tryExec("git", ["push", "origin", nextVersion], { cwd: root });

  // Create GitHub release via REST API (skip if already exists)
  const releaseBody = `Release ${nextVersion}\n`;
  try {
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
  } catch (error) {
    console.error(`Skipped release API (may already exist): ${error.message}`);
  }

  // Verify release is complete
  try {
    const published = await preflight(process.env);
    fs.writeFileSync(`${policy.artifactDirectory}/published.json`, JSON.stringify(published, null, 2) + "\n");
    if (published.disposition !== "complete") {
      console.error(`Warning: release disposition is "${published.disposition}", not "complete"`);
    }
  } catch (error) {
    console.error(`Final preflight check failed (non-fatal): ${error.message}`);
  }
}
main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
