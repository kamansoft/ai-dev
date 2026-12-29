# Quick Start — wire your repository in five minutes

ai-dev turns any git repository into an AI-ready workspace: three enforced agents (planner, implementer, verifier), guard hooks that block dangerous calls, story notes for every ticket, and everything runs in Docker — never on your host.

**Time to first value:** about 5 minutes to install, wire a repo, and see the application respond on a host port.

---

## Who this is for

Software developers and team leads who want every teammate to have the same AI tooling, committed to the repo, enforced by hooks — without configuring each editor by hand.

---

## Prerequisites

| Tool | Minimum | Why |
|------|---------|-----|
| `git` | any | repository commits |
| `bash` | any | installer and runtime scripts |
| `python3` | 3.10+ | the `ai-dev` CLI and guard hooks |
| Docker Engine | Compose 2.24+ | run applications and shared stacks |
| `curl`, `jq` | any | health checks, JSON output |

### Debian / Ubuntu

```bash
sudo apt-get update && sudo apt-get install -y \
  git bash python3 docker-ce docker-ce-cli containerd.io docker-compose-plugin curl jq
```

### macOS (Homebrew)

```bash
brew install git bash python3 curl jq
brew install --cask docker
# Then start Docker Desktop.
```

---

## Step 1 — Install the `ai-dev` CLI (once per machine)

```bash
# Allow install scripts for this package (one time per machine)
npm config set allow-scripts=@kamansoft/ai-dev --location=user

# Install the CLI globally
npm install --location=global @kamansoft/ai-dev

# Verify the install
ai-dev doctor
```

Expected output from `ai-dev doctor` lists the Python version, runtime path, toolkit version, and a guard self-test per dialect — all green.

---

## Step 2 — Wire your repository

Inside your own repository:

```bash
cd ~/projects/your-repo

# Wire tool-native configuration for your chosen AI tools
ai-dev init --yes --tools copilot,kilo,claude
```

**What just happened:** `ai-dev init` rendered the configuration each tool reads into your repo (`.github/`, `.kilo/`, `.claude/`, `AGENTS.md`, `.mcp.json`), copied the `ai-dev/` runtime folder, wired host ports and `dgit.sh` if you have a `docker-compose.yaml`, and wrote `ai-dev/install.lock.json`.

The default git policy is **git-exclude locally**: installed files are written to `.git/info/exclude` (machine-local, never committed). Use `--allow-track .claude/` to selectively commit specific paths.

---

## Step 3 — Start the shared data stack (once per machine)

```bash
ai-dev/dev-tools/data/bin/up.sh
```

Expected output: containers pull/start, Postgres + pgvector listen on `aidev-postgres:5432`.

---

## Step 4 — Build and start the application

```bash
./ai-dev/dev-tools/core/bin/run.sh up --build
```

Expected output: the application image builds (first time only), containers start on `aidev-net`, the app publishes to a host port recorded in `registry/ports.tsv`.

---

## Step 5 — Call the application (the success moment)

```bash
curl -s "http://127.0.0.1:$(awk -F'\t' '$1=="your-repo" {print $3}' /path/to/ai-dev/registry/ports.tsv)/health"
```

Expected output: a healthy JSON response (`{"status":"ok"}` or similar) from your application running inside Docker.

That's it. Your repository is wired: agents, guard hooks, story notes, and runtime — all committed (or git-excluded) and shared by every teammate.

---

## Step 6 — Install and configure the vector stack (optional, for semantic code search)

The vector stack gives your agents semantic code search, memory, and wiki via MCP. It is **opt-in**: `ai-dev` works standalone without it.

### 6.1 Pull the embedding model (once per machine)

```bash
ollama pull nomic-embed-text:v1.5
```

### 6.2 Start the vector stack (once per machine)

```bash
ai-dev/dev-tools/vector/bin/up.sh
```

Expected output: Qdrant and aperio containers start; the first run builds the image (several minutes).

### 6.3 Index your project code

```bash
# From your project root
ai-dev/dev-tools/vector/bin/reindex.sh
```

Expected output: `index: fresh` — your code is embedded into Qdrant collection `<prefix>-your-repo`.

### 6.4 Register the MCP servers (once per user)

```bash
ai-dev/dev-tools/vector/bin/mcp-register.sh --check
ai-dev/dev-tools/vector/bin/mcp-register.sh --apply
```

Then restart your editor's chat so it re-reads the agents and picks up the MCP tools. Without MCP servers, agents fall back to built-in search — that works, just less sharply.

**Status anytime:** `ai-dev/dev-tools/vector/bin/status.sh`

---

## Working with ai-dev day to day

| You want to | Command |
|-------------|---------|
| See whether installation drifted | `ai-dev verify` |
| See what would change | `ai-dev plan` (add `--json` for machine-readable) |
| Re-render after a toolkit update | `ai-dev update` |
| Remove ai-dev from this repo | `ai-dev uninstall --yes` |
| Check the machine | `ai-dev doctor` |
| List supported AI tools | `ai-dev list-tools` |

---

## The story workflow

Every ticket gets its own folder: `projects-dev-notes/<project>/<STORY-ID>/`.

1. **Restart your editor chat** after installing, so it re-reads the agents. Pick `aidev-planner`, give it the story id.
2. **Read the plan** the planner writes. Ask for changes, or approve.
3. **Open the edit window:** `ai-dev/dev-tools/core/hooks/approve.sh` (240 minutes by default). Until then, every source edit asks you.
4. **Pick `aidev-implementer`** for one phase at a time. Then **`aidev-verifier`** checks evidence, not vibes.
5. **Pushes, pull requests and merges are yours** — agents ask before the first two and never do the third.

Full details: [adoption-guide.md](adoption-guide.md)

---

## AI tool compatibility

ai-dev renders the same three agents, skills, rules and guard policy into each tool's native configuration:

| Tool | ID | Agents | Skills | Rules | Hooks | MCP | Commands |
|------|-----|--------|--------|-------|-------|-----|----------|
| GitHub Copilot | `copilot` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| Kilo Code | `kilo` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| OpenCode | `opencode` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Antigravity | `antigravity` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| Cursor | `cursor` | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| Claude Code | `claude` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

**Kilo Code, not Codex.** The `kilo` tool targets Kilo Code (https://kilocode.ai). There is no OpenAI Codex strategy in ai-dev.

Full details: [installer-tools.md](installer-tools.md)

---

## Where to go next

| Document | What it covers |
|----------|----------------|
| [adoption-guide.md](adoption-guide.md) | Step-by-step adoption: what you get, install, wire, run, work a story, remove |
| [architecture.md](architecture.md) | Full system design: players, concepts, network, story lifecycle, RAG vector stack, installer CLI |
| [installer-tools.md](installer-tools.md) | What each AI tool receives, limitations, guard dialects, how to add a tool |
| [vector-stack-memory-guide.md](vector-stack-memory-guide.md) | Complete vector stack (Qdrant + aperio) reference: index, search, memory, MCP |
| [packaging.md](packaging.md) | npm packaging, vendor snapshot, versioning, release flow |
| [glossary.md](glossary.md) | Alphabetical glossary of all terms |
| [add-a-standards-pack.md](add-a-standards-pack.md) | Adding a new language standards pack |
| [ai-fluency-4d-compliance.md](ai-fluency-4d-compliance.md) | Anthropic AI Fluency 4D Framework compliance analysis |

---

## License

This project is licensed under the [MIT License](../LICENSE) — OSI-approved, used by Babel, .NET, and Rails.

Copyright (c) 2026 Kamansoft.
