---
name: aidev-vector-stack
description: How to search code and recall project memory through the shared vector stack (Qdrant code index plus aperio memory and wiki) before reading files - resolution order, freshness check, reindex rules, and storing story context. Use when looking for code, concepts or prior decisions, when search results seem stale, or before indexing or resetting.
---

# Vector stack

One container (`<prefix>-vector`, default `aidev-vector`) serves every wired project: code index = Qdrant collection `<prefix>-<project>`, memory and wiki = a private aperio store per project. MCP tools (`aidev-qdrant`, `aidev-better-qdrant`, `aidev-aperio`) reach it through `ai-dev/dev-tools/vector/bin/mcp-launch.sh`, registered once per user (the developer runs `mcp-register.sh --apply`; agents never do). If the tools are absent from your tool list, say so once and use built-in search: that is a normal path.

## Resolution order (stop when you have enough)

1. aperio `recall`: memory by key concept.
2. aperio `wiki_search`: wiki pages for the same concept.
3. qdrant `search_code`: 3-5 targeted queries (pass `path` = the repository root).
4. better-qdrant search: schemas, interfaces, edge cases.
5. Read only the files surfaced by 1-4.
6. `docs/` only if 1-5 are not enough.

If 1-4 answer the question, answer; do not open files to "double-check". If everything returns nothing, say so, then ask whether to read files, reindex, or search docs.

## Is the index fresh?

`ai-dev/dev-tools/vector/bin/status.sh --json` lists each indexed project with `freshness` (`fresh`, `stale` plus `filesChangedSinceIndex`, `never`, `unknown`). If the project you work on is `stale`, tell the developer and ask before reindexing.

## Reindex and reset (ask first)

- `reindex.sh` (from the repository) indexes `AIDEV_SOURCE_DIR` of the project (`src` or `.` by language). Secret-like files are excluded before chunking (`ai-dev/config/index-excludes.txt` plus the project's `AIDEV_INDEX_EXCLUDES_EXTRA`). It refuses to run on an image that cannot exclude (`up.sh --rebuild` once) and on a folder the container cannot read (workspace roots, see the vector README).
- `reset.sh` deletes this project's collection; `--memory --yes` also wipes its memory; `--all --yes` wipes everything and needs the developer's explicit go-ahead.
- Indexing and code search need host Ollama with the embedding model (`AIDEV_EMBEDDING_MODEL`).
- `call.sh <server> --list` and `call.sh <server> <tool> '<json>'` call a tool from the shell when the editor does not expose it.

## Store context in aperio (when available)

- After the story file and plan exist, before coding: `wiki_write "<STORY-ID>-requirements"`, `wiki_write "<STORY-ID>-plan"`, and `remember` a one-line summary. Update the page when the plan changes. Pages follow skill `aidev-document-writer`.
- After verification passes: `wiki_write "<STORY-ID>-implementation"` (files, decisions, deviations, gotchas, validation verdict) and `remember` a completion summary; note it in the final log.
- aperio is limited to the project's notes folder (`/notes/<project>`) and a short tool list; it cannot read the repository or run scripts. Never ask it to fetch or store secrets.
- With no memory tool, the story folder's markdown and logs are the durable record.

## If servers are missing after the stack starts

Restart the editor completely (a reload is not enough). `status.sh` shows container, Qdrant and registry state.
