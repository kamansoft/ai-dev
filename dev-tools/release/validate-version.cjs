"use strict";

const path = require("node:path");
const { execFileSync } = require("node:child_process");
const policy = require("./policy.cjs");
const root = path.resolve(__dirname, "../..");

try {
  const tags = execFileSync("git", ["-C", root, "tag", "--points-at", "HEAD"], {
    encoding: "utf8", stdio: ["ignore", "pipe", "pipe"],
  }).trim().split("\n").filter(Boolean);
  const version = policy.versionForTags(tags);
  if (version) {
    policy.stampVersion(root, version);
    console.log(`Validation workspace stamped from exact tag: ${version}`);
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
