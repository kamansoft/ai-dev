# Session startup (once per session)

1. **Is the documentation current?** Ask: "Is `docs/` (and the README) up to date for this work?" If the answer is no or unsure, stop until it is confirmed.
2. **Is the setup wired?** Run `ai-dev/dev-tools/core/bin/install.sh --check`. The profile and language it reports (`compose-app`, `node`, `python`, `php`, `library`, `terraform`, `plain`; `nestjs-typescript`, `typescript`, `python`, `php`, `none`) decide which tools and which standards pack apply (skill `aidev-coding-standards`).
3. **Vector stack**: `ai-dev/dev-tools/vector/bin/status.sh --json` (skill `aidev-vector-stack`). If it is absent, built-in search is the normal path, not a failure.
4. **Mandatory reads.** The repository's `README.md`; `docs/` files that describe how to run, test and deploy (look for `GETTING_STARTED`, `CONTRIBUTING`, `DOCKER`, `ARCHITECTURE` or similar); the project's own standards if present (`docs/standards/`). Read `ai-dev/projects-dev-notes/<project>/PROJECT-OVERVIEW.md` when it exists (optional; a missing file does not stop the session). If a document the README points to as required is missing, stop and tell the developer.
5. Read `.gitignore` and `.git/info/exclude`: they say which paths are untracked and so editable by you.
6. Read the story's `<STORY-ID>.md` (human-owned, when it exists), every `plans/*.md`, and `CONTEXT.md` when it exists. Create `logs/` if missing.
7. If `CONTEXT.md` is missing, create it once research gives enough context, before the first plan or log that needs it (template: skill `aidev-document-writer`).
