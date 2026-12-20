"use strict";

const path = require("node:path");
const { artifactDirectory } = require("./policy.cjs");

module.exports = {
  branches: ["main"],
  repositoryUrl: "https://github.com/kamansoft/ai-dev.git",
  tagFormat: "${version}",
  plugins: [
    "@semantic-release/commit-analyzer",
    path.join(__dirname, "policy.cjs"),
    "@semantic-release/release-notes-generator",
    ["@semantic-release/npm", { pkgRoot: "../installer/npm", tarballDir: artifactDirectory }],
    ["@semantic-release/github", {
      assets: [path.join(artifactDirectory, "*.tgz"), path.join(artifactDirectory, "release-manifest.json")],
      successComment: false, failComment: false, failTitle: false, releasedLabels: false,
    }],
  ],
};
