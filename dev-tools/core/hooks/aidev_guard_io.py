"""Normalise ai-dev guard hook payloads and render dialect-specific decisions."""

import argparse
import json
import os
import re
from typing import Any, cast


DIALECTS = ("copilot", "claude", "cursor", "antigravity", "plugin-json")
SHELL_TOOLS = {"bash", "powershell", "shell", "run_command"}
EDIT_TOOLS = {"edit", "create", "write", "apply_patch", "str_replace_editor", "write_file", "edit_file", "delete"}
DEFAULT_MCP_SERVERS = ("github-mcp-server", "gitkraken")
PATH_KEY = re.compile(r"path|file|uri", re.I)
NON_PATH_KEY = re.compile(r"text|content|string|body", re.I)


def parse_dialect(argv: list[str] | None = None) -> str:
    """Return the dialect selected on the command line."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--dialect", choices=DIALECTS, default="claude")
    return parser.parse_args(argv).dialect


def normalize_tool_name(tool: str, registered_servers: tuple[str, ...] = DEFAULT_MCP_SERVERS) -> str:
    """Return the guard category for a tool name, or an empty string."""
    name = str(tool or "").strip()
    lowered = name.lower()
    if lowered in SHELL_TOOLS:
        return "shell"
    if lowered in EDIT_TOOLS:
        return "edit"
    if lowered.startswith("mcp") or lowered.startswith("call_mcp_tool"):
        return "mcp"
    for server in registered_servers:
        prefix = str(server).lower()
        if lowered.startswith(prefix + "_") or lowered.startswith(prefix + "-"):
            return "mcp"
    return ""


def _strings(value: Any, acc: list[str]) -> None:
    """Collect every string nested in a payload value."""
    if isinstance(value, str):
        acc.append(value)
    elif isinstance(value, dict):
        for nested in value.values():
            _strings(nested, acc)
    elif isinstance(value, list):
        for nested in value:
            _strings(nested, acc)


def _paths(value: Any, acc: list[str]) -> None:
    """Collect strings stored under path-like payload keys."""
    if isinstance(value, dict):
        for key, nested in value.items():
            if PATH_KEY.search(key) and not NON_PATH_KEY.search(key):
                _strings(nested, acc)
            else:
                _paths(nested, acc)
    elif isinstance(value, list):
        for nested in value:
            _paths(nested, acc)


def extract_arguments(payload: dict[str, Any], dialect: str) -> dict[str, Any]:
    """Extract the tool arguments from a dialect-specific payload."""
    value: Any
    if dialect == "claude":
        value = payload.get("tool_input")
    elif dialect == "copilot":
        value = payload.get("toolArgs")
    elif dialect == "cursor":
        value = payload.get("tool_input")
    elif dialect == "antigravity":
        value = (payload.get("toolCall") or {}).get("args")
    else:
        value = payload.get("args")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            value = {"command": value}
    if not isinstance(value, dict):
        return {}
    return cast(dict[str, Any], value)


def _command(arguments: dict[str, Any], payload: dict[str, Any], dialect: str) -> str:
    """Return the shell command carried by a payload."""
    for key, value in arguments.items():
        if str(key).lower() in {"command", "cmd", "script", "commandline"} and isinstance(value, str):
            return value
    if dialect == "cursor" and isinstance(payload.get("command"), str):
        return cast(str, payload["command"])
    return ""


def normalize_payload(payload: dict[str, Any], dialect: str) -> dict[str, Any]:
    """Return a common representation of a hook payload."""
    arguments = extract_arguments(payload, dialect)
    tool: Any
    if dialect == "claude":
        tool = payload.get("tool_name")
    elif dialect == "copilot":
        tool = payload.get("toolName")
    elif dialect == "cursor":
        tool = payload.get("tool_name")
    elif dialect == "antigravity":
        tool = (payload.get("toolCall") or {}).get("name")
    else:
        tool = payload.get("tool")
    paths: list[str] = []
    _paths(arguments, paths)
    _paths(payload.get("paths"), paths)
    event = payload.get("hook_event_name") or payload.get("hookEventName") or payload.get("event") or ""
    prompt = payload.get("prompt") or payload.get("user_prompt") or ""
    cwd = payload.get("cwd") or payload.get("workingDirectory") or os.getcwd()
    return {
        "event": str(event),
        "tool": str(tool or ""),
        "command": _command(arguments, payload, dialect),
        "paths": list(dict.fromkeys(paths)),
        "prompt": str(prompt),
        "cwd": str(cwd),
    }


def to_guard_payload(payload: dict[str, Any], dialect: str) -> dict[str, Any]:
    """Return a Claude-shaped payload plus the detected tool category."""
    normalized = normalize_payload(payload, dialect)
    arguments = dict(extract_arguments(payload, dialect))
    if normalized["command"]:
        arguments["command"] = normalized["command"]
    if normalized["paths"]:
        arguments.setdefault("paths", normalized["paths"])
    return {
        "tool_name": normalized["tool"],
        "tool_input": arguments,
        "cwd": normalized["cwd"],
        "_tool_category": normalize_tool_name(normalized["tool"]),
    }


def render_output(dialect: str, decision: str | None = None, reason: str = "", message: str | None = None) -> dict[str, Any]:
    """Render a guard decision in the requested dialect schema."""
    if dialect == "claude":
        output: dict[str, Any] = {}
        if decision:
            output["hookSpecificOutput"] = {
                "hookEventName": "PreToolUse",
                "permissionDecision": decision,
                "permissionDecisionReason": reason,
            }
        if message:
            output["systemMessage"] = message
        return output
    if dialect == "copilot":
        if decision:
            return {"permissionDecision": decision, "permissionDecisionReason": reason}
        return {"systemMessage": message} if message else {}
    if dialect == "cursor":
        text = reason or message or ""
        return {"permission": decision or "allow", "user_message": text, "agent_message": text}
    return {"decision": decision or "allow", "reason": reason or message or ""}
