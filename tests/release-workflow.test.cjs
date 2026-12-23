"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const root = path.resolve(__dirname, "..");
const tooling = path.join(root, "dev-tools/release");
function workflow() {
  const YAML = require(require.resolve("yaml", { paths: [tooling] }));
  const text = fs.readFileSync(path.join(root, ".github/workflows/npm-publish.yml"), "utf8");
  return { document: YAML.parse(text), text };
}
test("container jobs trust only the physical checkout before project commands", () => {
  const { document: w } = workflow();
  for (const [name, job] of Object.entries(w.jobs)) {
    const checkout = job.steps.findIndex((step) => step.uses?.startsWith("actions/checkout@"));
    const trust = job.steps.findIndex((step) => step.name === "Trust checked-out workspace for container Git");
    assert.equal(trust, checkout + 1, `${name}: trust must follow checkout immediately`);
    assert.equal(job.steps[trust].run, 'git config --global --add safe.directory "$(pwd -P)"');
  }
});
test("workflow triggers all main changes and queues them without cancellation", () => {
  const { document: w } = workflow();
  assert.deepEqual(w.on.push.branches, ["main"]);
  assert.deepEqual(w.on.pull_request.branches, ["main"]);
  assert.ok(Object.hasOwn(w.on, "workflow_dispatch"));
  assert.equal(w.on.push.paths, undefined);
  assert.equal(w.concurrency.queue, "max");
  assert.equal(w.concurrency["cancel-in-progress"], false);
  assert.match(w.env.TEST_TMP, /projects-dev-notes\/ai-dev\/ai-dev-101\/tmp/);
  assert.equal(w.env.AIDEV_TEST_TMP, undefined);
});
test("pull requests validate read-only and cannot mint publishing credentials", () => {
  const { document: w } = workflow();
  assert.deepEqual(w.permissions, { contents: "read" });
  assert.equal(w.jobs.validate.permissions?.["id-token"], undefined);
  assert.equal(w.jobs.release.permissions["id-token"], "write");
  assert.equal(w.jobs.release.permissions.contents, "write");
  assert.match(w.jobs.release.if, /refs\/heads\/main/);
  assert.match(w.jobs.release.if, /push/);
  assert.match(w.jobs.release.if, /workflow_dispatch/);
  assert.ok(w.jobs.release.needs.includes("validate"));
  assert.equal(w.jobs.release.steps.filter((step) => step.run?.includes("npm run release")).length, 1);
  assert.match(w.jobs.release.steps.find((step) => step.name === "Install locked release tooling").run, /mkdir -p "\$TEST_TMP"/);
  assert.ok(w.jobs.release.steps.find((step) => step.name === "Retain verified package and recovery evidence").uses);
});
test("all project tooling runs in pinned containers with pinned actions", () => {
  const { document: w, text } = workflow();
  for (const job of Object.values(w.jobs)) {
    assert.equal(job["runs-on"], "ubuntu-latest");
    assert.match(job.container.image, /^node:24\.\d+\.\d+-bookworm-slim$/);
    for (const step of job.steps.filter((step) => step.uses)) {
      assert.match(step.uses, /@[0-9a-f]{40}$/);
    }
  }
  assert.doesNotMatch(text, /(?<!secrets\.)NPM_TOKEN(?!:)|NODE_AUTH_TOKEN|git push .*main|pull_request_target/);
  assert.match(text, /persist-credentials: false/);
});
test("configuration uses numeric tags, private tooling and fallback plus standard analysis", () => {
  const pkg = JSON.parse(fs.readFileSync(path.join(tooling, "package.json")));
  assert.equal(pkg.private, true);
  const config = require(path.join(tooling, "release.config.cjs"));
  assert.deepEqual(config.branches, ["main"]);
  assert.equal(config.tagFormat, "${version}");
  assert.ok(config.plugins.includes("@semantic-release/commit-analyzer"));
  assert.ok(config.plugins.some((plugin) => typeof plugin === "string" && plugin.endsWith("policy.cjs")));
  assert.equal(config.plugins.some((plugin) => JSON.stringify(plugin).includes("@semantic-release/git\"")), false);
});
