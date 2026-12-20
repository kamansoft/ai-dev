#!/usr/bin/env node
// Build a distribution from selected tracked inputs, never arbitrary local trees.
// Generated output is replaced only after every input passes preflight.
"use strict";

const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const npmDir = path.resolve(__dirname, "..");
const vendorDir = path.join(npmDir, "vendor");
const repoRoot = path.resolve(__dirname, "../../../..");
const npmRelative = path.relative(repoRoot, npmDir).split(path.sep).join("/");

const SOURCE_ROOTS = [
  ["agent-kit", "agent-kit"],
  ["dev-tools/core", "dev-tools/core"],
  ["dev-tools/data", "dev-tools/data"],
  ["dev-tools/vector", "dev-tools/vector"],
  ["dev-tools/workbench", "dev-tools/workbench"],
  ["dev-tools/installer/aidev_installer", "aidev_installer"],
  ["dev-tools/installer/templates", "dev-tools/installer/templates"],
];
const PUBLIC_FILES = [
  "VERSION", "config/ai-dev.env", "config/guards.conf", "config/index-excludes.txt",
];
const DOCUMENTS = ["README.md", "LICENSE"];
const WRAPPER_FILES = ["package.json", "bin/ai-dev.js", "postinstall.js"];
const IGNORED_DIRECTORIES = new Set([
  ".git", ".venv", "node_modules", "__pycache__", ".pytest_cache",
  ".mypy_cache", ".ruff_cache", "state", "local-dev", "backups", "tmp", "logs",
]);
const SEMVER = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*)(?:\.(?:0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*))*))?(?:\+([0-9a-zA-Z-]+(?:\.[0-9a-zA-Z-]+)*))?$/;

function git(args) {
  return execFileSync("git", ["-C", repoRoot, ...args], {
    encoding: "utf8",
    stdio: ["ignore", "pipe", "pipe"],
  });
}

function excluded(filename) {
  const directories = filename.split("/").slice(0, -1);
  if (directories.some((part) => IGNORED_DIRECTORIES.has(part))) {
    return true;
  }
  if (directories.includes("env") && filename !== "dev-tools/data/env/.gitignore") {
    return true;
  }
  return /\.py[co]$|(^|\/)[^/]*\.local\.[^/]+$/.test(filename);
}

function assertSafeFile(filename) {
  const parts = filename.split("/");
  if (path.isAbsolute(filename) || parts.some((part) => !part || part === "..")) {
    throw new Error(`Unsafe distribution path: ${filename}`);
  }
  const leaf = parts.at(-1);
  const template = /^\.env\.(example|sample|template)$/.test(leaf);
  const credential = /^(\.env($|\.)|\.npmrc$|\.netrc$|\.pypirc$|id_rsa|id_ed25519)|\.(pem|key|p12|pfx|tfvars|tfstate)(\.|$)/i;
  if (!template && credential.test(leaf)) {
    throw new Error(`Unsafe credential-shaped distribution filename: ${filename}`);
  }
  let current = repoRoot;
  for (const part of parts) {
    current = path.join(current, part);
    const stat = fs.lstatSync(current);
    if (stat.isSymbolicLink()) {
      throw new Error(`Symlink is not a distribution input: ${filename}`);
    }
  }
  const stat = fs.lstatSync(current);
  if (!stat.isFile()) {
    throw new Error(`Distribution input is not a regular file: ${filename}`);
  }
  return stat.mode & 0o777;
}

function distributionFiles() {
  if (fs.realpathSync(git(["rev-parse", "--show-toplevel"]).trim()) !== fs.realpathSync(repoRoot)) {
    throw new Error("Build requires the toolkit Git checkout, not an installed npm package");
  }
  const tracked = new Set(git(["ls-files", "-z"]).split("\0").filter(Boolean));
  const required = [...PUBLIC_FILES, ...DOCUMENTS, ...WRAPPER_FILES.map((name) => `${npmRelative}/${name}`)];
  for (const filename of required) {
    if (!tracked.has(filename)) {
      throw new Error(`Required distribution input must be Git-tracked: ${filename}`);
    }
  }
  const entries = PUBLIC_FILES.map((from) => ({ from, to: path.join(vendorDir, from) }));
  entries.push(...DOCUMENTS.map((from) => ({ from, to: path.join(npmDir, from) })));
  for (const [source, destination] of SOURCE_ROOTS) {
    const files = [...tracked].filter((name) => name.startsWith(source + "/") && !excluded(name));
    if (files.length === 0) {
      throw new Error(`No tracked distribution inputs under ${source}`);
    }
    for (const from of files) {
      entries.push({ from, to: path.join(vendorDir, destination, from.slice(source.length + 1)) });
    }
  }
  for (const entry of entries) {
    entry.mode = assertSafeFile(entry.from);
  }
  for (const filename of WRAPPER_FILES) {
    assertSafeFile(`${npmRelative}/${filename}`);
  }
  return entries;
}

function resolveVersion() {
  const version = fs.readFileSync(path.join(repoRoot, "VERSION"), "utf8").trim();
  if (!SEMVER.test(version)) {
    throw new Error("VERSION must contain a valid semantic version");
  }
  const pkg = JSON.parse(fs.readFileSync(path.join(npmDir, "package.json"), "utf8"));
  if (pkg.version !== version) {
    throw new Error("Version mismatch: VERSION and npm package.json must agree");
  }
  const tags = git(["tag", "--points-at", "HEAD"]).trim().split("\n").filter(Boolean);
  for (const tag of tags) {
    const normalized = tag.replace(/^v/, "");
    if (SEMVER.test(normalized) && normalized !== version) {
      throw new Error(`Version mismatch: exact tag ${tag} disagrees with VERSION`);
    }
  }
  return version;
}

function assertOutput(target, directory) {
  const stat = fs.lstatSync(target, { throwIfNoEntry: false });
  if (stat && (stat.isSymbolicLink() || (directory ? !stat.isDirectory() : !stat.isFile()))) {
    throw new Error(`Unsafe generated output: ${path.basename(target)}`);
  }
}

function main() {
  const entries = distributionFiles();
  const version = resolveVersion();
  assertOutput(vendorDir, true);
  for (const document of DOCUMENTS) {
    assertOutput(path.join(npmDir, document), false);
  }
  fs.rmSync(vendorDir, { recursive: true, force: true });
  for (const { from, to, mode } of entries) {
    fs.mkdirSync(path.dirname(to), { recursive: true });
    fs.copyFileSync(path.join(repoRoot, from), to);
    fs.chmodSync(to, mode);
  }
  fs.writeFileSync(path.join(vendorDir, "VERSION"), version + "\n", "utf8");
  console.error(`prepared ${entries.length} tracked distribution files (version ${version})`);
}

try {
  main();
} catch (error) {
  console.error(`prepare-vendor: ${error.message}`);
  process.exitCode = 1;
}
