"""Rendering helpers for installer-generated files."""

from .frontmatter import FrontmatterError, render_frontmatter, render_frontmatter_body
from .jsonc import (
    JsoncDocument,
    JsoncError,
    JsoncRewriteError,
    parse_jsonc,
    read_jsonc,
    rewrite_jsonc,
)
from .regions import (
    REGION_END_TEMPLATE,
    REGION_START_TEMPLATE,
    has_region,
    render_region,
    strip_region,
)
from .template import (
    InvalidTemplateError,
    TemplateError,
    UnknownVariableError,
    render_template,
)

__all__ = [
    "FrontmatterError",
    "InvalidTemplateError",
    "JsoncDocument",
    "JsoncError",
    "JsoncRewriteError",
    "REGION_END_TEMPLATE",
    "REGION_START_TEMPLATE",
    "TemplateError",
    "UnknownVariableError",
    "has_region",
    "parse_jsonc",
    "read_jsonc",
    "render_frontmatter",
    "render_frontmatter_body",
    "render_region",
    "render_template",
    "rewrite_jsonc",
    "strip_region",
]
