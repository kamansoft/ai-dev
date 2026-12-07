---
name: aidev-vector-stack
description: Search code and recall project memory through the shared vector stack (Qdrant code index + aperio memory/wiki) before reading files - resolution order, freshness check, reindex rules, story context storage. Use when looking for code/concepts/prior decisions, search results seem stale, or before indexing/resetting. Trigger keywords: "vector stack", "code search", "memory", "aperio", "Qdrant", "reindex", "freshness", "MCP".
---

# Vector Stack

One container (`<prefix>-vector`, default `aidev-vector`) serves every wired project: code index = Qdrant collection `<prefix>-<project>`, memory/wiki = private aperio store per project. MCP tools (`aidev-qdrant`, `aidev-better-qdrant`, `aidev-aperio`) reach it via `ai-dev/dev-tools/vector/bin/mcp-launch.sh`, registered once per user (developer runs `mcp-register.sh --apply`; agents never do). If tools absent from tool list, say so once and use built-in search.

## Read First

Before using vector stack:
1. Read project's `AIDEV_SOURCE_DIR` from `local-dev/project.env` (indexed folder: `src` or `.` by language)
2. Run `ai-dev/dev-tools/vector/bin/status.sh --json` to check freshness (`fresh`, `stale` + `filesChangedSinceIndex`, `never`, `unknown`)
3. If `stale`, tell developer and ask before reindexing

## Process

### Resolution Order (stop when you have enough)
1. `aperio recall` — memory by key concept
2. `aperio wiki_search` — wiki pages for same concept
3. `qdrant search_code` — 3-5 targeted queries (pass `path` = repository root)
4. `better-qdrant search` — schemas, interfaces, edge cases
5. Read only files surfaced by 1-4
6. `docs/` only if 1-5 not enough

**If 1-4 answer the question, answer.** Do not open files to "double-check". If all return nothing, say so, then ask whether to read files, reindex, or search docs.

### Reindex & Reset (ask first)
- `reindex.sh` (from repository) indexes `AIDEV_SOURCE_DIR`. Secret-like files excluded before chunking (`config/index-excludes.txt` + project's `AIDEV_INDEX_EXCLUDES_EXTRA`). Refuses on image that cannot exclude (`up.sh --rebuild` once) and on folder container cannot read (workspace roots).
- `reset.sh` deletes project's collection; `--memory --yes` wipes memory; `--all --yes` wipes everything (needs explicit developer go-ahead).
- Indexing/search need host Ollama with embedding model (`AIDEV_EMBEDDING_MODEL`).
- `call.sh <server> --list` and `call.sh <server> <tool> '<json>'` call tool from shell when editor doesn't expose it.

### Store Context in Aperio (when available)
- After story file + plan exist, before coding:
  - `wiki_write "<STORY-ID>-requirements"`
  - `wiki_write "<STORY-ID>-plan"`
  - `remember` one-line summary
  - Update page when plan changes. Pages follow `aidev-document-writer`.
- After verification passes:
  - `wiki_write "<STORY-ID>-implementation"` (files, decisions, deviations, gotchas, validation verdict)
  - `remember` completion summary; note in final log
- Aperio limited to `/notes/<project>` and short tool list; cannot read repository or run scripts. Never ask to fetch/store secrets.
- No memory tool → story folder markdown/logs are durable record.

## Output Format

**Search Results** (present to user):
```
Source: aperio recall / wiki_search / qdrant search_code / better-qdrant
Query: "<query string>"
Results: <N> matches
1. <file/path> — <snippet>
2. <file/path> — <snippet>
...
```

**Wiki Page Names**:
- `<STORY-ID>-requirements`
- `<STORY-ID>-plan`
- `<STORY-ID>-implementation`

**Remember Format**:
```
remember "<STORY-ID>" "<one-line summary>"
```

**Freshness Status** (from `status.sh --json`):
```json
{
  "project": "my-project",
  "freshness": "fresh|stale|never|unknown",
  "filesChangedSinceIndex": 42
}
```

## Rules

- Stop at first resolution step that answers the question
- Never open files to "double-check" after vector answer
- If project is `stale`, ask before reindexing
- Never index outside workspace roots (container refuses)
- Secret-like files excluded before chunking
- Aperio cannot read repository, run scripts, or handle secrets
- MCP registration: developer only (agents blocked by guard G2)
- If MCP servers missing after stack start: restart editor completely (reload insufficient)

## Out of Scope

This skill does NOT:
- Read files directly when vector search answers the question
- Reindex without asking when `stale`
- Index outside workspace roots
- Fetch or store secrets via aperio
- Run scripts via aperio (limited tool list)
- Register MCP tools (developer only, guarded)
- Handle editor reload vs restart distinction (restart required)

## If Servers Missing After Stack Starts

Restart the editor completely (reload is not enough). `status.sh` shows container, Qdrant, and registry state.

## References

- Vector stack README: `dev-tools/vector/README.md`
- Policy/render/viewer: `references/policy.md`, `references/render.md`, `references/viewer.md`
- Document writer (wiki pages): `aidev-document-writer`
- Installer (registers MCP): `dev-tools/core/bin/install.sh`
