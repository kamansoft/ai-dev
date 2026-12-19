"""Deterministic YAML subset for tool-native frontmatter."""

import json
import re
from collections.abc import Mapping
from typing import Any


class FrontmatterError(ValueError):
    """Raised when frontmatter contains unsupported YAML values."""


_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def render_frontmatter_body(values: Mapping[str, Any]) -> str:
    """Render a deterministic YAML mapping without delimiters."""

    lines: list[str] = []
    for key, value in values.items():
        if not isinstance(key, str) or not _KEY_PATTERN.fullmatch(key):
            raise FrontmatterError(f"invalid frontmatter key {key!r}")
        rendered = _render_value(value)
        separator = ":" if rendered.startswith("\n") else ": "
        lines.append(f"{key}{separator}{rendered}")
    return "\n".join(lines) + ("\n" if lines else "")


def render_frontmatter(values: Mapping[str, Any], body: str = "") -> str:
    """Render frontmatter delimiters, YAML values, and an optional body."""

    return f"---\n{render_frontmatter_body(values)}---\n{body}"


def _render_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return _render_list(value)
    raise FrontmatterError(f"unsupported frontmatter value {value!r}")


def _render_list(values: list[Any]) -> str:
    if not values:
        return "[]"
    if all(isinstance(item, int) and not isinstance(item, bool) for item in values):
        return "\n" + "\n".join(f"  - {item}" for item in values)
    if all(isinstance(item, str) for item in values):
        return "\n" + "\n".join(
            f"  - {json.dumps(item, ensure_ascii=False)}" for item in values
        )
    raise FrontmatterError(f"unsupported frontmatter list {values!r}")
