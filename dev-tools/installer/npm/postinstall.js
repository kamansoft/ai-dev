#!/usr/bin/env node
// postinstall.js — runs once at `npm install` time. Verifies that python3 >= 3.10
// is available on PATH (or via AIDEV_PYTHON). Exits non-zero with a clear,
// actionable message if the prerequisite is missing, so the failure surfaces at
// install time rather than during the first `ai-dev init` run.
"use strict";

const { spawnSync } = require("node:child_process");

function findPython() {
  const candidates = [process.env.AIDEV_PYTHON, "python3", "python"].filter(Boolean);
  for (const candidate of candidates) {
    try {
      const result = spawnSync(candidate, ["--version"], { encoding: "utf8" });
      if (result.status === 0) {
        const match = (result.stdout || result.stderr || "").match(/Python\s+(\d+)\.(\d+)/);
        if (match) {
          const major = Number(match[1]);
          const minor = Number(match[2]);
          if (major > 3 || (major === 3 && minor >= 10)) {
            return candidate;
          }
        }
      }
    } catch {
      // Candidate not usable; try the next one.
    }
  }
  return null;
}

function main() {
  const python = findPython();
  if (!python) {
    process.stderr.write(
      "@kamansoft/ai-dev postinstall: python3 >= 3.10 is required but was not found " +
        "on PATH (tried AIDEV_PYTHON, python3, python). Install python3 >= 3.10 or set " +
        "AIDEV_PYTHON to a suitable interpreter before running `ai-dev`.\n",
    );
    process.exit(1);
  }

  const result = spawnSync(python, ["--version"], { encoding: "utf8" });
  const match = (result.stdout || result.stderr || "").match(/Python\s+(\d+)\.(\d+)/);
  if (match) {
    const version = match[0];
    process.stdout.write(`@kamansoft/ai-dev: using ${version} (${python}) ✓\n`);
  }
  process.exit(0);
}

main();
