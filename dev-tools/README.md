# dev-tools

What scripts **run**. Every script finds the toolkit home from its own location (or `AIDEV_HOME`) and reads `config/ai-dev.env`.

| Folder | Phase | Content |
| --- | --- | --- |
| `core/` | 1, done | `bin/install.sh` (profiles, exclude block, kit links, ports, override), `run.sh`, `probe.sh`, `dgit.sh`, `env-view.sh`; `lib/`; `templates/`; `hooks/` (guards, `approve.sh`); `report/` |
| `data/` | 2 | `aidev-data`: Postgres + pgvector, optional profiles; creates `aidev-net` |
| `vector/` | 3 | `aidev-vector`: Qdrant, memory, MCP launcher and register, reindex with exclusions, status with freshness |
| `packs/` | later | optional stacks, off by default (GitHub CLI container, observability dashboard, DynamoDB Local, migrations) |
