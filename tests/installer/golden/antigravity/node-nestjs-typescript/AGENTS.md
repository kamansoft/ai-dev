<!-- >>> ai-dev:rules (managed, do not edit inside) >>> -->
# ai-dev golden rules (always on)

Full rules: `ai-dev/AGENTS.md`. Procedures are in skills (`aidev-story-workflow`, `aidev-git-workflow`, `aidev-local-env`, ...).

1. No code, config or tracked-file change before a plan covers it and the developer approved it. Ask before each phase of a multi-phase plan.
2. Log every action in the story's `logs/` right after doing it.
3. Stay in scope; no drive-by refactors.
4. Ask before irreversible or visible actions: any push, pull request create or edit, stopping another project's containers, editing outside the allowed locations.
5. Everything under `ai-dev/` outside your project's notes folder is shared: read freely, change only with explicit confirmation. Never touch other projects' notes.
6. Run project tooling in Docker, never on the host (`./dgit.sh` for git commands that run hooks, when it exists).
7. Secrets: never read, print or edit class A (infrastructure and service credentials, `.env` secrets, keys, tokens, generated passwords); class B test-user credentials are readable but stay out of anything bound for a remote. Need a value? Stop and give the developer a command. See skill `aidev-local-env`, secrets.
8. Every artifact is written for a reader with no context (skill `aidev-document-writer`).
9. Merging is never done by an agent. Never request an automated assistant review.
10. No `ai-dev/` paths or story notes in code comments or commit messages; ticket ids are fine.
11. Never modify files listed as `protected` in `ai-dev/config/guards.conf`, or human-owned `<STORY-ID>.md` / human plans.
12. Code follows the standards pack for the project's language (skill `aidev-coding-standards`), or the project's own `docs/standards/`.
13. Code changes follow skill `aidev-ub-mode` (failing test first, behaviour tests, quality gates on changed functions); these golden rules win when they disagree, and code unrelated to the task is never touched.
<!-- <<< ai-dev:rules <<< -->