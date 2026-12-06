# agent-kit

What AI agents **load**, linked into a repository by `install.sh` as untracked symlinks (listed in `manifest.tsv`, chosen by the
repository's profile and language). Nothing here is copied into a repository and nothing is tracked by it.

| Folder | Holds |
| --- | --- |
| `skills/` | `aidev-story-workflow`, `aidev-document-writer`, `aidev-git-workflow`, `aidev-vector-stack`, `aidev-local-env`, `aidev-coding-standards` (the standards packs live in its `references/`), `aidev-acceptance-evidence`, and the ub-mode set: `aidev-ub-mode` (method; every language), `aidev-quality-gates` (crapper, dryer, mutator) and `aidev-architecture-diagrams` (uml-viewer to Mermaid) for TypeScript, NestJS and Python |
| `instructions/` | `aidev-golden-rules` (every file), one per language: `aidev-nestjs-typescript` (`*.ts`), `aidev-python`, `aidev-php`; `aidev-ub-mode` (source files of the gated languages) |
| `agents/` | `aidev-planner` (notes only, enforced by a hook), `aidev-implementer`, `aidev-verifier` |
| `hooks/` | `aidev-guards.json`: attaches the guard hook (`dev-tools/core/hooks/aidev-guards.py`, guards G1 to G9) to every tool call |
| `manifest.tsv` | item, kind, link path, profiles |

## Why these pieces, and how they differ

| Piece | Job | Loaded |
| --- | --- | --- |
| Rules (`AGENTS.md`, `aidev-golden-rules`) | what must always hold | always |
| Skills | a procedure or body of knowledge for one kind of task | when the task matches the skill's description |
| Instructions | the most-broken rules for one file type | when such a file is touched |
| Agents | a role with its own tools and limits | when chosen |
| Hooks | enforcement: the rules that cannot depend on an agent's goodwill | on every tool call |

A rule that matters is written once in prose (so people and agents understand it) and once in a hook (so it holds). The hook
reads `config/guards.conf`; the repository decides what is protected, secret, protected-branch or ask-first.

**Note:** The `AGENTS.md` referenced here is the one linked into wired repositories (this folder's AGENTS.md would be symlinked as `.github/AGENTS.md`). For toolkit development, a different AGENTS.md lives at the toolkit root.

## Standards packs

`skills/aidev-coding-standards/references/` holds digests of **public** standards (NestJS and TypeScript, Python, PHP), each with its
sources, the versions seen and the date, and a section of enforcement commands. The pack is chosen by `AIDEV_LANGUAGE` in the
project's `project.env`. A project's own `docs/standards/` wins for that project. Refreshing a pack: see the standards index.

## Using it

`install.sh` creates the links; restart the editor chat so it re-reads the agents. The hook needs `python3` on the host (it only reads
the tool call and prints a decision; it runs nothing of the project). Agents and the planner's hard limit are covered by
`tests/phase4-guards.sh`.
