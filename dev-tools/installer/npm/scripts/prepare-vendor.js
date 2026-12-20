#!/usr/bin/env node
// prepare-vendor.js — build step invoked by `npm run build`. Produces the
// vendor snapshot inside dev-tools/installer/npm/vendor/ by copying the
// installer Python package and all data trees (agent-kit/, dev-tools/,
// config/, VERSION) from the single source of truth in this checkout.
// vendor/ is git-ignored and always rebuilt — never hand-edited or committed.
"use strict";

const { execSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const npmDir = path.resolve(__dirname, "..");
const packageJsonPath = path.join(npmDir, "package.json");
const vendorDir = path.join(npmDir, "vendor");

// Repo root is four levels up from this script's directory
// (scripts/ -> npm/ -> installer/ -> dev-tools/ -> repo root).
const repoRoot = path.resolve(__dirname, "../../../..");

const VERSION_FILE = path.join(repoRoot, "VERSION");

// Source trees to snapshot into vendor/. Each entry maps source root -> vendor sub-path.
const COPY_ENTRIES = [
  { from: path.join(repoRoot, "agent-kit"), to: path.join(vendorDir, "agent-kit") },
  { from: path.join(repoRoot, "dev-tools", "core"), to: path.join(vendorDir, "dev-tools", "core") },
  { from: path.join(repoRoot, "dev-tools", "data"), to: path.join(vendorDir, "dev-tools", "data") },
  { from: path.join(repoRoot, "dev-tools", "vector"), to: path.join(vendorDir, "dev-tools", "vector") },
  { from: path.join(repoRoot, "dev-tools", "workbench"), to: path.join(vendorDir, "dev-tools", "workbench") },
  { from: path.join(repoRoot, "config"), to: path.join(vendorDir, "config") },
  { from: path.join(repoRoot, "VERSION"), to: path.join(vendorDir, "VERSION") },
  {
    from: path.join(repoRoot, "dev-tools", "installer", "aidev_installer"),
    to: path.join(vendorDir, "aidev_installer"),
  },
  {
    from: path.join(repoRoot, "dev-tools", "installer", "templates"),
    to: path.join(vendorDir, "dev-tools", "installer", "templates"),
  },
];

function resolveVersion() {
  // 1. Prefer the exact git tag on the current commit.
  try {
    const tag = execSync("git describe --tags --exact-match --match='[0-9]*'", {
      cwd: repoRoot,
      encoding: "utf8",
    }).trim();
    if (tag) {
      return tag;
    }
  } catch {
    // Not on an annotated/lightweight exact tag; fall through.
  }

  // 2. Fall back to the repo-root VERSION file (written by the release step, never hand-bumped).
  if (fs.existsSync(VERSION_FILE)) {
    return fs.readFileSync(VERSION_FILE, "utf8").trim();
  }

  throw new Error("Could not resolve package version: no git tag and no VERSION file found.");
}

function copyTree(from, to) {
  if (!fs.existsSync(from)) {
    throw new Error(`Source path does not exist: ${from}`);
  }
  const stat = fs.statSync(from);
  if (stat.isDirectory()) {
    fs.mkdirSync(to, { recursive: true });
    for (const entry of fs.readdirSync(from)) {
      copyTree(path.join(from, entry), path.join(to, entry));
    }
  } else {
    fs.mkdirSync(path.dirname(to), { recursive: true });
    fs.copyFileSync(from, to);
    fs.chmodSync(to, stat.mode);
  }
}

function main() {
  const version = resolveVersion();
  console.log(`preparing vendor snapshot (version ${version})`);

  // Clean and re-create vendor/ so stale snapshots never ship.
  if (fs.existsSync(vendorDir)) {
    fs.rmSync(vendorDir, { recursive: true, force: true });
  }
  fs.mkdirSync(vendorDir, { recursive: true });

  for (const entry of COPY_ENTRIES) {
    copyTree(entry.from, entry.to);
    console.log(`  copied ${path.relative(repoRoot, entry.from)} -> vendor/`);
  }

  // Bake the resolved version into vendor/VERSION (replacing the file copy with the tag value).
  fs.writeFileSync(path.join(vendorDir, "VERSION"), version + "\n", "utf8");

  // Update package.json's "version" field so the published package carries the same version.
  const pkg = JSON.parse(fs.readFileSync(packageJsonPath, "utf8"));
  pkg.version = version;
  fs.writeFileSync(packageJsonPath, JSON.stringify(pkg, null, 2) + "\n", "utf8");

  console.log(`vendor snapshot ready at ${vendorDir}`);
}

main();
