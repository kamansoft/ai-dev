# report/: shared acceptance report library

Turns a story's test cases into the report the acceptance standard requires. One renderer for every project and story, so a fix reaches every future report.

```mermaid
flowchart LR
  S["story scripts/: your harness"] -->|writes| C["cases.jsonl: one object per case"]
  S -->|writes| P["spec.json: criteria, players, constants"]
  C --> R["report/run.sh"]
  P --> R
  R -->|"in a throwaway container"| M["logs/UTC-stem.md and .jsonl"]
```

1. Your harness (kept in `<STORY-ID>/scripts/`) sends the requests, through `probe.sh`, and appends one JSON object per case to `cases.jsonl` (fields are listed at the top of `render-report.py`).
2. You write `spec.json` once per story: title, tickets, environment, criteria with their case ids, players, concepts, constants, non-HTTP criteria.
3. `report/run.sh <story>/scripts` renders `logs/YYYYMMDDTHHMMSSZ-<SCOPE>-<ENV>-<kind>.md` and copies `cases.jsonl` to the same stem. It exits 1 and names the problem when a criterion has no case, a case has no criterion, or a verdict is not PASS or REVIEW.

See `example/` for a minimal spec and cases. Each report records the library version it was rendered with.
