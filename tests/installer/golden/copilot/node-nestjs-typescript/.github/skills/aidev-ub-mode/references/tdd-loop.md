# The TDD loop, with its log entries

One loop per verifiable unit (one plan step). Every command runs in Docker (skill `aidev-local-env`).

```mermaid
sequenceDiagram
  participant I as implementer
  participant C as application container
  participant G as ub.sh
  I->>I: write the failing test (behaviour, as the caller sees it)
  I->>C: run that test
  C-->>I: RED, failing for the expected reason (log it)
  I->>I: smallest change
  I->>C: run the test, then the suite
  C-->>I: GREEN (log it)
  I->>G: ub.sh gate (changed functions)
  G-->>I: CRAP, duplicates, mutants
  I->>I: refactor or add tests until the gate passes
  I->>I: commit (why, what, proof)
```

## Commands

```bash
# TypeScript / NestJS (Vitest), in the running application container (service name: AIDEV_APP_SERVICE in project.env)
docker compose exec <service> npx vitest run src/orders/order.service.spec.ts
# Python (pytest)
docker compose exec <service> python -m pytest -q tests/test_orders.py
# the gate for what this story changed
./ai-dev/dev-tools/workbench/bin/ub.sh gate --story <STORY-ID>
```

## What the log records

| Moment | Write in the log |
| --- | --- |
| RED | test file and name; the failing assertion as printed; why that is the expected reason |
| GREEN | the change (file, function); number of tests passed |
| Gate | path of the gate report (`logs/…-quality.md`), the verdict, what you changed to pass |
| No honest test possible | why, and what covers the behaviour instead |
| Equivalent mutant | file:line, the mutation, and why no test can observe it |

## Anti-patterns the verifier rejects

- A test written after the code that never failed.
- Assertions on mocks only, with no observable result checked.
- A test that would pass if the function returned nothing.
- Snapshot tests of whole objects used to avoid writing expectations.
- Coverage raised by calling code without asserting its result.
