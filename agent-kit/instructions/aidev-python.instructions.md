---
applyTo: "**/*.py"
---
# Python: the rules most often broken

Full pack: skill `aidev-coding-standards` (`references/python.md`). The standard decides HOW code is written, the repository decides WHERE files go; in doubt follow the repository, and the versions and tools it declares in `pyproject.toml` beat the pack.

- PEP 8 naming: `snake_case` functions and variables, `CapWords` classes, `UPPER_SNAKE` constants. Imports in three groups at the top, never `from x import *`.
- Annotate every parameter and return type (`-> None` explicitly). `X | None`, not `Optional[X]`; `list[int]`, not `typing.List`.
- Public modules, classes and functions have a docstring (PEP 257).
- No bare `except:`, no `except Exception: pass`, no mutable default arguments, no `assert` for validating input, no `print` for logging.
- `# type: ignore` and `# noqa` only with the specific code and a reason.
- Metadata and tool settings live in `pyproject.toml`. One toolchain: Ruff (lint and format) plus one type checker (mypy or pyright), plus pytest; never two lint or format toolchains at once.
- Run in the container: `ruff check .`, `ruff format --check .`, `mypy --strict src` (or `pyright`), `pytest`.
