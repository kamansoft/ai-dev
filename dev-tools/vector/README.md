# dev-tools/vector: the shared vector stack

One container per machine, shared by every wired project: Qdrant (code index) and three MCP servers that editors start on demand:
**qdrant** (code search), **better-qdrant** (general Qdrant access) and **aperio** (memory and wiki). Standalone: its own container,
network membership, volumes and ports (see `config/ai-dev.env`). Nothing here reaches outside the toolkit.

## Why one container, and how projects stay apart

A container per project would cost a Qdrant process and a 300 MB model cache each. One container keeps the footprint small; projects are
isolated inside it:

| What | Scope per project |
|---|---|
| Code index (Qdrant) | collection `<prefix>-<project>` |
| Memory and wiki (aperio) | SQLite database `/data/aperio/<project>/aperio.db` |
| Files aperio may read or write | `/notes/<project>` only (the project's notes folder) |

`<project>` is the notes folder name (the repository folder name unless `AIDEV_PROJECT` says otherwise).

| Item | Value |
|---|---|
| Container, image | `<prefix>-vector`, `<prefix>-vector:local` |
| Shared network | member as `<prefix>-vector:6333`, so wired applications can reach Qdrant by name |
| Host ports (loopback only) | `26333` Qdrant HTTP, `26334` gRPC |
| Volumes | `<prefix>-qdrant-storage`, `<prefix>-aperio-data`, `<prefix>-aperio-cache` (embedding model, ~320 MB, downloaded at the first aperio start) |
| Needs | host Ollama with the embedding model `AIDEV_EMBEDDING_MODEL` (indexing and code search) |

## Commands

All scripts are in `bin/` and are safe to run again. Run them from inside a wired repository; the project is that repository.

| Script | What it does |
|---|---|
| `up.sh [--rebuild]` | Creates the network, works out the workspace roots, finds Ollama, starts the container (building the image the first time, several minutes) and waits until it is healthy. |
| `reindex.sh [--project n] [--path dir]` | Indexes `<repository>/<AIDEV_SOURCE_DIR>` into the project's collection, with the exclusions applied. |
| `status.sh [--json]` | Container, Qdrant, readable roots, collections with point counts, aperio databases, and per-project **freshness**: `fresh`, `stale` (N files changed since the index), `never`, `unknown`. |
| `reset.sh [--project n] [--memory --yes]` | Deletes the project's collection (and with `--memory --yes` its aperio memory). `--all --yes` does it for every project. |
| `call.sh <server> --list` / `<server> <tool> '<json>'` | Calls one MCP tool from the shell, without an editor (for checks and debugging). |
| `mcp-register.sh --check / --apply / --remove <name>` | Manages the three user-level MCP entries (below). |
| `mcp-launch.sh <server>` | What an editor runs for each entry; not meant to be run by hand. |
| `print-mcp-config.sh` | Prints the per-project entries for tools that cannot use the launcher. Never paste it into a tracked file. |
| `down.sh [--volumes --yes]` | Stops the container; indexes and memory stay unless `--volumes --yes`. |

## Which folders the container can read (workspace roots)

The container mounts folders **read-only at the same path as on the host**, so a path means the same thing on both sides and nothing needs
translating. Which folders:

- `AIDEV_WORKSPACE_ROOTS` in `config/ai-dev.local.env` (colon-separated), or, when empty,
- the parent folder of every repository you ran `up.sh` from (remembered in `state/roots.list`). Adding a repository in a new parent folder
  means running `up.sh` from it once, which recreates the container; volumes are kept.

A folder that is too broad is **refused**: `/`, `/home`, `/tmp`, system folders, your home folder, or any folder that contains it. Otherwise
the container could read your keys and tokens. When the parent of a repository is refused, the repository itself is mounted instead.

## What is never indexed

Secret-bearing files are excluded **before** chunking: `config/index-excludes.txt` (`.env*`, `*.tfvars`, `*.pem`, `*.key`, credentials,
state files, lock files, dependency folders, `local-dev/env`, the notes, the `ai-dev` link) plus the project's own
`AIDEV_INDEX_EXCLUDES_EXTRA` (comma-separated, in its `project.env`). `reindex.sh` refuses to run on an image that predates the exclusion list.
This is the only defence at index time: anything not on the list is indexed, so add project-specific secret files to the extras.

## Editor MCP entries (once per user, nothing tracked in any repository)

```bash
ai-dev/dev-tools/vector/bin/mcp-register.sh --check    # names and status only
ai-dev/dev-tools/vector/bin/mcp-register.sh --apply    # adds <prefix>-qdrant, <prefix>-better-qdrant, <prefix>-aperio (backup first)
ai-dev/dev-tools/vector/bin/mcp-register.sh --remove <prefix>-<name>
```

The entries go to `${COPILOT_HOME:-~/.copilot}/mcp-config.json`, which can hold other servers' credentials: the script never prints it, only
touches entries named `<prefix>-*`, and **agents must not run it**; run it yourself. Each entry runs `mcp-launch.sh <server>`, which finds the
project from the editor's working directory (it must be wired) and runs `docker exec -i <prefix>-vector mcp-<server> --project <project>`.
Restart the editor's MCP servers after changing the file. After moving the toolkit folder, run `--apply` again (the entries hold its path).
No `.vscode/mcp.json` is needed or wanted.

**aperio scope.** aperio has ONE allowed-folders list for reading and writing, set to `/notes/<project>`; the repository and its `.env` are
not reachable (code is searched through Qdrant). aperio's script tools (`run_python_script`, `run_node_script`, `fetch_url`, `db_*`) ignore
that list, so the `<prefix>-aperio` entry exposes only memory, wiki and notes-file tools.

## Design notes

- **Collection name:** the upstream code search server hashes the git remote. The image patches `getCollectionName` at build time so
  `QDRANT_COLLECTION_NAME` wins; the build fails when the patch does not apply.
- **Two Node versions:** Node 20 runs the Qdrant servers (their tree-sitter addon does not build on 24); Node 24 at `/opt/node24` runs aperio
  (on 20 its `better-sqlite3` crashes at start).
- **CUDA skipped:** `onnxruntime-node` tries to download a CUDA build whose URL no longer exists, so the image installs with
  `--onnxruntime-node-install-cuda=skip`. Embeddings come from Ollama.
- **Ollama address:** the Docker bridge address is often blocked by a firewall while the machine's own address works, so `up.sh` probes the host's
  addresses and gives the container the first that answers (`AIDEV_OLLAMA_HOST_IP` forces one). Ollama must listen on all interfaces.
- **aperio first start** downloads its embedding model into the cache volume; a client that disconnects mid-start leaves a 0-byte database,
  which `mcp-aperio` removes on the next start.

## Supply chain

The image is built from public sources that are **not pinned to a commit**: the base image `qdrant/qdrant:v1.16.3`, the code search server
(branch `copilot-compatibility` of a fork), `better-qdrant-mcp-server` (npm) and aperio (`main`). A rebuild takes whatever they publish that
day, and this has already broken a build once (the CUDA download). Rebuild only when you mean to (`up.sh --rebuild`) and check the result with
`tests/phase3-verify.sh`.

## Tests

`tests/phase3-verify.sh` runs everything above against a throwaway copy (prefix `spk3p`, fixture repositories, fixture MCP config) and asserts
that nothing else changed. It keeps the image `spk3p-vector:local` between runs; remove it with `docker rmi spk3p-vector:local`.
