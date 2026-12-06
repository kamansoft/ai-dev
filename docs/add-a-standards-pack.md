# Add a standards pack (a new language)

A **standards pack** tells agents how to write code in one language: a digest of the language's public standards, the tools that enforce them, and the
mistakes reviewers flag. Adding one touches seven places. The list below is the whole job; the existing packs are the template.

For how standards packs relate to the AI Fluency 4D Framework, see [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md#2-description-effectively-describing-goals-to-prompt-useful-ai-behaviors).

```mermaid
flowchart LR
  S["1 language setting<br/>templates/languages/&lt;lang&gt;.env"] --> D["2 detection<br/>profile.sh"]
  D --> P["3 the pack<br/>skills/aidev-coding-standards/references/&lt;lang&gt;.md"]
  P --> I["4 instruction<br/>instructions/aidev-&lt;lang&gt;.instructions.md"]
  I --> M["5 manifest row<br/>lang:&lt;lang&gt;"]
  M --> U["7 ub-mode<br/>LANG_UB_*, manifest tokens"]
  U --> T["tests and a sample"]
```

## 1. Research first, write second

Read the **primary sources** (the language's own documentation, its standards documents, the tools' manuals) and note the date and the version
you saw. Check current versions on the registries instead of trusting memory: this has already gone wrong once for every ecosystem. Tag every rule:

- **[official]**: the standard or documentation says so;
- **[default]**: a tool's default or recommended setting;
- **[convention]**: community practice, not a rule. A convention loses to the repository.

Do not write a rule you could not verify; say so in the standards index instead.

## 2. The seven edits

| # | File | What to add |
| --- | --- | --- |
| 1 | `dev-tools/core/templates/languages/<lang>.env` | `LANG_PACK=<lang>`, `LANG_APP_PORT=<default container port>`, `LANG_SOURCE_DIRS="src ..."` (folders the vector stack indexes, first that exists wins) |
| 2 | `dev-tools/core/bin/lib/profile.sh` | the name in `KNOWN_LANGUAGES`; a line in `detect_language` (which file identifies the language: put it before any broader match); a branch in `detect_profile` if repositories of this language should become `node`-like application profiles |
| 3 | `agent-kit/skills/aidev-coding-standards/references/<lang>.md` | start from `python.md`: *Seen <date>*, *Read the repository first*, numbered tagged rules (at least 12), *Deviations reviewers flag*, *Enforcement* (commands and the config files they need). Add the language to the table in that skill's `SKILL.md` and to `standards-index.md` (sources, versions seen, what was not verified) |
| 4 | `agent-kit/instructions/aidev-<lang>.instructions.md` | `applyTo: "**/*.<ext>"` and the 6 to 10 rules most often broken, pointing to the pack |
| 5 | `agent-kit/manifest.tsv` | a row linking that instruction with the profile token `lang:<lang>` |
| 6 | `config/guards.conf` and `dev-tools/core/hooks/aidev-guards.py` | add the language's toolchain commands to the built-in host-tool list (`DEFAULT_HOST_TOOLS`), so they run in Docker |
| 7 | `dev-tools/core/templates/languages/<lang>.env` and `agent-kit/manifest.tsv` | **ub-mode:** add the language's `lang:` token to the `aidev-ub-mode` row. When crapper, dryer and mutator support the language (Clojure, Java, Go, TypeScript, Rust, Python, Swift), also set `LANG_UB_GATES=yes` and `LANG_UB_TEST_CMD`, `LANG_UB_COVERAGE_CMD` (writes `lcov.info` under `target/coverage/`), `LANG_UB_APP_WORKDIR`, `LANG_UB_KEEP_IMAGE_DIRS`, and add the token to the `aidev-quality-gates`, `aidev-architecture-diagrams` and `aidev-ub-mode.instructions.md` rows. Prove it on the sample with `tests/phase7-quality.sh` |

A tool that a project may run on the host is an exception for that project: `allow-host-tool <name>` in `config/guards.local.conf`, not a change to the toolkit.

## 3. Prove it

1. **Write a sample** in `examples/<name>/` (a few endpoints, tests, the tool configs the pack names) and run **every command of the pack's Enforcement
   section** against it in a container. Fix the pack or the sample until they agree: the three existing samples each found a real problem this way
   (a PHPStan `mixed`, a Vitest decorator limit, an ESLint config rule).
2. Add the language to `tests/phase4-verify.sh`: a fixture repository in the install section, the instruction linked for it and not for the others.
3. Add a detection case to `tests/phase1-verify.sh`.
4. Run `tests/check-isolation.sh`, `tests/phase1-verify.sh`, `tests/phase4-verify.sh`, `tests/phase4-guards.sh`.

## 4. Refreshing a pack later

Versions and defaults change. Re-read the sources, change the version table and the date, update every rule whose source changed, and run the
sample's commands again. The procedure is also at the end of `standards-index.md`.
