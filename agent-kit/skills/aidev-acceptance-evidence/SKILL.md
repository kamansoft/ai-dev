---
name: aidev-acceptance-evidence
description: How to produce request validation and E2E / acceptance reports for a story - file naming, required sections, mapping every acceptance criterion to cases, untruncated transcripts, reproducible harness. Use when asked to validate a ticket, run acceptance or E2E checks, write curl-validation.md, or prove acceptance criteria.
---

# Acceptance evidence

An acceptance report is the deliverable a reviewer reads to confirm a story meets its criteria. It is **criteria-driven, fully prettified, never truncated, and self-contained** (skill `aidev-document-writer`). Details: [report format](references/report-format.md).

```mermaid
flowchart LR
  AC[Acceptance criteria] --> C[Cases]
  C --> H["Harness in story scripts/"]
  H -->|requests via the probe| API[("Service under test")]
  H --> R["Report .md + transcript .jsonl"]
```

## Procedure

1. Read the story's acceptance criteria; list each as a row.
2. Design cases so every criterion has at least one, and every case maps to at least one criterion. A criterion not observable over HTTP goes to the last section, tied to its migration or test: never a fake request.
3. Use the shared report library `ai-dev/dev-tools/core/report/` (see its README and `example/`): your harness writes `scripts/cases.jsonl` and `scripts/spec.json`; `report/run.sh <story>/scripts` renders the report and the same-stem `.jsonl`, and fails when a criterion has no case or a case no criterion. Do not copy a renderer into the story. Write the harness under `ai-dev/projects-dev-notes/<project>/<STORY-ID>/scripts/`. Requests, JSON and rendering run in the probe (`core/probe.sh`); Docker steps stay in a host-side driver. State the seed data.
4. Run it against the local application first; another environment only when asked, with the target given by the developer. Tokens of test users are class B: captured in a variable, never echoed; anything else is class A.
5. The library names the output `logs/YYYYMMDDTHHMMSSZ-<SCOPE>-<ENV>-<kind>.md` and the `.jsonl` transcript with the same stem. `<ENV>` = `LOCAL` or the name of the other environment; `<kind>` = `acceptance`, `e2e` or `smoke`.
6. Verdicts assert more than the status code (same id, field is null, message names the field). `PASS` or `REVIEW`.
7. Log the run and the result.
8. When the story changed code, attach the quality gate report (`logs/<date>-<STORY-ID>-quality.md`, skill `aidev-quality-gates`) and link it from section 0. When the structure changed, section 0 may also show the generated as-is and after component diagrams (skill `aidev-architecture-diagrams`).

Small API checks during development go to `logs/curl-validation.md` with the same standard (players, concepts, sequence diagram, complete commands and responses, pass/fail per request).

## Curl requests and responses: complete and prettified (mandatory, everywhere)

This applies to every curl you write or show: in `curl-validation.md`, acceptance reports, logs, pull request text and chat.

- **Full request.** The exact command you ran, in a fenced `bash` block: the **full URL** (scheme, host, port, path and every query parameter, real values), the method (`-X`), **every header** and the **whole body**. No `$BASE_URL`-style shorthand, no `<placeholder>`, no `...`, no "same as above". A reader must be able to paste it and get the same call. Put a long JSON body in the block as pretty-printed JSON over several lines, not a one-line blob.
- **Full response.** Status line (use `curl -i`, or `-w` for status and latency), **all response headers that matter** (`content-type`, `location`, caching, error ids), and the **entire body**, pretty-printed with 2-space indent in a fenced `json` block (pipe through `jq` inside the probe). Never cut a body, a list or a field, never write `...`, `[truncated]` or "(omitted)", and never replace a long array by its first items. If a body is huge, the report still contains it in full (a transcript section or the same-stem `.jsonl`); do not shorten it.
- **Same rules for the failures.** Error responses are shown in full, with status and body.
- **Secrets are the only exception.** Mask a class B token or password (`Bearer <masked: test-user token>`) and say why; class A values never appear. Masking replaces the value only, never the rest of the request or response.
- Show each request with its response together, then one plain-language line saying what it proves and `PASS` or `REVIEW`.
