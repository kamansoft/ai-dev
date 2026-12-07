---
name: aidev-document-writer
description: Write Markdown artifacts for stories that a reader with no context can understand - purpose, players, glossary, workflow, references, Mermaid diagrams. Use when creating/reviewing CONTEXT.md, plans, logs, inconsistency files, reports, PR descriptions, READMEs, or any .md for a reader who hasn't seen the ticket. Trigger keywords: "write documentation", "CONTEXT.md", "plan", "log", "report", "README", "pull request description", "document".
---

# Document Writer

**Core rule: assume no prior knowledge.** The reader may be a new developer, a reviewer from another team, QA, or an agent in a later session. They have not read the ticket and do not know the service or business domain. Every artifact makes sense on its own or links to exactly where the missing context lives.

## Read First

Before writing any artifact:
1. Read existing `CONTEXT.md` in the story folder (shared primer)
2. Read existing plans in `plans/` and logs in `logs/` for context
3. Check for existing glossary terms in `CONTEXT.md` to avoid redefining
4. Read the story's `<STORY-ID>.md` for requirements and acceptance criteria

## Process

Every artifact explains **in this order**:

1. **Purpose and story link**: what this is, which story (`<STORY-ID>.md`), what question it answers
2. **Players**: each person, service, data store, platform piece — one line each (role, how reached)
3. **Concepts**: every domain term, acronym, status, rule in plain language — what it is, why it matters, how it maps to code/data. Define on first use.
4. **Workflow**: who triggers it, ordered steps, data moving, success outcome, main error paths, which part the story changes
5. **References**: precise relative links (file + section anchor). "See the docs" does not count.

Use real names of services, endpoints, tables, fields, ids; never invented placeholders. Mark unconfirmed facts as **assumptions** and say who confirms them. Give title next to ticket id. Do not guess a concept: mark as open question.

## Artifact Requirements

| Artifact | Players/Concepts/Workflow | Diagrams | Where |
| --- | --- | --- | --- |
| `CONTEXT.md` | All (shared primer) | Context, sequence, `erDiagram` if data | `references/context-template.md` |
| Plan | Yes | Target sequence, dependency graph, generated as-is component diagram (if structure touched) | Story `plans/` |
| Inconsistency file | Yes | Divergence diagram | Story folder |
| Log | Short **Context** line | Only when clarifies | Story `logs/` |
| Report (`curl-validation`, acceptance) | Yes (section 0) | Sequence, criteria-to-cases graph | `aidev-acceptance-evidence` |
| Pull request description | Concepts table, workflow | State or sequence | `aidev-git-workflow` |
| README of a tool | Yes | When flow not obvious | Next to the tool |

Human-owned files (`<STORY-ID>.md`, human plans) are **never edited by agents**.

## Output Format

**Artifact Structure** (sections 1–5 in order, numbered headings for long docs):
```markdown
# <Artifact Title>

## 1. Purpose and Story Link
...

## 2. Players
| Role | How Reached |
|------|-------------|
| ...  | ...         |

## 3. Concepts
| Term | Definition | Why It Matters | Code/Data Mapping |
|------|------------|----------------|-------------------|
| ...  | ...        | ...            | ...               |

## 4. Workflow
1. Step one
2. Step two
...

## 5. References
- [Link text](../path/to/file.md#section)
```

**Diagram Rules**:
- Mermaid only, chosen by subject: [patterns](references/mermaid-patterns.md)
- Introduce with one sentence, explain takeaway after
- ≤20 nodes; quote special chars, use `<br/>`, avoid reserved ids (`end`)
- Architecture diagrams: generated via `aidev-architecture-diagrams` (never hand-drawn)

**HTTP Requests/Responses** (every artifact, every agent):
- **Request**: full URL (scheme, host, port, path, all query params, real values), method, all headers, full payload pretty-printed (2-space, fenced `json`). As runnable `curl` when applicable.
- **Response**: status line, important headers, full body pretty-printed in fenced `json`. Errors included.
- Never truncate: no `...`, `[truncated]`, `(omitted)`, `same as above`, `$BASE_URL`, or first items of longer list
- Class B secrets: mask value only (`Bearer <masked: test-user token>`); Class A never appear
- Each request shown with its response, then one line: what it proves + `PASS`/`REVIEW`

**Style**: Short sentences; tables for facts; one idea per paragraph; numbered headings for long docs; alphabetical glossary. No secrets, no local paths, no internal hostnames in anything leaving machine.

## Rules

- Could someone who never saw the ticket explain the change after reading only this file and its links?
- Every acronym defined or linked? Every link resolves? Every diagram renders?
- Names match code and text.
- Every HTTP call: full URL, full payload, full response, prettified, nothing truncated.
- Generated architecture diagrams only — never hand-drawn component/module/dependency diagrams.

## Out of Scope

This skill does NOT:
- Write human-owned files (`<STORY-ID>.md`, human plans)
- Create component/module/dependency diagrams from scratch (use `aidev-architecture-diagrams`)
- Decide acceptance criteria (from `<STORY-ID>.md`)
- Run tests or validation (use `aidev-acceptance-evidence`, `aidev-quality-gates`)
- Commit or push documents (use `aidev-git-workflow`)

## References

- Context template: `references/context-template.md`
- Mermaid patterns: `references/mermaid-patterns.md`
- Acceptance evidence: `aidev-acceptance-evidence`
- Architecture diagrams: `aidev-architecture-diagrams`
- Git workflow: `aidev-git-workflow`
