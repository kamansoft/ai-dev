# Installer tools

The `ai-dev` CLI renders one canonical kit into each tool's native configuration. This page is the reference for the
supported tools, their limitations and the recipe for adding another one.

## Install dependencies

The toolkit needs only a few host tools; everything else runs in Docker.

| Dependency | Minimum | Why |
|---|---|---|
| Docker Engine | Compose 2.24 or newer | builds and runs the application, the data stack and the vector stack |
| `git` | any | repositories, commits, the default branch |
| `bash` | any | the installer and runtime scripts |
| `curl` | any | health checks, HTTP probes |
| `jq` | any | JSON output (`--json`) and the registry |
| `python3` | 3.10 or newer | the `ai-dev` CLI and the guard hooks |
| Ollama | `nomic-embed-text:v1.5` | the vector stack embeddings (host port 11434) |

### Debian / Ubuntu

```bash
sudo apt-get update && sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io docker-compose-plugin \
  git bash curl jq python3
```

### macOS (Homebrew)

```bash
brew install --cask docker
brew install git curl jq python3
```

Then start Docker Desktop and pull the embedding model once:

```bash
ollama pull nomic-embed-text:v1.5
```

## Install a repository (the `ai-dev` CLI)

Entry point: `dev-tools/core/bin/ai-dev` (a bash shim that runs `python3 -m aidev_installer`). Run it from inside the repository you want to wire.

```text
ai-dev <command> [options]

  init        interactive wizard (default when TTY and no lock); non-interactive with --yes + flags
  update      re-render installed artifacts from the current toolkit (three-way decision against install.lock.json)
  verify      drift check, read-only; alias: check; --json
  uninstall   remove artifacts owned by ai-dev; --tool ID removes only one tool
  plan        print artifacts and diffs without writing (dry run)
  list-tools  list registered installation strategies with detection evidence
  doctor      python version, runtime path, toolkit version, guard self-test per dialect
```

Options (apply to every command that takes them):

| Option | Meaning |
|---|---|
| `--tools copilot,kilo,opencode,antigravity,cursor,claude` | comma-separated tools to install |
| `--components agents,skills,rules,hooks,mcp,commands` | comma-separated components to install |
| `--profile X` | force the project profile (compose-app, terraform, library, node, python, php, plain) |
| `--language Y` | force the language (nestjs-typescript, typescript, python, php, none) |
| `--gitignore[=local\|shared]` | exclude installed files from git (local = `.git/info/exclude`, shared = `.gitignore`); default is to commit them |
| `--yes` | accept confirmations; run non-interactively |
| `--dry-run` | show changes without writing |
| `--json` | emit machine-readable JSON |
| `--force` | replace unowned files |
| `--theirs` | prefer toolkit content on conflict |
| `--rewrite-jsonc` | allow JSONC comments to be discarded during rewrite |

Exit codes: `0` ok · `1` drift/conflict · `2` refused or bad usage.

### Typical flow

```bash
cd ~/projects/your-repo
/path/to/ai-dev/dev-tools/core/bin/ai-dev init --yes --tools copilot,kilo,claude
/path/to/ai-dev/dev-tools/core/bin/install.sh
/path/to/ai-dev/dev-tools/data/bin/up.sh
/path/to/ai-dev/dev-tools/core/bin/run.sh up --build
```

`ai-dev init` asks (or takes `--yes`) which tools to install. The wizard prints what it detected: the **profile** (what kind of
repository) and the **language** (which standards pack). Override a wrong guess with `--profile` / `--language`.

`ai-dev verify` is read-only and exits 1 when installed artifacts drifted from the lock. `ai-dev update` re-renders from the
current toolkit and applies the three-way update decision (unchanged → nothing, locally edited → kept and reported, both sides
changed → written next to the original as `.ai-dev-new` and reported as a conflict). `ai-dev uninstall --yes` removes everything
ai-dev installed and leaves your story notes untouched.

## What the installer writes

Every tool gets the same three agents (`aidev-planner`, `aidev-implementer`, `aidev-verifier`), the same selected
skills, the same always-on rules and the same guard policy. What differs is where each tool expects that material
and how it expresses a permission.

| Tool | Agents | Skills | Rules | Hooks | MCP | Commands |
|---|---|---|---|---|---|---|
| GitHub Copilot | `.github/agents/*.agent.md` | `.github/skills/` | `AGENTS.md`, `.github/instructions/` | `.github/hooks/aidev-guards.json` | `.mcp.json` | None |
| Kilo Code | `.kilo/agents/*.md` | `.agents/skills/` | `AGENTS.md`, `kilo.jsonc` | `.kilo/plugin/aidev-guards.ts` | `kilo.jsonc` | `.kilo/commands/` |
| OpenCode | `.opencode/agents/*.md` | `.agents/skills/` | `AGENTS.md`, `opencode.json` | `.opencode/plugins/aidev-guards/` | `opencode.json` | `.opencode/commands/` |
| Antigravity | `.agents/agents/*.md` | `.agents/skills/` | `AGENTS.md`, `.agents/rules/` | `.agents/hooks.json` | `.agents/mcp_config.json` | Skills only |
| Cursor | `.cursor/agents/*.md` | `.agents/skills/` | `AGENTS.md`, `.cursor/rules/*.mdc` | `.cursor/hooks.json` | `.cursor/mcp.json` | None |
| Claude Code | `.claude/agents/*.md` | `.claude/skills/` | `CLAUDE.md`, shared `AGENTS.md` | `.claude/settings.json` | `.mcp.json` | `.claude/commands/` |

`AGENTS.md` and `.agents/skills/` are **shared artifacts**. The planner emits them once and records every owning tool in
the lock file, so two tools never fight over the same bytes.

The project also receives an `ai-dev/` folder with the runtime scripts the agents call, the vendored guard hooks, the
project-owned `guards.local.conf` file and `ai-dev/install.lock.json`.

## Guard dialects

The guard policy (G1 to G9) is one implementation; only the input and output shape change per tool.

| Dialect | Hook file | Block signal | Crash behaviour |
|---|---|---|---|
| `claude` (default) | `.claude/settings.json` | `permissionDecision: deny` | Denies |
| `copilot` | `.github/hooks/aidev-guards.json` | `permissionDecision: deny` | Denies |
| `cursor` | `.cursor/hooks.json` | `permission: deny` | Denies |
| `antigravity` | `.agents/hooks.json` | `decision: deny` | Self-denies |
| `plugin-json` | Kilo and OpenCode plugins | `throw` or `effect: deny` | Denies |

The vendored adapter is `dev-tools/core/hooks/aidev_guard_io.py`; the guard scripts accept `--dialect`.

## Limitations

- **Copilot**: the VS Code Local harness is removed in February 2027. The Copilot CLI reads `.agents/skills`, while this
  installer emits `.github/skills` for the VS Code extension. The legacy `.vscode/mcp.json` file is written only when the
  developer answers yes to the Copilot option.
- **Kilo Code**: permissions use globs and the **last match wins**, so every catch-all deny is written first. Kilo keeps
  the OpenCode V1 schema, so its configuration file is separate from OpenCode's.
- **OpenCode**: only the V2 schema is emitted. Agent files never contain V1 keys such as `tools`, `model` or `temperature`.
- **Antigravity**: the hook protocol **fails open**, so the guard denies itself on any internal error. Rules carry a
  `trigger` and a size limit of 24000 bytes.
- **Cursor**: Cursor cannot restrict the tools of the planner or verifier beyond `readonly`, so the guard hook is the
  only enforcement. Cursor commands stay disabled until the behaviour is verified.
- **Claude Code**: Claude Code cannot read the shared `.agents/skills` tree, so it receives its own `.claude/skills`
  copy. Claude Code and Copilot share one `.mcp.json` file; both strategies emit the same payload so the planner can
  deduplicate it.

## Unverified capabilities

A capability that was not confirmed in the real tool stays behind a flag and is never emitted by default. The external
spike checklist lives in the story folder of the cross-platform installer and records the evidence per tool.

## Add a tool

1. **Strategy**: create `dev-tools/installer/aidev_installer/strategies/<id>.py`, subclass `ToolStrategy` and decorate the
   class with `@register_strategy`. Implement `detect` and `plan`; `plan` must be pure and must not write to disk.
2. **Templates**: put the tool's templates under `dev-tools/installer/templates/<id>/`.
3. **Golden test**: add `tests/installer/test_strategy_<id>.py` with a golden tree under `tests/installer/golden/<id>/`.
   The harness in `tests/installer/strategy_harness.py` renders the artifacts and compares them with the tree.
4. **Documentation**: add a row to the tables on this page.

No core, wizard or other strategy changes are needed: the registry discovers the module, the wizard lists the tool and
the planner merges its artifacts with the rest.
