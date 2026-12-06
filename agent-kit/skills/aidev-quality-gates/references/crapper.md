# crapper

[crapper](https://github.com/unclebob/crapper) (0BSD) computes, per function, cyclomatic complexity (CC), coverage and
`CRAP = CC² × (1 − coverage)³ + CC`. Scores of 1–5 are low risk, 5–30 are worth a look, and 30+ means complex and untested.

## What counts as a decision (TypeScript / JavaScript)

`if`, loops, `catch`, `?:`, each `switch` label, `&&`, `||`, `??`, `?.`. Entries are:

- top-level functions, class methods and top-level arrow functions;
- inline Express-style route callbacks, which get their own entries named `GET /path`.

Other nested callbacks count toward their enclosing function. Python counts `if`, `elif`, loops, `except`, `match` cases,
comprehension filters, conditional expressions and each `and` / `or`.

## In the harness

- Runs in the **app image** (`ub` service), because it runs the project's tests to get LCOV.
- `UB_COVERAGE_CMD` replaces crapper's default coverage command. crapper's default for Vitest runs `npm install` of the coverage
  provider into the project, which fails in pnpm workspaces and then scores everything 0 %. The harness provides the provider at
  `/node_modules` instead (rule H1).
- **H2:** when no `lcov.info` was written, `ub.sh` exits 3 even though crapper exited 0.
- Output: a table worst-first on stdout, and `.metrics/crap.edn` (git-excluded) with
  `{:name :namespace :complexity :coverage :crap}`. The namespace is the dotted module path relative to the source root, e.g.
  `orders.order.service.OrderService`.
- Test files (`*.spec.ts`, `test/`, `spec/`) and `node_modules`, `vendor`, `target` are never scored.

## Useful options (passed by ub.sh or directly through `ub.sh crap <paths>`)

| Option | Effect |
| --- | --- |
| paths / filters | only these files, trees or path fragments |
| `--changed` (ub.sh) | files changed since the merge-base |
| `--threshold N` (crapper) | exit 2 when the worst score is higher; the gate report uses `UB_CRAP_MAX` instead |
