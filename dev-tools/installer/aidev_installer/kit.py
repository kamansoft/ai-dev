"""Canonical kit data used by installer strategies."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class KitModel:
    """Tool-neutral kit data available to installer strategies."""

    schema_version: int = 1
    toolkit_version: str = ""
    agents: tuple[dict[str, Any], ...] = ()
    instructions: tuple[dict[str, Any], ...] = ()
    mcp_servers: tuple[dict[str, Any], ...] = ()
    items: tuple[dict[str, Any], ...] = ()


def item_selected(item: dict[str, Any], profile: str, language: str) -> bool:
    """Return whether a kit item is selected for a profile and language."""

    for token in item.get("filters", ()):
        if token == "*" or token == profile or token == f"lang:{language}":
            return True
    return False


def load_kit(toolkit_root: Path, profile: str, language: str) -> KitModel:
    """Load the canonical kit model and filter it for one project."""

    model_dir = Path(toolkit_root) / "agent-kit" / "model"

    def read(name: str) -> dict[str, Any]:
        return json.loads((model_dir / f"{name}.json").read_text(encoding="utf-8"))

    agents_model = read("agents")
    instructions_model = read("instructions")
    mcp_model = read("mcp")
    kit_model = read("kit")
    version_file = Path(toolkit_root) / "VERSION"
    version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else ""
    instructions = tuple(
        instruction
        for instruction in instructions_model.get("instructions", ())
        if item_selected(
            {
                "filters": [
                    "*"
                    if instruction.get("languages") == ["*"]
                    else f"lang:{language_name}"
                    for language_name in instruction.get("languages", ())
                ]
            },
            profile,
            language,
        )
    )
    items = tuple(
        item for item in kit_model.get("items", ()) if item_selected(item, profile, language)
    )
    return KitModel(
        schema_version=int(kit_model.get("schema_version", 1)),
        toolkit_version=version,
        agents=tuple(agents_model.get("agents", ())),
        instructions=instructions,
        mcp_servers=tuple(mcp_model.get("servers", ())),
        items=items,
    )
