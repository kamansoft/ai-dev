# Research (before opening source files)

1. If the vector stack is up, query it first, in the order given by skill `aidev-vector-stack`. Otherwise use file search, grep and semantic workspace search.
2. Open a source file only when search points to a specific detail. Never read files speculatively "to orient yourself".
3. The repository's `docs/` and README are authoritative for this project. `ai-dev/README.md` documents the shared tooling; each tool folder has its own README.
4. Other projects' `ai-dev/projects-dev-notes/<project>/` folders are read-only context (for example how a related story was done elsewhere). Never edit them.
5. Public standards for the language are in skill `aidev-coding-standards`; use them for "how should this be written", not for "where does it go".
6. If a concept cannot be explained from docs or code, do not guess: record it as an open question and ask.
