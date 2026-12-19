"""Strategy package that auto-imports every strategy module."""

import importlib
import pkgutil
from pathlib import Path

from .base import Artifact, Finding, ToolStrategy, WizardOption

_PACKAGE_DIR = Path(__file__).parent
_NON_STRATEGY_MODULES = {"base", "shared"}


def _load_strategy_modules() -> None:
    """Import every module in this package so its strategies register."""

    for _, name, _ in pkgutil.iter_modules([str(_PACKAGE_DIR)]):
        if name in _NON_STRATEGY_MODULES:
            continue
        try:
            importlib.import_module(f"{__name__}.{name}")
        except ModuleNotFoundError as error:
            missing = error.name
            if missing == f"{__name__}.{name}":
                continue
            raise


_load_strategy_modules()

__all__ = ["Artifact", "Finding", "ToolStrategy", "WizardOption"]
