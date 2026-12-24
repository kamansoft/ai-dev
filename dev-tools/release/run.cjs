"use strict";

const fs = require("node:fs");
const { execFileSync } = require("node:child_process");
const policy = require("./policy.cjs");
const { preflight } = require("./preflight.cjs");

async function main() {
  policy.assertContext(process.env);
  fs.mkdirSync(policy.artifactDirectory, { recursive: true });
  const state = await preflight(process.env);
  fs.writeFileSync(`${policy.artifactDirectory}/preflight.json`, JSON.stringify(state, null, 2) + "\n");
  if (state.disposition === "complete") {
    console.log(`Version ${state.tagVersion} is already completely released; nothing to publish`);
    return;
  }
  console.error("DEBUG: GH_TOKEN=", process.env.GH_TOKEN ? "SET" : "NOT SET");
  console.error("DEBUG: GITHUB_TOKEN=", process.env.GITHUB_TOKEN ? "SET" : "NOT SET");
  console.error("DEBUG: NPM_TOKEN=", process.env.NPM_TOKEN ? "SET" : "NOT SET");
  const { execFileSync } = require("node:child_process");
  const remoteUrl = execFileSync("git", ["-C", __dirname, "../../..", "remote", "get-url", "origin"], { encoding: "utf8" }).trim();
  console.error("DEBUG: remoteUrl=", remoteUrl);
  execFileSync("npm", ["exec", "--no", "--", "semantic-release"], {
    cwd: __dirname, stdio: "inherit",
    env: { ...process.env, GH_TOKEN: process.env.GH_TOKEN || process.env.GITHUB_TOKEN, GITHUB_TOKEN: process.env.GITHUB_TOKEN || process.env.GH_TOKEN, GIT_TERMINAL_PROMPT: "0" },
  });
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
