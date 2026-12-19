# mutator

[mutator](https://github.com/unclebob/mutator) (0BSD) changes one operator at a time (a **mutant**) and runs the tests:

| Outcome | Meaning |
| --- | --- |
| killed | the tests failed: they notice the change (good) |
| survived | the tests still pass: an assertion is missing |
| uncovered | no test reaches that line; the mutant is not run |

## TypeScript mutations

`true`/`false`, `==`/`!=`, `===`/`!==`, `<`/`<=`, `>`/`>=`, `+`/`-`, `*`/`/`, `&&`/`||`, `??` to `||`, `?.` to `.`, deleting `!`
and unary `-`, and `0`/`1`. Python uses the same set spelled `and`/`or`, `not`, `True`/`False`.

## In the harness

- Runs in the **app image**; each mutant runs `UB_TEST_CMD` in a worker copy under `target/mutation-workers/`, which is removed
  after the file.
- **H3:** a Vitest config outside the repository root must be passed with `--root <dir> --config <file>`. Otherwise the worker reaches
  the config through a symlink, the real tree is tested, and every mutant falsely survives. `ub.sh` refuses such a command (exit 2).
- **H4:** after a run with survivors, `ub.sh` applies the first survivor to the real file, runs the tests and restores the file byte
  for byte. If the tests fail, the setup is broken (exit 4) and the survivors are not real.
- It uses the coverage of the last `ub.sh crap` (`--use-existing-coverage`) and runs crap first if there is none.
- It is differential after the first run: survivors and every site in a changed function are re-run.
- Timing: each mutant runs the test command once (about 6–8 s with 2 workers on a suite of about 400 tests). A story's changed files take minutes; a whole tree
  of several hundred sites takes 15–30 minutes, so do not run it.
- Output: `.metrics/mutate/<namespace>.edn` with `:forms [{:id :file :line :end-line :killed :survived :uncovered :sites}]`.

## Reading a survivor

`SURVIVED  src/retry.ts:53 0 -> 1` means that with `attempts <= 1` instead of `attempts <= 0`, every
test still passes. Add the test that tells them apart (`retryBand(1)` must be `'few'`), run the gate again, and log the test name.
