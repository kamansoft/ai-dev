---
name: aidev-acceptance-evidence
description: Produce request validation and E2E/acceptance reports for a story with criteria-to-cases mapping, untruncated HTTP transcripts, and reproducible harness. Use when validating a ticket, running acceptance/E2E checks, writing curl-validation.md, proving acceptance criteria, or when user mentions "acceptance", "E2E", "curl validation", "prove criteria", or "request validation".
---

# Acceptance Evidence

Produce self-contained acceptance reports that a reviewer who never saw the ticket can read to confirm the story meets its criteria. Reports are criteria-driven, fully prettified, never truncated.

## Read First

Before producing a report:
1. Read the story's `<STORY-ID>.md` for acceptance criteria
2. Read existing `CONTEXT.md` and plans in the story folder for context
3. Check for existing `scripts/spec.json` and `scripts/cases.jsonl` in the story folder
4. Read the report library at `ai-dev/dev-tools/core/report/README.md` and its `example/` folder

## Process

1. **List acceptance criteria** from `<STORY-ID>.md` as rows in a table (criterion ID, description, what it requires)
2. **Design cases** so every criterion has ≥1 case and every case maps to ≥1 criterion. Criteria not observable over HTTP go to the final "Non-HTTP Criteria" section tied to their enforcing migration/test — never a fake request.
3. **Write the harness** under `ai-dev/projects-dev-notes/<project>/<STORY-ID>/scripts/`:
   - Generate `scripts/spec.json` with: criteria, players, concepts, constants, seed data
   - Generate `scripts/cases.jsonl` with one JSON object per case (case ID, criterion IDs, scenario, request, expected)
   - Use the shared report library: `ai-dev/dev-tools/core/report/run.sh <story>/scripts` renders the report and same-stem `.jsonl`
   - Do NOT copy a renderer into the story; use the library
   - Run requests via the probe (`core/probe.sh`); Docker steps in a host-side driver
4. **Run against local application first**. Another environment only when explicitly asked with target given by developer. Class B tokens captured in variables, never echoed; Class A never appears.
5. **Name output**: `logs/YYYYMMDDTHHMMSSZ-<SCOPE>-<ENV>-<kind>.md` with matching `.jsonl` transcript. `<ENV>` = `LOCAL` or target name; `<kind>` = `acceptance`, `e2e`, `smoke`.
6. **Verdicts** must assert more than status code (same/distinct ID, field is null, message names field). Output `PASS` or `REVIEW`.
7. **Log the run and result** in the story's logs folder.
8. **Attach quality gate report** (`logs/<date>-<STORY-ID>-quality.md`) when code changed. Link from section 0. Attach as-is/after component diagrams when structure changed (skill `aidev-architecture-diagrams`).

Small API checks during development go to `logs/curl-validation.md` with the same standard.

## Output Format

**Acceptance Report** (Markdown, sections in order):
```
# <SCOPE> Acceptance Report

## 0. Run Metadata
- UTC timestamp, service/base URL, endpoints, every constant/value used

## 1. Acceptance Criteria → Cases
| Ticket | Criterion | What it requires | Demonstrated by <case IDs> |

## 2. Results Summary
| Case | Criterion | Scenario | HTTP | Verdict | Evidence |

## 3. Full Transcript
### Case <ID>
**Request:**
```bash
curl -i -X METHOD "FULL_URL" -H "Header: value" -d '{"pretty": "json"}'
```
**Response:**
```json
{
  "status": 200,
  "headers": {},
  "body": {}
}
```
**Verdict:** PASS — plain language explanation

## 4. Non-HTTP Criteria
Criteria not observable over API, tied to enforcing migration/test.
```

**Curl Request/Response** (every artifact):
- Full `curl` command in fenced `bash` block with real URL, method, all headers, pretty-printed body
- Response: status, important headers, full body pretty-printed in fenced `json` block
- Never truncate, never use placeholders, never "same as above"
- Class B secrets masked only in value (`Bearer <masked: test-user token>`); Class A never appear
- Each request shown with its response, then one line: what it proves + `PASS`/`REVIEW`

## Rules

- Every criterion appears in the Criteria→Cases table; no criterion without cases
- Every case maps to ≥1 criterion; no orphan cases
- Report fails if criterion has no case or case has no criterion (library enforces this)
- Full HTTP transcripts mandatory — no summarization
- Seed data stated explicitly in spec.json
- Class A secrets never appear; Class B masked in value only

## Out of Scope

This skill does NOT:
- Write application code or tests (use `aidev-implementer` / `aidev-ub-mode`)
- Run tests directly (use `aidev-quality-gates` or project's test commands)
- Create fake HTTP requests for non-observable criteria (document in Non-HTTP section)
- Render reports without the shared library (always use `core/report/`)
- Decide acceptance criteria (those come from `<STORY-ID>.md`)
- Push reports or open PRs (use `aidev-git-workflow`)

## References

- Report library: `ai-dev/dev-tools/core/report/README.md`
- Report format: `references/report-format.md`
- Document writer: `aidev-document-writer`
- Architecture diagrams: `aidev-architecture-diagrams`
- Quality gates: `aidev-quality-gates`
