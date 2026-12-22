"use strict";

const assert = require("node:assert/strict");
const { spawnSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");

const sourceRoot = path.resolve(__dirname, "..");
const npmPath = "dev-tools/installer/npm";
const scratchRoot = process.env.AIDEV_TEST_TMP || process.env.TMPDIR;
assert.ok(scratchRoot, "Set AIDEV_TEST_TMP or TMPDIR to a story-local scratch directory");
fs.mkdirSync(scratchRoot, { recursive: true });

function command(cwd, program, args) {
  return spawnSync(program, args, {
    cwd,
    encoding: "utf8",
    env: {
      ...process.env,
      GIT_CONFIG_GLOBAL: "/dev/null",
      GIT_CONFIG_NOSYSTEM: "1",
      PYTHONDONTWRITEBYTECODE: "1",
    },
  });
}

function successful(result) {
  assert.equal(result.status, 0, result.stderr + result.stdout);
  return result;
}

function write(root, filename, contents = "") {
  const target = path.join(root, filename);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, contents);
}

function track(root, filenames) {
  successful(command(root, "git", ["add", "--", ...filenames]));
}

function commit(root) {
  successful(command(root, "git", [
    "-c", "user.name=Packaging Fixture",
    "-c", "user.email=fixture@example.invalid",
    "-c", "commit.gpgsign=false",
    "commit", "-qm", "test: synthetic distribution fixture",
  ]));
}

function fixture() {
  const root = fs.mkdtempSync(path.join(scratchRoot, "npm-package-"));
  successful(command(root, "git", ["init", "-q", "-b", "main"]));
  const files = [
    `${npmPath}/package.json`,
    `${npmPath}/.gitignore`,
    `${npmPath}/scripts/prepare-vendor.js`,
    `${npmPath}/bin/ai-dev.js`,
    `${npmPath}/postinstall.js`,
  ];
  for (const filename of files) {
    write(root, filename, fs.readFileSync(path.join(sourceRoot, filename)));
  }
  const pkg = JSON.parse(fs.readFileSync(path.join(root, npmPath, "package.json")));
  pkg.version = "1.0.0";
  write(root, `${npmPath}/package.json`, JSON.stringify(pkg, null, 2) + "\n");
  const inputs = {
    "VERSION": "1.0.0\n",
    "README.md": "# Synthetic toolkit\n",
    "LICENSE": "Synthetic MIT license fixture\n",
    "agent-kit/model/runtime.json": '{"schema_version":1}\n',
    "dev-tools/core/bin/run.sh": "#!/bin/sh\nexit 0\n",
    "dev-tools/data/bin/up.sh": "#!/bin/sh\nexit 0\n",
    "dev-tools/vector/bin/up.sh": "#!/bin/sh\nexit 0\n",
    "dev-tools/workbench/bin/ub.sh": "#!/bin/sh\nexit 0\n",
    "dev-tools/installer/aidev_installer/__init__.py": "",
    "dev-tools/installer/templates/plain.txt": "fixture\n",
    "config/guards.conf": "# Synthetic public policy\n",
    "config/ai-dev.env": "# Synthetic public defaults, no values\n",
    "config/index-excludes.txt": "__pycache__\n",
  };
  for (const [filename, contents] of Object.entries(inputs)) {
    write(root, filename, contents);
  }
  fs.chmodSync(path.join(root, "dev-tools/core/bin/run.sh"), 0o755);
  track(root, [...files, ...Object.keys(inputs)]);
  commit(root);
  return root;
}

function build(root) {
  return command(path.join(root, npmPath), process.execPath, ["scripts/prepare-vendor.js"]);
}

function vendor(root, filename) {
  return path.join(root, npmPath, "vendor", filename);
}

test("build includes tracked runtime, documentation and license and preserves executability", () => {
  const root = fixture();
  successful(build(root));
  assert.equal(fs.readFileSync(vendor(root, "VERSION"), "utf8"), "1.0.0\n");
  assert.ok(fs.existsSync(vendor(root, "aidev_installer/__init__.py")));
  assert.ok(fs.statSync(vendor(root, "dev-tools/core/bin/run.sh")).mode & 0o111);
  for (const filename of ["README.md", "LICENSE"]) {
    assert.equal(
      fs.readFileSync(path.join(root, npmPath, filename), "utf8"),
      fs.readFileSync(path.join(root, filename), "utf8"),
    );
  }
});

test("untracked local files are never copied", () => {
  const root = fixture();
  write(root, "agent-kit/private-working-note.txt", "synthetic local data");
  successful(build(root));
  assert.equal(fs.existsSync(vendor(root, "agent-kit/private-working-note.txt")), false);
});

test("tracked caches, machine state and local overrides are excluded", () => {
  const root = fixture();
  const excluded = [
    "dev-tools/vector/state/roots.list",
    "dev-tools/data/env/local-marker.txt",
    "dev-tools/installer/aidev_installer/__pycache__/fixture.pyc",
    "agent-kit/node_modules/fixture/index.js",
    "config/guards.local.conf",
  ];
  for (const filename of excluded) {
    write(root, filename, "synthetic non-secret marker");
  }
  track(root, excluded);
  successful(build(root));
  assert.equal(fs.existsSync(vendor(root, "dev-tools/vector/state")), false);
  assert.equal(fs.existsSync(vendor(root, "dev-tools/data/env/local-marker.txt")), false);
  assert.equal(fs.existsSync(vendor(root, "aidev_installer/__pycache__")), false);
  assert.equal(fs.existsSync(vendor(root, "agent-kit/node_modules")), false);
  assert.equal(fs.existsSync(vendor(root, "config/guards.local.conf")), false);
});

test("selected symlinks are rejected before replacing an existing snapshot", () => {
  const root = fixture();
  successful(build(root));
  write(root, `${npmPath}/vendor/sentinel.txt`, "keep existing candidate");
  fs.symlinkSync("../README.md", path.join(root, "agent-kit/linked.md"));
  track(root, ["agent-kit/linked.md"]);
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /symlink/i);
  assert.equal(fs.readFileSync(vendor(root, "sentinel.txt"), "utf8"), "keep existing candidate");
});

test("a selected parent directory replaced by a symlink is rejected", () => {
  const root = fixture();
  fs.renameSync(path.join(root, "agent-kit/model"), path.join(root, "model-backup"));
  fs.symlinkSync("../model-backup", path.join(root, "agent-kit/model"));
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /symlink/i);
});

test("credential-shaped tracked filenames are refused without reading their contents", () => {
  const root = fixture();
  // Empty synthetic marker: no key or credential is created or accessed.
  write(root, "agent-kit/fixture.pem");
  track(root, ["agent-kit/fixture.pem"]);
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /unsafe|credential|secret/i);
});

test("the npm launcher cannot be replaced by a symlink", () => {
  const root = fixture();
  const launcher = path.join(root, npmPath, "bin/ai-dev.js");
  fs.unlinkSync(launcher);
  fs.symlinkSync("../../../../README.md", launcher);
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /symlink/i);
});

test("missing tracked source fails before replacing the snapshot", () => {
  const root = fixture();
  successful(build(root));
  fs.unlinkSync(path.join(root, "agent-kit/model/runtime.json"));
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.equal(fs.readFileSync(vendor(root, "VERSION"), "utf8"), "1.0.0\n");
});

test("manifest and VERSION mismatch fails instead of silently rewriting the manifest", () => {
  const root = fixture();
  write(root, "VERSION", "2.0.0\n");
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /version.*mismatch|mismatch.*version/i);
  assert.equal(JSON.parse(fs.readFileSync(path.join(root, npmPath, "package.json"))).version, "1.0.0");
});

test("a matching v-prefixed tag is accepted", () => {
  const root = fixture();
  successful(command(root, "git", ["tag", "v1.0.0"]));
  successful(build(root));
  assert.equal(fs.readFileSync(vendor(root, "VERSION"), "utf8"), "1.0.0\n");
});

test("a mismatched v-prefixed tag is rejected", () => {
  const root = fixture();
  successful(command(root, "git", ["tag", "v2.0.0"]));
  const result = build(root);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /version.*mismatch|mismatch.*version/i);
});

test("a mismatched numeric tag is rejected", () => {
  const root = fixture();
  successful(command(root, "git", ["tag", "2.0.0"]));
  assert.notEqual(build(root).status, 0);
});

test("invalid semantic version is rejected", () => {
  const root = fixture();
  write(root, "VERSION", "01.0.0\n");
  assert.notEqual(build(root).status, 0);
});

test("rebuild removes stale vendor files and does not rewrite version metadata", () => {
  const root = fixture();
  successful(build(root));
  write(root, `${npmPath}/vendor/stale.txt`, "stale snapshot");
  const before = fs.readFileSync(path.join(root, npmPath, "package.json"), "utf8");
  successful(build(root));
  assert.equal(fs.existsSync(vendor(root, "stale.txt")), false);
  assert.equal(fs.readFileSync(path.join(root, npmPath, "package.json"), "utf8"), before);
});

test("npm pack rebuilds absent and stale vendor snapshots with public metadata", () => {
  const root = fixture();
  write(root, `${npmPath}/bin/private-working-note.txt`, "synthetic untracked marker");
  for (let iteration = 0; iteration < 2; iteration += 1) {
    const result = successful(command(path.join(root, npmPath), "npm", [
      "pack", "--json", "--pack-destination", root,
    ]));
    const [packed] = JSON.parse(result.stdout);
    const names = packed.files.map((file) => file.path);
    assert.ok(names.includes("README.md"));
    assert.ok(names.includes("LICENSE"));
    assert.ok(names.includes("vendor/aidev_installer/__init__.py"));
    assert.equal(names.includes("vendor/stale.txt"), false);
    assert.equal(names.includes("bin/private-working-note.txt"), false);
    assert.equal(names.some((name) => name.startsWith("scripts/")), false);
    const pkg = JSON.parse(fs.readFileSync(path.join(root, npmPath, "package.json")));
    assert.equal(pkg.publishConfig.access, "public");
    assert.equal(pkg.repository.directory, npmPath);
    write(root, `${npmPath}/vendor/stale.txt`, "must not ship");
  }
});
