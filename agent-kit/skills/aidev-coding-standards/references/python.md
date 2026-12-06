# Python pack

Seen 2026-11-19 (see the standards index). Tags: **[official]** (PEP or tool documentation), **[default]** (a tool's default), **[convention]**.

## Read the repository first

`pyproject.toml` (`requires-python`, tool tables), the lockfile, CI. Use the Python floor and the tools the repository declares. For a new project: Python 3.11 or newer (3.10 is end of life since 2026-10; 3.15 is the newest release), `src/` layout, everything configured in `pyproject.toml`.

## Rules

1. **[official, PEP 8]** 4 spaces, no tabs; `snake_case` for functions, variables and modules; `CapWords` for classes; `UPPER_SNAKE` for module constants. PEP 8 says 79 columns (72 for docstrings and comments); Ruff and Black default to 88. Use the repository's configured length.
2. **[official, PEP 8]** Imports at the top of the file in three groups (standard library, third party, local), one import per line, no `from x import *`. Ruff's `I` rules enforce the order.
3. **[official, PEP 8]** Compare to singletons with `is` or `is not`; never a bare `except:`; never `except Exception: pass`.
4. **[official, PEP 257]** Every public module, class and function has a docstring: triple double quotes, a one-line summary ending in a period, a blank line, then details when needed.
5. **[official, PEP 484 and 526]** Annotate every function parameter and return type (`-> None` explicitly), and attributes whose type is not obvious.
6. **[official, PEP 604]** `X | None` and `int | str`, not `Optional[X]` or `Union[...]`.
7. **[official, PEP 585]** Built-in generics: `list[int]`, `dict[str, Any]`; do not import `List` or `Dict` from `typing`.
8. **[convention]** No mutable default arguments (Ruff `B006`): default to `None` and create the value inside the function.
9. **[official, PEP 621]** Project metadata in `pyproject.toml` (`[project]`: `name`, `version`, `requires-python`, `dependencies`, `optional-dependencies`; `[build-system]`). Development dependencies in `[dependency-groups]` or optional dependencies; `requirements.txt` or `setup.py` is not the only source of metadata.
10. **[convention]** Tests: a top-level `tests/` folder, files `test_*.py`, `src/` layout; plain `assert`, no `self.assertEqual`; shared fixtures in `conftest.py`; table tests with `@pytest.mark.parametrize` (in pytest 9, `indirect`, `ids` and `scope` are keyword-only).
11. **[default]** `ruff format` replaces Black (88 columns, double quotes, magic trailing comma); `ruff check` replaces flake8, isort, pyupgrade and pydocstyle. Do not configure Ruff and flake8, Black or isort at the same time. Start from Ruff's default rule set and add groups with `lint.select`; avoid `ALL` (it enables new rules on every upgrade). Ruff infers its target from `requires-python`.
12. **[default]** One type checker as the gate, not both: `mypy --strict src` (strict enables: no untyped defs or calls, no implicit re-export, warn on redundant casts, unused ignores and returned `Any`, strict equality) or pyright with `typeCheckingMode = "strict"` (pyright's default is `standard`).
13. **[convention]** No `# type: ignore` or `# noqa` without the specific error code and a reason.
14. **[convention]** Logging through the `logging` module, not `print`; no secrets or personal data in log messages.
15. **[convention]** `assert` is for tests and invariants, not for validating input at runtime (it disappears under `-O`).
16. **[convention]** Exceptions: raise specific exception types with a message that names the bad value; define project exceptions in one module; do not use exceptions for normal control flow.

## Deviations reviewers flag

`Optional[X]` or `typing.List` on 3.10+; a missing return annotation; `from x import *`; bare `except:` or `except Exception: pass`; mutable defaults; `assert` as validation; tests that import the source through `sys.path` hacks; `print` as logging; `setup.py` or `requirements.txt` as the only metadata; two lint or format toolchains at once; `# noqa` or `# type: ignore` without a code.

**ub-mode (changed code only, skill `aidev-ub-mode`):** a test that never failed first, or that would still pass if the function returned nothing; assertions only on mocks; outside data validated again deep inside a service instead of at the boundary; a silenced type checker; a `catch` / `except` that only hides an error; a changed function over CRAP 10, with a duplicate ≥ 0.8, or with a surviving or uncovered mutant and no logged reason (`ub.sh gate`, skill `aidev-quality-gates`); an edit outside the plan's file list.

## Enforcement (run in the container)

```bash
ruff check .
ruff format --check .
mypy --strict src          # or: pyright
pytest
```

`pyproject.toml` tables: `[project]` (`requires-python`), `[tool.ruff]` (`line-length`, `target-version` if not inferred), `[tool.ruff.lint]` (`select`), `[tool.ruff.format]`, `[tool.mypy]` (`strict = true`) or `[tool.pyright]`, `[tool.pytest]` (pytest 9 native TOML; `[tool.pytest.ini_options]` still works, but never both styles in one file) with `testpaths` and `addopts`.
