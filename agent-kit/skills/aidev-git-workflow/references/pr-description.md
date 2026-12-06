# Pull request title and description

**Title** = the commit subject (see commit messages). Keep every section short; omit empty optional ones. If the repository has a pull request template, fill that and add the sections below that it lacks.

| Section | Content |
| --- | --- |
| Summary | 2-4 sentences: what changed, why, who benefits; link the ticket |
| Change type | for example `Backend/API - feature`, `Library - fix` |
| Concepts | table `term - meaning - data`; only terms a reviewer may not know |
| Workflow | one or two Mermaid diagrams (state or sequence); omit for trivial changes |
| Changes | per endpoint, schema, migration or public function, with real names and status codes |
| Deviations from the ticket | each with the decision and why; omit if none |
| Impact on other services | what callers will see; omit if none |
| Look closely at | the riskiest file or decision |
| Depends on | pull requests that must merge first; omit if none |
| Testing | commands, unit counts, and a result table per acceptance criterion |
| Out of scope | what reviewers should not expect |
| Checklist | CI green; tests added, or `TODO(test):` with the reason; self-reviewed; local testing steps |

Automated assistant review requests are **not** part of the checklist.

## How to write it

1. Draft in the story folder (for example `<STORY-ID>/pr/PR-description.md`), built from `CONTEXT.md`, the plan, the logs and the acceptance report (skill `aidev-document-writer`).
2. Use real endpoint, field, error-code and migration names.
3. Mermaid must render on GitHub.
4. Leave out: class A secrets, class B tokens and passwords, local paths (`ai-dev/...`, home folders), internal hostnames and IPs, links to story notes.
5. Show the draft to the developer; creating or editing the pull request on GitHub needs their explicit yes.

## Skeleton

```markdown
## Summary
...
**Change type:** Backend/API - feature

## Concepts
| Term | Meaning | Data |

## Workflow
(mermaid)

## Changes
- `POST /v1/...` ...

## Look closely at
## Testing
## Out of scope
## Checklist
- [ ] CI green
- [ ] Tests added (or `TODO(test): reason`)
- [ ] Self-reviewed
- [ ] Local testing steps described
```
