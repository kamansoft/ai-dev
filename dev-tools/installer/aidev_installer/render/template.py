"""Safe rendering of named template variables."""

import re
from collections.abc import Mapping
from typing import Any


class TemplateError(ValueError):
    """Raised when a template cannot be rendered safely."""


class InvalidTemplateError(TemplateError):
    """Raised when a template contains unsupported variable syntax."""


class UnknownVariableError(TemplateError):
    """Raised when a template variable has no supplied value."""


_VARIABLE_PATTERN = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
_EXPRESSION_PATTERN = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)


def render_template(template: str, variables: Mapping[str, Any]) -> str:
    """Render only ``{{name}}`` placeholders with literal supplied values."""

    invalid = _find_invalid_expression(template)
    if invalid is not None:
        raise InvalidTemplateError(
            f"unsupported template expression {invalid!r}; only {{{{name}}}} variables are allowed"
        )
    if "{{" in _VARIABLE_PATTERN.sub("", template):
        raise InvalidTemplateError(
            "unclosed template variable; only {{name}} variables are allowed"
        )

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in variables:
            raise UnknownVariableError(f"unknown template variable {name!r}")
        return str(variables[name])

    return _VARIABLE_PATTERN.sub(replace, template)


def _find_invalid_expression(template: str) -> str | None:
    for match in _EXPRESSION_PATTERN.finditer(template):
        expression = match.group(1)
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", expression):
            return expression
    return None
