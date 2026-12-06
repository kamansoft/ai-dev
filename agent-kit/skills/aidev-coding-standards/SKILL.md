---
name: aidev-coding-standards
description: How to write and review code to the public standards of the project's language - NestJS with TypeScript, plain TypeScript, Python, PHP - and what wins when a standard and the repository disagree. Use when generating or reviewing code, adding a module, endpoint, class or test, choosing lint, format, type-check or test commands, or asked "is this per standard".
---

# Coding standards

Each pack is a **digest of public, widely used standards** (official documentation, PEPs, PHP-FIG, the tools' own docs), with its sources, the version seen and the date. Open only the pack that matches the project; the language comes from `AIDEV_LANGUAGE` in `ai-dev/projects-dev-notes/<project>/local-dev/project.env` (set by `install.sh`).

| `AIDEV_LANGUAGE` | Read |
| --- | --- |
| `nestjs-typescript` | [NestJS + TypeScript](references/nestjs-typescript.md), which builds on [TypeScript](references/typescript.md) |
| `typescript` | [TypeScript](references/typescript.md) |
| `python` | [Python](references/python.md) |
| `php` | [PHP](references/php.md) |
| `none` | the repository's own conventions only |

Sources, versions and what to re-check: [standards index](references/standards-index.md). The file-type instructions (`aidev-nestjs-typescript`, `aidev-python`, `aidev-php`) carry the most-broken rules into every edit of that language.

## Precedence: standard, repository, decision

```mermaid
flowchart TD
  W[About to write code] --> K0{Project has docs/standards/?}
  K0 -- yes --> D0[It wins for that project: read it first]
  K0 -- no --> K1{Story or developer decision says otherwise?}
  D0 --> K1
  K1 -- yes --> D1[Follow it and cite it in the log]
  K1 -- no --> K2{About HOW: naming, types, errors, validation, tests?}
  K2 -- yes --> D2[Follow the pack]
  K2 -- no, WHERE: folders, file placement --> D3[Follow the existing repository pattern]
  D2 --> K3{Unsure which applies?}
  D3 --> K3
  K3 -- yes --> D4[Follow the existing repository pattern]
  K3 -- no --> C[lint, typecheck, format check, tests]
  D4 --> K4{Matches neither the pack nor the repository?}
  K4 -- yes --> S[Stop: inconsistency file, ask]
  K4 -- no --> C
  D1 --> C
```

The standard decides **how** code is written; the repository decides **where** it goes; in doubt follow the repository; never produce code that matches neither. **Installed versions beat the pack:** read `package.json`, `pyproject.toml` or `composer.json` and the lockfile first; a repository on an older major of a framework or tool keeps that major's conventions, and a major upgrade is its own ticket, never a side effect of feature work. Layout changes arrive only through their own ticket.

**Pack vs ub-mode:** the pack decides style and structure (naming, layout, error shape); skill `aidev-ub-mode` decides the method (failing test first, behaviour tests, quality gates on changed functions, small commits). When they seem to disagree, the pack wins and the conflict is logged.

## How to apply

1. Before writing: open the pack for the language, and the project's own `docs/standards/` if present.
2. Write following the pack; when you rely on a rule, cite it in the log as `<pack> > <rule number>`.
3. After writing: run the enforcement commands of the pack (section `Enforcement`) in the container (skill `aidev-local-env`).
4. Review pass over the diff: list `file - rule - ok / deviation` in the log; fix deviations or record why.
5. Never change existing code to match the pack unless the story asks for it (scope).
6. Commit and pull request text: skill `aidev-git-workflow`.

Rules are tagged **[official]** (stated by the framework or standard), **[default]** (a tool's default or recommended setting), **[convention]** (community practice, not a rule), **[team]** (a practice this toolkit adopted on purpose, such as strategies instead of `switch` and collection methods instead of index loops in the TypeScript pack). A convention loses to the repository; a team rule applies to new code even where older code in the repository does otherwise, and loses only to the project's `docs/standards/` or a recorded decision; an official rule loses only to a recorded decision. None of them is a reason to rewrite existing code outside the story's scope.
