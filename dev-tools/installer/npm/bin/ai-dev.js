#!/usr/bin/env node
// ai-dev — npm launcher. Node cannot run Python; this finds a usable host
// python3 (>= 3.10) and execs the bundled aidev_installer package with it,
// passing argv through unchanged. Runs with cwd = caller's working directory,
// never __dirname.
"use strict";

const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");

const packageDir = path.resolve(__dirname, "..");
const vendorRoot = path.join(packageDir, "vendor");

function findPython() {
  const candidates = [
    process.env.AIDEV_PYTHON,
    "python3",
    "python",
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      const result = spawnSync(candidate, ["--version"], {
        encoding: "utf8",
      });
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
      "ai-dev: python3 >= 3.10 is required but was not found on PATH " +
        "(tried AIDEV_PYTHON, python3, python). Install python3 >= 3.10 or set AIDEV_PYTHON.\n",
    );
    process.exit(1);
  }

  const result = spawnSync(python, ["-m", "aidev_installer", ...process.argv.slice(2)], {
    stdio: "inherit",
    env: { ...process.env, PYTHONPATH: vendorRoot },
    cwd: process.cwd(),
  });

  process.exit(result.status ?? 1);
}

main();
