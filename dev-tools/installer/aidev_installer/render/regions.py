"""Managed region rendering for shared project files."""

import re


REGION_START_TEMPLATE = "<!-- >>> ai-dev:{region} (managed, do not edit inside) >>> -->"
REGION_END_TEMPLATE = "<!-- <<< ai-dev:{region} <<< -->"
_REGION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def has_region(text: str, region: str) -> bool:
    """Return whether a named managed region exists."""

    start, end = _markers(region)
    return _bounds(text, start, end) is not None


def render_region(text: str, region: str, content: str) -> str:
    """Insert or replace a managed region while preserving outside text."""

    start, end = _markers(region)
    block = _block(region, content)
    bounds = _bounds(text, start, end)
    if bounds is None:
        if not text:
            return block
        return f"{text}\n\n{block}"
    region_start, region_end = bounds
    return text[:region_start] + block + text[region_end:]


def strip_region(text: str, region: str) -> str:
    """Remove a managed region and its insertion separator."""

    start, end = _markers(region)
    bounds = _bounds(text, start, end)
    if bounds is None:
        return text
    region_start, region_end = bounds
    prefix = text[:region_start]
    suffix = text[region_end:]
    if not suffix and prefix.endswith("\n\n"):
        prefix = prefix[:-2]
    return prefix + suffix


def _markers(region: str) -> tuple[str, str]:
    if not isinstance(region, str) or not _REGION_PATTERN.fullmatch(region):
        raise ValueError(f"invalid managed region name {region!r}")
    return (
        REGION_START_TEMPLATE.format(region=region),
        REGION_END_TEMPLATE.format(region=region),
    )


def _block(region: str, content: str) -> str:
    start, end = _markers(region)
    body = content.rstrip("\n")
    return f"{start}\n{body}\n{end}"


def _bounds(text: str, start: str, end: str) -> tuple[int, int] | None:
    region_start = text.find(start)
    if region_start < 0:
        return None
    region_end = text.find(end, region_start + len(start))
    if region_end < 0:
        raise ValueError("managed region has an opening marker without a closing marker")
    return region_start, region_end + len(end)
