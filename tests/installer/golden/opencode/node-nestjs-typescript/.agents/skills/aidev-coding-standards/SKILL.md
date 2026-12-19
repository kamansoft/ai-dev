---
name: aidev-coding-standards
description: Write and review code to public standards for the project's language (NestJS+TypeScript, TypeScript, Python, PHP) and resolve conflicts between pack and repository. Use when generating/reviewing code, adding modules/endpoints/classes/tests, choosing lint/format/type-check/test commands, or when user asks "is this per standard", "follow standards", "code style", "lint", "naming conventions".
---

# Coding Standards

Apply the correct public standards pack for the project's language. The pack is a digest of official documentation with sources, versions seen, and date. Language comes from `AIDEV_LANGUAGE` in `ai-dev/projects-dev-notes/<project>/local-dev/project.env` (set by `install.sh`).

| `AIDEV_LANGUAGE` | Read Pack |
| --- | --- |
| `nestjs-typescript` | [NestJS + TypeScript](references/nestjs-typescript.md) (builds on [TypeScript](references/typescript.md)) |
| `typescript` | [TypeScript](references/typescript.md) |
| `python` | [Python](references/python.md) |
| `php` | [PHP](references/php.md) |
| `none` | Repository's own conventions only |

Sources, versions, re-check items: [standards index](references/standards-index.md). File-type instructions (`aidev-nestjs-typescript`, `aidev-python`, `aidev-php`) inject most-broken rules into every edit.

## Read First

Before writing or reviewing code:
1. Read the project's `docs/standards/` if it exists (wins for that project)
2. Read `package.json`, `pyproject.toml`, or `composer.json` + lockfile for installed versions (installed versions beat the pack)
3. Read the correct standards pack for the language (see table above)
4. Check existing code in the repository for WHERE patterns (folder structure, file placement)

## Process

1. **Determine applicable standard**: Use flowchart below. The standard decides HOW (naming, types, errors, validation, tests); the repository decides WHERE (folders, file placement). In doubt, follow the repository.
2. **Write code** following the pack; cite rules in log as `<pack> > <rule number>` (e.g., `typescript.md > 3.2`).
3. **Run enforcement commands** from the pack's `Enforcement` section in the container (skill `aidev-local-env`).
4. **Review diff**: Log `file - rule - ok / deviation` for each changed file; fix deviations or record why.
5. **Never change existing code** to match the pack unless the story asks for it (scope rule).
6. **Commit/PR text**: Use `aidev-git-workflow`.

## Precedence Flowchart

```mermaid
flowchart TD
  W[About to write code] --> K0{Project has docs/standards/?}
  K0 -- yes --> D0[It wins for that project: read it first]
  K0 -- no --> K1{Story or developer decision says otherwise?}
  D0 --> K1
  K1 -- yes --> D1[Follow it and cite in log]
  K1 -- no --> K2{About HOW: naming, types, errors, validation, tests?}
  D1 --> K2
  K2 -- yes --> D2[Follow the pack]
  K2 -- no, WHERE: folders, file placement --> D3[Follow existing repository pattern]
  D2 --> K3{Unsure which applies?}
  D3 --> K3
  K3 -- yes --> D4[Follow existing repository pattern]
  K3 -- no --> C[Run lint, typecheck, format check, tests]
  D4 --> K4{Matches neither pack nor repository?}
  K4 -- yes --> S[Stop: inconsistency file, ask developer]
  K4 -- no --> C
  D1 --> C
```

## Output Format

**Log Entry for Standards Review** (one line per file):
```
file - rule - ok / deviation
```
Example:
```
src/users/user.service.ts - typescript.md > 3.2 - ok
src/users/user.controller.ts - nestjs-typescript.md > 1.1 - deviation: used any instead of unknown (decision: issue #42)
```

**Rule Tags** (cite in log):
- **[official]** — stated by framework/standard
- **[default]** — tool's default/recommended setting
- **[convention]** — community practice (loses to repository)
- **[team]** — toolkit-adopted practice (applies to new code, loses to project's docs/standards/)

## Rules

- Installed versions beat the pack: read lockfiles first; older major versions keep their conventions
- Major upgrades are their own ticket, never a side effect of feature work
- Layout changes arrive only through their own ticket
- Pack vs ub-mode: pack decides style/structure; ub-mode decides method. Pack wins on conflict; log it.
- Conventions lose to repository; team rules apply to new code; official rules lose only to recorded decisions
- Never rewrite existing code outside story scope to match the pack

## Out of Scope

This skill does NOT:
- Rewrite existing code to match the pack unless the story asks for it
- Decide folder structure or file placement (repository decides WHERE)
- Create new standards packs (see `add-a-standards-pack.md`)
- Run enforcement tools on the host (use `aidev-local-env` for container execution)
- Override project's `docs/standards/` — that wins for the project

## References

- Standards index: `references/standards-index.md`
- Language packs: `references/nestjs-typescript.md`, `references/typescript.md`, `references/python.md`, `references/php.md`
- Ub-mode: `aidev-ub-mode`
- Local env: `aidev-local-env`
- Git workflow: `aidev-git-workflow`
