"""Distribution-root resolution for the ai-dev installer.

Resolves the directory that holds ``agent-kit/``, ``dev-tools/``, ``config/``,
and ``VERSION`` — the installer's *toolkit root*.

Order of resolution:

1. ``AIDEV_TOOLKIT_ROOT`` environment variable, if set and valid (explicit
   override for tests or a pinned mirror).
2. Installed package data root (``importlib.resources``) — the later PyPI
   distribution case (phase 5); absent for the npm channel, which ships a
   vendor snapshot on ``PYTHONPATH`` instead.
3. Dev-mode / sibling-layout fallback: walk up from this file to find a
   directory containing both ``agent-kit`` and ``dev-tools`` as siblings.
   Serves both running from a toolkit checkout and from the npm package's
   ``vendor/`` snapshot, which is deliberately laid out the same way.
4. Raises :class:`WizardError` naming every attempt, so a broken install fails
   loudly instead of with a mid-render "file not found".
"""

from __future__ import annotations

import importlib.resources
import os
from pathlib import Path

from .wizard import WizardError

_SIBLING_MARKERS = ("agent-kit", "dev-tools", "config", "VERSION")


def resolve_toolkit_root() -> Path:
    """Resolve the directory holding ``agent-kit/``, ``dev-tools/``, ``config/``, ``VERSION``."""
    attempts: list[str] = []

    # 1. Explicit environment override.
    env_root = os.environ.get("AIDEV_TOOLKIT_ROOT")
    if env_root:
        candidate = Path(env_root).expanduser().resolve()
        attempts.append(f"AIDEV_TOOLKIT_ROOT={env_root!r} -> {candidate}")
        if _is_valid_toolkit_root(candidate):
            return candidate
        raise WizardError(
            f"AIDEV_TOOLKIT_ROOT points to an invalid toolkit root: {candidate}. "
            f"Expected a directory containing agent-kit/, dev-tools/, config/, VERSION."
        )

    # 2. Installed package data root (PyPI channel, phase 5).
    try:
        data_root = Path(importlib.resources.files("aidev_installer")) / "_data"
    except Exception:
        data_root = None
    if data_root is not None:
        attempts.append(f"importlib.resources('aidev_installer')/_data -> {data_root}")
        if _is_valid_toolkit_root(data_root):
            return data_root

    # 3. Dev-mode / sibling-layout fallback: walk up from this file.
    here = Path(__file__).resolve()
    candidate = here
    for _ in range(10):
        candidate = candidate.parent
        if not candidate.exists():
            break
        attempts.append(f"sibling-layout fallback -> {candidate}")
        if _is_valid_toolkit_root(candidate):
            return candidate

    detail = "; ".join(attempts) if attempts else "no resolution attempted"
    raise WizardError(
        "Could not resolve the ai-dev toolkit root. "
        f"Attempts: {detail}. "
        "Set AIDEV_TOOLKIT_ROOT to the directory containing agent-kit/, dev-tools/, "
        "config/, and VERSION, or run from a checkout/installed package that includes them."
    )


def _is_valid_toolkit_root(candidate: Path) -> bool:
    if not candidate.is_dir():
        return False
    return all((candidate / marker).exists() for marker in _SIBLING_MARKERS)
