# dryer

[dryer](https://github.com/unclebob/dryer) (0BSD) finds functions whose **structure** is the same once local names, field names and
literals are removed. The score is the Jaccard similarity of structural fingerprints, from 0 to 1. Called function and method names,
operators and tree shape stay, so `order.total` and `row.amount` count as the same shape.

## In the harness

- Static: runs in the **workbench**; no tests, no app image.
- `ub.sh dry` uses `--threshold UB_DRY_MIN` (0.8, per ub-mode). The upstream default is 0.82. Candidates under 4 lines or 20
  normalised nodes are skipped.
- The gate runs dryer on the **whole** `UB_SRC`, so a new function that copies an old one is found. It reports only pairs where one
  side overlaps a changed function.
- Output: `.metrics/dry.edn` with `{:score :language :left {:file :start-line :end-line} :right {...}}`.

## Fixing a pair (scope rule)

| Pair | What to do |
| --- | --- |
| both sides are story code | extract the shared shape into one function (one decision in one place) |
| one side is story code, one side is existing code | change only the story's side: reuse the existing function if it fits; otherwise log why the shape repeats |
| both sides are existing code | observation only |

Not every similar shape is a duplicate decision. Two route handlers with the same skeleton but different rules can stay; log the
reason.
