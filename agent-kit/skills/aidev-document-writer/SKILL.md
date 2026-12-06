---
name: aidev-document-writer
description: How to write Markdown artifacts for stories so a reader with no context understands them - purpose, players, glossary, workflow, references, and Mermaid diagrams. Use when creating or reviewing CONTEXT.md, plans, logs, inconsistency files, reports, pull request descriptions, READMEs, or any .md written for a reader who has not seen the ticket.
---

# Document writer

**Core rule: assume no prior knowledge.** The reader may be a new developer, a reviewer from another team, QA, or an agent in a later session. They have not read the ticket and do not know the service or the business domain. Every artifact makes sense on its own or links to exactly where the missing context lives.

## Every artifact explains (in this order)

1. **Purpose and story link**: what this is, which story (`<STORY-ID>.md`), what question it answers.
2. **Players**: each person, service, data store and platform piece, one line each (role, how reached).
3. **Concepts**: every domain term, acronym, status or rule, in plain language: what it is, why it matters, how it maps to code or data. Define on first use.
4. **Workflow**: who triggers it, ordered steps, data moving, success outcome, main error paths, and which part the story changes.
5. **References**: precise relative links (file plus section anchor). "See the docs" does not count.

Use real names of services, endpoints, tables, fields and ids; never invented placeholders. Mark unconfirmed facts as **assumptions** and say who confirms them. Give the title next to a ticket id. Do not guess a concept: mark it as an open question.

## Which artifacts need what

| Artifact | Players / concepts / workflow | Diagrams | Where |
| --- | --- | --- | --- |
| `CONTEXT.md` | all, shared primer | context, sequence, `erDiagram` if data | [context template](references/context-template.md) |
| Plan | yes | target sequence, dependency graph (and `erDiagram`; and the generated as-is component diagram when the structure is touched) | story `plans/` |
| Inconsistency file | yes | divergence diagram | story folder |
| Log | a short **Context** line | only when it clarifies | story `logs/` |
| Report (`curl-validation`, acceptance) | yes (section 0) | sequence, criteria-to-cases graph | skill `aidev-acceptance-evidence` |
| Pull request description | concepts table, workflow | state or sequence | skill `aidev-git-workflow` |
| README of a tool | yes | when the flow is not obvious | next to the tool |

Human-owned files (`<STORY-ID>.md`, human plans) are never edited by agents.

## Diagrams

Use Mermaid, chosen by subject: [patterns and rules](references/mermaid-patterns.md). Introduce each diagram with one sentence, explain its takeaway after it, keep it to roughly 15 to 20 nodes, and make it render (quote labels with special characters, use `<br/>`, avoid reserved ids such as `end`).

**Architecture from code:** component, module and dependency diagrams of a repository are generated from the source with skill `aidev-architecture-diagrams` (uml-viewer to Mermaid, violations in red), never drawn by hand; this is how a plan shows the as-is structure and a proposal.

## HTTP requests and responses (every artifact, every agent)

Wherever a document shows an HTTP call (plans, logs, reports, pull request text, chat), show it **complete and prettified**, never summarised:

- **Request:** the full URL (scheme, host, port, path, every query parameter, real values), the method, every header, and the full payload pretty-printed (2-space indent, fenced `json`). As a runnable `curl` command when it was run with curl.
- **Response:** the status line, the important headers, and the full body pretty-printed in a fenced `json` block. Errors included.
- Never use `...`, "[truncated]", "(omitted)", "same as above", a `$BASE_URL` placeholder, or the first items of a longer list. A very large body still goes in full (transcript section or same-stem `.jsonl`).
- Only class B secret values (test-user tokens, passwords) are masked, and only the value. Class A values never appear.

Procedure and report layout: skill `aidev-acceptance-evidence`.

## Style

Short sentences; tables for lists of facts; one idea per paragraph; headings numbered when the document is long; a glossary in alphabetical order. No secrets, no local home paths or internal hostnames in anything that may leave the machine (pull request text, shared reports).

## Check before finishing

- Could someone who never saw the ticket explain the change after reading only this file and its links?
- Every acronym defined or linked? Every link resolves? Every diagram renders?
- Names match the code and the text.
- Every HTTP call shown has its full URL, full payload and full response, prettified, nothing truncated.
