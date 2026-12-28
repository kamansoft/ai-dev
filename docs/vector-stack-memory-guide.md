# ai-dev Vector Stack & Memory Guide

Complete reference for using the shared vector stack (Qdrant + aperio) with wired projects. Based on `dev-tools/vector/README.md` and practical testing.

---

## Overview

The ai-dev toolkit provides a **shared vector stack** — one container per machine, shared by every wired project:

- **Qdrant** — vector database for code search (semantic code indexing)
- **aperio** — memory and wiki (LLM-authored, memory-backed)
- **Three MCP servers** — `qdrant`, `better-qdrant`, `aperio` (started on demand by editors)

Projects are isolated inside the shared container:
| Resource | Per-Project Scope |
|----------|-------------------|
| Code index | Qdrant collection `<prefix>-<project>` (e.g., `aidev-listomenu-api`) |
| Memory/wiki | SQLite database `/data/aperio/<project>/` |
| Notes access | `/notes/<project>` only (project's `projects-dev-notes/<project>/`) |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    aidev-vector container                        │
│  ┌─────────────┐  ┌──────────────────┐  ┌────────────────────┐  │
│  │   Qdrant    │  │   aperio (MCP)   │  │ better-qdrant MCP  │  │
│  │  (6333)     │  │  memory + wiki   │  │  general access    │  │
│  └──────┬──────┘  └────────┬─────────┘  └─────────┬──────────┘  │
│         │                  │                       │             │
│  ┌──────▼──────────────────▼───────────────────────▼─────────┐  │
│  │                    Shared Volumes                          │  │
│  │  <prefix>-qdrant-storage  <prefix>-aperio-data            │  │
│  │  <prefix>-aperio-cache (embedding model ~320MB)           │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
         ▲                    ▲                    ▲
    Project A            Project B            Project C
  (aidev-projA)        (aidev-projB)        (aidev-projC)
```

**Key isolation guarantees:**
- Each project has its own Qdrant collection (prefixed)
- Each project has its own aperio SQLite database directory
- aperio file tools restricted to `/notes/<project>` only
- Code search only accesses indexed source directory

---

## Quick Start

### 1. Start the Vector Stack (once per machine)

```bash
# From any wired project root
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/up.sh

# First run: builds image (several minutes), downloads embedding model
# Subsequent runs: starts in seconds
```

### 2. Index Your Project Code

```bash
# From your project root (e.g., listomenu-api)
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/reindex.sh

# Or with options:
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/reindex.sh --project listomenu-api --path src
```

### 3. Register MCP Servers (once per user)

```bash
# Check status
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/mcp-register.sh --check

# Apply/register all three servers
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/mcp-register.sh --apply

# Entries go to ~/.copilot/mcp-config.json (or $COPILOT_HOME)
# Restart editor/Copilot after registering
```

### 4. Verify Status

```bash
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/status.sh

# JSON output for scripts
/home/lemys/projects/personal/kamansoft/ai-dev/dev-tools/vector/bin/status.sh --json
```

---

## Commands Reference

All scripts in `ai-dev/dev-tools/vector/bin/`:

| Script | Purpose | Key Options |
|--------|---------|-------------|
| `up.sh [--rebuild]` | Start stack, build image if needed | `--rebuild` forces rebuild |
| `reindex.sh [--project N] [--path DIR]` | Index project source code | `--project` name, `--path` source dir |
| `status.sh [--json]` | Show container, collections, memory, freshness | `--json` for machine output |
| `reset.sh [--project N] [--memory --yes] [--all --yes]` | Delete collection and/or memory | `--memory --yes` deletes aperio DB |
| `call.sh <server> --list` | List MCP tools on server | server: `qdrant`, `better-qdrant`, `aperio` |
| `call.sh <server> <tool> '<json>'` | Call MCP tool directly | See tool schemas below |
| `mcp-register.sh --check/--apply/--remove <name>` | Manage editor MCP entries | |
| `mcp-launch.sh <server>` | Internal: editor launches this | Not for manual use |
| `print-mcp-config.sh` | Print MCP config for manual setup | Don't commit output |
| `down.sh [--volumes --yes]` | Stop container, keep volumes by default | `--volumes --yes` deletes everything |

---

## MCP Tools Reference

### Qdrant Server (`call.sh qdrant ...`)

**Code search tools:**
```bash
# Search indexed codebase
call.sh qdrant search_code '{"path": "/path/to/project", "query": "authentication logic", "limit": 10, "fileTypes": [".ts"], "pathPattern": "src/**"}'

# Index codebase
call.sh qdrant index_codebase '{"path": "/path/to/project", "forceReindex": true}'

# Re-index only changes
call.sh qdrant reindex_changes '{"path": "/path/to/project"}'

# Get index status
call.sh qdrant get_index_status '{"path": "/path/to/project"}'

# Clear index
call.sh qdrant clear_index '{"path": "/path/to/project"}'
```

**Git history tools:**
```bash
# Index git commits
call.sh qdrant index_git_history '{"path": "/path/to/repo", "maxCommits": 5000, "sinceDate": "2024-01-01"}'

# Search git history
call.sh qdrant search_git_history '{"path": "/path/to/repo", "query": "fix null pointer", "limit": 10, "commitTypes": ["fix", "feat"]}'

# Index new commits only
call.sh qdrant index_new_commits '{"path": "/path/to/repo"}'
```

**Combined/Federated search:**
```bash
# Code + git correlation
call.sh qdrant contextual_search '{"path": "/path/to/repo", "query": "authentication", "codeLimit": 5, "gitLimit": 5}'

# Search multiple repos
call.sh qdrant federated_search '{"paths": ["/repo1", "/repo2"], "query": "error handling", "searchType": "both", "limit": 20}'
```

**Collection management:**
```bash
# List all collections
call.sh qdrant list_collections '{}'

# Get collection info
call.sh qdrant get_collection_info '{"name": "aidev-myproject"}'

# Create collection
call.sh qdrant create_collection '{"name": "my-collection", "distance": "Cosine", "enableHybrid": true}'

# Semantic/hybrid search on arbitrary collection
call.sh qdrant semantic_search '{"collection": "my-collection", "query": "search terms", "limit": 10}'
call.sh qdrant hybrid_search '{"collection": "my-collection", "query": "search terms", "limit": 10}'
```

### Aperio Server (`call.sh aperio ...`)

**Memory tools:**
```bash
# Save a memory (direct)
call.sh aperio remember '{"title": "Project X uses PostgreSQL", "content": "Project X connects to Postgres on port 5432", "type": "project", "importance": 5, "tags": ["project-x", "database"]}'

# Propose memory (user reviews first)
call.sh aperio propose_memory '{"title": "Decision: use Bun", "content": "Team decided to use Bun for faster installs", "type": "decision", "importance": 4, "tags": ["project-x", "decision"]}'

# Recall memories (semantic search)
call.sh aperio recall '{"query": "database connection", "limit": 10, "type": "project", "tags": ["project-x"]}'

# Update memory
call.sh aperio update_memory '{"id": "uuid", "title": "New title", "content": "Updated content", "tags": ["updated"]}'

# Forget/delete memory
call.sh aperio forget '{"id": "uuid"}'
```

**Self-memory (agent-only, local-only):**
```bash
call.sh aperio self_remember '{"content": "Learned that project X uses Prisma", "importance": 4, "tags": ["project-x"]}'
call.sh aperio self_recall '{"query": "Prisma", "limit": 5}'
call.sh aperio self_update '{"id": "uuid", "content": "Updated note"}'
call.sh aperio self_forget '{"id": "uuid"}'
```

**Wiki tools:**
```bash
# Create/update wiki article (cites memories)
call.sh aperio wiki_write '{"slug": "project-x-overview", "title": "Project X Overview", "summary": "Backend API for Project X", "body_md": "# Project X\n\nUses [[mem:uuid]] for database.", "tags": ["project-x"], "source_memory_ids": ["uuid"]}'

# Get wiki article
call.sh aperio wiki_get '{"slug": "project-x-overview"}'

# Search wiki
call.sh aperio wiki_search '{"query": "database", "limit": 10}'

# List wiki articles
call.sh aperio wiki_list '{"limit": 20, "status": "fresh"}'

# Propose wiki (draft for review)
call.sh aperio propose_wiki '{"slug": "...", "title": "...", "body_md": "...", "source_memory_ids": ["..."]}'
```

**File tools (restricted to `/notes/<project>/`):**
```bash
call.sh aperio read_file '{"path": "/notes/project-x/file.md"}'
call.sh aperio write_file '{"path": "/notes/project-x/file.md", "content": "..."}'
call.sh aperio append_file '{"path": "/notes/project-x/file.md", "content": "\nNew line"}'
call.sh aperio edit_file '{"path": "/notes/project-x/file.md", "old_string": "old", "new_string": "new"}'
call.sh aperio grep_files '{"path": "/notes/project-x", "pattern": "search"}'
```

**Other tools:**
```bash
# Web search
call.sh aperio web_search '{"query": "latest React features"}'

# Run scripts
call.sh aperio run_python_script '{"path": "/notes/project-x/script.py"}'
call.sh aperio run_node_script '{"path": "/notes/project-x/script.js"}'

# Database tools
call.sh aperio db_query '{"connection": "default", "query": "SELECT * FROM table"}'
```

---

## Project Configuration

Each wired project has `ai-dev/projects-dev-notes/<project>/local-dev/project.env`:

```bash
# Auto-populated by ai-dev init
AIDEV_PROJECT=listomenu-api
AIDEV_REPO_PATH=/home/lemys/projects/personal/kamansoft/listomenu-api
AIDEV_PROFILE=compose-app
AIDEV_LANGUAGE=nestjs-typescript
AIDEV_SOURCE_DIR=src          # What gets indexed
AIDEV_INDEX_EXCLUDES_EXTRA=   # Extra exclusions (comma-separated)
```

**Add project-specific exclusions:**
```bash
# In project.env
AIDEV_INDEX_EXCLUDES_EXTRA=secrets/,.env.local,custom-secrets/
```

---

## Memory Types & Usage

| Type | Purpose | Example |
|------|---------|---------|
| `fact` | Verifiable information | "API runs on port 5000" |
| `preference` | User/team preferences | "Use Bun over npm" |
| `project` | Project-specific knowledge | "listomenu-api uses Prisma" |
| `decision` | Architectural decisions | "Chose NestJS for DI" |
| `solution` | Problem solutions | "Fixed race condition with mutex" |
| `source` | External references | "Prisma docs: https://..." |
| `person` | People info | "Alice owns auth module" |
| `inference` | Derived conclusions | "Likely bottleneck in DB" |
| `workflow` | Process descriptions | "Deploy: build → test → push" |

**Importance scale:** 1 (low) → 5 (critical)

**Tags:** Free-form, used for filtering recall

---

## Common Workflows

### 1. New Project Setup
```bash
# 1. Wire project to ai-dev (creates symlinks, project.env, compose override)
ai-dev init --yes --profile compose-app --language nestjs-typescript --tools copilot

# 2. Start vector stack (once per machine)
ai-dev/dev-tools/vector/bin/up.sh

# 3. Index project code
ai-dev/dev-tools/vector/bin/reindex.sh

# 4. Register MCP servers (once per user)
ai-dev/dev-tools/vector/bin/mcp-register.sh --apply

# 5. Restart editor, verify in Copilot Chat
```

### 2. Daily Development
```bash
# Check status
ai-dev/dev-tools/vector/bin/status.sh

# Re-index after significant changes
ai-dev/dev-tools/vector/bin/reindex.sh

# Search code
ai-dev/dev-tools/vector/bin/call.sh qdrant search_code '{"path": "/project", "query": "user authentication"}'

# Save important findings
ai-dev/dev-tools/vector/bin/call.sh aperio remember '{"title": "Found auth bug", "content": "Race condition in token refresh", "type": "solution", "tags": ["project-x", "auth"]}'
```

### 3. Creating Wiki Documentation
```bash
# 1. Save supporting memories
ai-dev/dev-tools/vector/bin/call.sh aperio remember '{"title": "Auth flow", "content": "OAuth2 with PKCE...", "type": "fact", "tags": ["project-x"]}'

# 2. Write wiki citing memories
ai-dev/dev-tools/vector/bin/call.sh aperio wiki_write '{
  "slug": "auth-flow",
  "title": "Authentication Flow",
  "summary": "OAuth2 PKCE implementation",
  "body_md": "# Auth Flow\n\nUses [[mem:uuid1]] and [[mem:uuid2]]",
  "source_memory_ids": ["uuid1", "uuid2"],
  "tags": ["project-x", "auth"]
}'
```

### 4. Cross-Project Search (Federated)
```bash
# Search multiple indexed projects
ai-dev/dev-tools/vector/bin/call.sh qdrant federated_search '{
  "paths": [
    "/home/lemys/projects/personal/kamansoft/listomenu-api",
    "/home/lemys/projects/other-project"
  ],
  "query": "error handling middleware",
  "searchType": "both",
  "limit": 20
}'
```

---

## Troubleshooting

### Stack Won't Start
```bash
# Check Docker
docker ps -a | grep aidev-vector

# Check logs
docker logs aidev-vector

# Force rebuild
ai-dev/dev-tools/vector/bin/up.sh --rebuild
```

### Ollama Connection Issues
```bash
# Verify Ollama running
curl http://localhost:11434/api/tags

# Check model available
curl http://localhost:11434/api/show -d '{"name": "nomic-embed-text:v1.5"}'

# Force host IP in ai-dev.env or ai-dev.local.env
AIDEV_OLLAMA_HOST_IP=192.168.x.x
```

### Indexing Problems
```bash
# Check what's excluded
cat ai-dev/config/index-excludes.txt

# Check project extras
cat ai-dev/projects-dev-notes/myproject/local-dev/project.env | grep EXCLUDE

# Force reindex
ai-dev/dev-tools/vector/bin/reindex.sh --project myproject --force
```

### Memory Not Found
```bash
# Check which project's memory you're in
ai-dev/dev-tools/vector/bin/status.sh

# List all memories
ai-dev/dev-tools/vector/bin/call.sh aperio recall '{"query": "", "limit": 100}'

# Search by tag
ai-dev/dev-tools/vector/bin/call.sh aperio recall '{"query": "term", "tags": ["my-tag"]}'
```

### MCP Servers Not Appearing in Editor
```bash
# Verify registration
ai-dev/dev-tools/vector/bin/mcp-register.sh --check

# Re-register
ai-dev/dev-tools/vector/bin/mcp-register.sh --apply

# Restart editor completely (not just reload)
# Check ~/.copilot/mcp-config.json exists and has entries
```

---

## Separation from Other Toolkits

The ai-dev vector stack is **completely independent** from other toolkits (e.g., accelerate-dev):

| Aspect | ai-dev | accelerate-dev |
|--------|--------|----------------|
| Container | `aidev-vector` | accelerate's vector-stack |
| Prefix | `aidev-` | `ali-` |
| Volumes | `aidev-vector-data`, `aidev-vector-cache` | Separate volumes |
| Qdrant Collections | `aidev-<project>` | `ali-<project>` |
| Aperio DBs | `/data/aperio/<project>/` | Separate directories |
| Network | `aidev-net` | Separate network |

Projects wired to ai-dev **only see** their own collections and memory.

---

## Best Practices

1. **Index regularly** — Run `reindex.sh` after significant code changes
2. **Tag memories** — Use consistent tags (`project-name`, `domain`, `type`)
3. **Cite memories in wiki** — Use `[[mem:uuid]]` for traceability
4. **Use project-scoped recall** — Filter by `tags: ["project-name"]`
5. **Don't commit MCP config** — `mcp-register.sh` manages user-level config
6. **Restart editor after MCP changes** — Required for new servers to load
7. **Monitor freshness** — `status.sh` shows `fresh`/`stale`/`never` per project

---

## File Locations Summary

```
ai-dev/
├── dev-tools/vector/
│   ├── bin/                    # All CLI scripts
│   ├── docker-compose.vector.yml
│   ├── Dockerfile.vector
│   ├── mcp/                    # MCP server code
│   ├── state/                  # Runtime state
│   │   ├── projects.json       # Project → collection mapping
│   │   ├── roots.list          # Workspace roots
│   │   └── compose.roots.yml
│   └── README.md               # This source document
├── config/
│   ├── ai-dev.env              # Default configuration
│   ├── ai-dev.local.env        # Machine overrides (gitignored)
│   ├── index-excludes.txt      # Global exclusions
│   └── guards.conf             # Hook protection rules
├── projects-dev-notes/
│   └── <project>/
│       └── local-dev/
│           └── project.env     # Project knobs (AIDEV_*)
└── docs/
    └── vector-stack-memory-guide.md   # This document
```

---

## Quick Reference Card

```bash
# Status check
aidev-vector-status() {
  ai-dev/dev-tools/vector/bin/status.sh
}

# Search code
aidev-code-search() {
  ai-dev/dev-tools/vector/bin/call.sh qdrant search_code "{\"path\": \"$(pwd)\", \"query\": \"$1\", \"limit\": 10}"
}

# Save memory
aidev-remember() {
  ai-dev/dev-tools/vector/bin/call.sh aperio remember "{\"title\": \"$1\", \"content\": \"$2\", \"type\": \"project\", \"importance\": 4, \"tags\": [\"$(basename $(pwd))\"]}"
}

# Recall memories
aidev-recall() {
  ai-dev/dev-tools/vector/bin/call.sh aperio recall "{\"query\": \"$1\", \"tags\": [\"$(basename $(pwd))\"], \"limit\": 10}"
}

# Get wiki
aidev-wiki() {
  ai-dev/dev-tools/vector/bin/call.sh aperio wiki_get "{\"slug\": \"$1\"}"
}
```

Add to your shell RC for quick access!