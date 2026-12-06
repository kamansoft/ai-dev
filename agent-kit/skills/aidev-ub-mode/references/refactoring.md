# Refactoring: pin, change, prove

A refactoring changes structure, never behaviour. It happens only inside code the story changes (the scope rule).

1. **Pin.** Make sure tests describe what the code does now. If a branch is untested, add a characterisation test first. It passes
   against the current code. `ub.sh mutate <file>` shows behaviour that is not pinned yet: the survivors.
2. **Change.** One structural move at a time:
   - extract a pure decision function;
   - replace a boolean pair with a union or enum;
   - split a function whose CRAP is ≥ 10;
   - remove a duplicate the story introduced.
3. **Prove.** Same tests green, gate green: `ub.sh gate`. The commit body names the tests that prove it.

## Typical moves that lower CRAP

| Symptom | Move |
| --- | --- |
| Long `if` / `elif` / `else if` chain choosing a value | lookup table, or `match` / `switch` on a closed set (each case still counts) |
| Validation and decision mixed in one method | validate at the boundary, keep the decision pure |
| Several early returns for error cases | small `assert…` helpers that raise, each tested on its own |
| Nested loops with conditions | extract the inner body as a named function |

## Never

- Refactor and change behaviour in the same commit.
- Refactor code outside the plan's file list. Log it as an observation.
- Delete code you did not prove dead.
