#!/usr/bin/env python3
"""aidev-guards.py: PreToolUse / UserPromptSubmit hook enforcing guards G1-G9 of ai-dev.

Reads the hook JSON on stdin, prints a decision JSON on stdout, always exits 0.
Decision order: deny beats ask beats allow. The output never contains secret values, only the guard id and a reason.
The payload shapes of VS Code (tool_name / tool_input) and of the Copilot CLI (toolName / toolArgs) are both accepted.

G1 ask   a source edit with no developer approval (approve.sh grants a time-limited window)
G2 deny  class-A secrets: .env files, keys, cloud and SSH config, the MCP user config, generated passwords, environment dumps
G3 ask   anything others can see: push, pull request or issue writes, gh api writes
G4 deny  merging, plain --force, pushing to a protected branch, git pull without --rebase
G5 deny  git add -A / ., a raw git commit where the project requires dgit.sh, a malformed commit subject, protected files,
         human-owned story files
G6 deny  project tooling on the host (package managers, runtimes, test and lint tools)
G7 ask   leaving scope: files listed as "ask" in config/guards.conf, the shared toolkit, other projects' notes, stopping containers
G8 deny  automated assistant reviews requested by an agent
G9 warn  a secret-shaped string in the prompt

What each guard protects is configured in config/guards.conf (and config/guards.local.conf on one machine); the toolkit location comes
from this file's own place, or from AIDEV_HOME.
"""
import fnmatch
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from aidev_guard_io import parse_dialect, render_output, to_guard_payload, normalize_payload

TOOLKIT = os.path.realpath(os.environ.get("AIDEV_HOME") or os.path.join(HERE, "..", "..", ".."))
NOTES_ROOT = os.path.join(TOOLKIT, "projects-dev-notes")
TOOLKIT_LINK = "ai-dev"

SECRET_SHAPES = re.compile(
    r"gh[opsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|\b(?:AKIA|ASIA)[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}")

SAFE_ENV = r"(?:\.env\.(?:example|sample|template)|\.env\.d\.ts)"
DEFAULT_HOST_TOOLS = ["pnpm", "npm", "npx", "yarn", "corepack", "node", "tsc", "eslint", "prettier", "jest", "nest",
                      "python", "python3", "pip", "pip3", "poetry", "pytest", "ruff", "mypy", "composer", "php", "phpunit", "phpstan",
                      "crapper", "dryer", "mutator", "clj", "clojure", "java", "uv"]


def emit(decision: str | None = None, reason: str = "", message: str | None = None, dialect: str = "claude") -> None:
    print(json.dumps(render_output(dialect, decision, reason, message)))


def load_conf():
    conf = {"protected": [], "secret": [], "branch": [], "ask": [], "host-tool": [], "allow-host-tool": [], "require-dgit": []}
    for name in ("guards.conf", "guards.local.conf"):
        try:
            lines = open(os.path.join(TOOLKIT, "config", name), encoding="utf-8").read().splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            kind, _, value = line.partition(" ")
            if kind in conf and value.strip():
                conf[kind].append(value.strip())
    return conf


def env_value(path, key):
    try:
        for line in open(path, encoding="utf-8").read().splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return ""


def strings(value, acc):
    if isinstance(value, str):
        acc.append(value)
    elif isinstance(value, dict):
        for v in value.values():
            strings(v, acc)
    elif isinstance(value, list):
        for v in value:
            strings(v, acc)


def find_paths(tool_input):
    paths = []
    for key, v in (tool_input.items() if isinstance(tool_input, dict) else []):
        if re.search(r"path|file|uri", key, re.I) and not re.search(r"text|content|string|body", key, re.I):
            strings(v, paths)
    for key in ("edits", "files", "replacements"):
        for item in (tool_input.get(key) or []) if isinstance(tool_input, dict) else []:
            if isinstance(item, dict):
                for k2, v2 in item.items():
                    if re.search(r"path|file|uri", k2, re.I):
                        strings(v2, paths)
    return [p.replace("file://", "") for p in paths]


def strip_quotes(cmd):
    return re.sub(r"'[^']*'|\"[^\"]*\"", "''", cmd)


def repo_root(cwd):
    d = os.path.realpath(cwd or os.getcwd())
    while d != "/":
        if os.path.exists(os.path.join(d, ".git")):
            return d
        d = os.path.dirname(d)
    return None


def glob_match(rel, pattern):
    pattern = pattern.rstrip("/")
    if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(rel, pattern + "/*"):
        return True
    return "/" not in pattern and fnmatch.fnmatch(os.path.basename(rel), pattern)


def notes_owner(path):
    """The project whose notes folder holds a real path, else None."""
    if path == NOTES_ROOT or not path.startswith(NOTES_ROOT + os.sep):
        return None
    return path[len(NOTES_ROOT) + 1:].split(os.sep)[0]


def secret_path(p, conf, root=None):
    q = p.replace("\\", "/")
    if re.search(SAFE_ENV + r"$", q):
        return False
    if (re.search(r"(^|/)\.env(\.[A-Za-z0-9_-]+)?$", q)
            or re.search(r"\.(ovpn|pem|key|p12|pfx|jks|tfvars)$|\.tfstate(\.[^/]*)?$|(^|/)id_(rsa|ed25519)[^/]*$|/\.aws/|/\.ssh/|"
                         r"(^|/)(data|database)\.env$|\.copilot/mcp-config\.json|(^|/)\.(npmrc|netrc|pypirc)$", q)
            or re.search(r"local-dev/(env|tmp|logs|backup)(/|$)|dev-tools/data/env/", q)):
        return True
    rel = q[len(root) + 1:] if root and q.startswith(root + "/") else q.lstrip("/")
    return any(glob_match(rel, g) or glob_match(os.path.basename(q), g) for g in conf["secret"])


def evaluate(payload, conf):
    name = str(payload.get("tool_name") or payload.get("toolName") or "")
    tool_input = payload.get("tool_input") or payload.get("toolArgs") or {}
    if isinstance(tool_input, str):
        try:
            tool_input = json.loads(tool_input)
        except ValueError:
            tool_input = {"command": tool_input}
    cwd = payload.get("cwd") or os.getcwd()
    root = repo_root(cwd)
    project = os.environ.get("AIDEV_PROJECT") or (os.path.basename(root) if root else "")
    pe = os.path.join(NOTES_ROOT, project, "local-dev", "project.env") if project else ""
    default_branch = env_value(pe, "AIDEV_DEFAULT_BRANCH") if pe else ""
    branches = sorted(set(conf["branch"] + ([default_branch] if default_branch else [])))
    low = name.lower()
    command = ""
    if isinstance(tool_input, dict):
        for k in ("command", "cmd", "script", "commandLine"):
            if isinstance(tool_input.get(k), str):
                command = tool_input[k]
                break
    paths = find_paths(tool_input)
    category = payload.get("_tool_category") or ""
    is_edit = (category == "edit" or bool(re.search(r"edit|create|write|replace|patch|apply|delete|rename|move", low))) and not command
    is_mcp = category == "mcp" or low.startswith("mcp") or "github" in low or "gitkraken" in low
    deny, ask = [], []
    bare = strip_quotes(command)
    flat = []
    strings(tool_input, flat)
    blob = "\n".join(flat)

    # ---- G8
    if re.search(r"\bcopilot\s+review\b", blob):
        deny.append(("G8", "an automated assistant review is not requested by an agent"))

    # ---- G2 class-A secrets (paths and commands)
    for p in paths:
        if secret_path(os.path.join(cwd, p) if not os.path.isabs(p) else p, conf, root):
            deny.append(("G2", "class-A secret file; use env-view.sh or hand the check to the developer"))
            break
    if command:
        c = bare
        if "env-view.sh" not in c:
            if re.search(r"(^|[\s/=<>'\"])\.env(\.(?!example|sample|template)[A-Za-z0-9_-]+)?(\s|$|['\"|;&])", command) \
                    or re.search(r"\.ovpn|~/\.aws|\$HOME/\.aws|/\.aws/|~/\.ssh|/\.ssh/|(data|database)\.env|mcp-config\.json|"
                                 r"local-dev/(env|tmp|logs|backup)\b|dev-tools/data/env\b|\.tfvars\b|\.tfstate\b|id_(rsa|ed25519)", command):
                deny.append(("G2", "command touches a class-A secret location"))
            for g in conf["secret"]:
                if g.strip("*/") and g.strip("*/") in command:
                    deny.append(("G2", "command touches a path listed as secret in guards.conf"))
                    break
        if re.search(r"(^|[;&|]\s*)(printenv|env)(\s|$)|\becho\s+\"?\$\{?[A-Za-z_]*(TOKEN|SECRET|PASSWORD|KEY)"
                     r"|\bdocker\s+(compose\s+)?(exec|run)\b.*\s(printenv|env)(\s|$)"
                     r"|\bgh\s+auth\s+(token|status\s+(-t|--show-token))|mcp-register\.sh", c) \
                or re.search(r"\bdocker\s+(container\s+)?inspect\b.*\bEnv\b", command):
            deny.append(("G2", "command prints environment or token values, or opens the MCP user config"))
        if re.search(r"\bdocker\s+compose\b.*\bconfig\b", c) and not re.search(r"--quiet|\s-q(\s|$)|--services|--images|--hash", c):
            deny.append(("G2", "docker compose config prints env_file values (passwords); use: docker compose config --quiet"))

    # ---- G9 inside tool arguments (a secret pasted into a command or file)
    if SECRET_SHAPES.search(blob):
        deny.append(("G2", "a secret-shaped value is in the tool arguments"))

    if command:
        segs = [s.strip() for s in re.split(r"&&|\|\||;|\|", bare)]
        # ---- G6 host tooling
        tools = [t for t in (DEFAULT_HOST_TOOLS + conf["host-tool"]) if t not in conf["allow-host-tool"]]
        for s in segs:
            first = re.sub(r"^(sudo|env|time)\s+", "", s).split(" ")[0] if s else ""
            first = os.path.basename(first)
            if first in tools and not re.search(r"(^|[\s/])" + TOOLKIT_LINK + r"/dev-tools/", s) and not re.search(r"\bdocker\b", s):
                deny.append(("G6", "run project tooling inside Docker (docker compose exec <service> ...)"))
                break
        gitcmd = bool(re.search(r"(^|[\s/])(git|dgit\.sh)\s", bare))
        # ---- G4 never merge
        if re.search(r"\bgh\s+pr\s+merge|(^|[\s/])(git|dgit\.sh)\s+merge\b|\bpr\s+merge\b", bare):
            deny.append(("G4", "merging is done by people, never by the agent"))
        if re.search(r"(git|dgit\.sh)\s+pull\b", bare) and "--rebase" not in bare:
            deny.append(("G4", "git pull without --rebase creates a merge; use fetch + rebase"))
        if re.search(r"(git|dgit\.sh)\s+push\b", bare):
            if re.search(r"\s(--force|-f)(\s|$)", bare) and "--force-with-lease" not in bare:
                deny.append(("G4", "plain force push is not allowed; use --force-with-lease after approval"))
            for b in branches:
                if re.search(r"\s(?:HEAD:|\+)?" + re.escape(b) + r"(\s|$)", bare):
                    deny.append(("G4", f"pushing to the protected branch '{b}' is not allowed"))
                    break
            ask.append(("G3", "push is visible to others; show the push summary and wait for yes"))
        # ---- G3 other remote writes
        if re.search(r"\bgh\s+pr\s+(create|edit|comment|ready|close|reopen|review)\b|\bgh\s+(issue|release|workflow)\s+(create|edit|comment|close|run)|\s--delete\b.*origin", bare) \
                or (re.search(r"\bgh\s+api\b", bare) and re.search(r"(-X|--method)\s*(POST|PATCH|PUT|DELETE)|\s(-f|-F|--field|--raw-field)\s", command, re.I)):
            ask.append(("G3", "this changes something others can see"))
        if re.search(r"/deploy", command):
            ask.append(("G3", "a /deploy comment triggers a deployment"))
        # ---- G5
        if gitcmd and re.search(r"\badd\s+(-A|--all|\.)(\s|$)", bare):
            deny.append(("G5", "stage files by name, never git add -A or ."))
        if re.search(r"(^|[\s;&|])git\s+commit\b", bare) and conf["require-dgit"][-1:] == ["yes"]:
            deny.append(("G5", "this project commits through ai-dev/dev-tools/core/bin/dgit.sh so hooks run in the container"))
        m = re.search(r"commit\b.*?\s-m\s*(?:\"([^\"]+)\"|'([^']+)')", command)
        if m and "--amend" not in command:
            message = m.group(1) or m.group(2) or ""
            subject = message.splitlines()[0] if message else ""
            if not re.match(r"^(feat|fix|docs|style|refactor|test|chore|perf|ci|build|revert)(\([^)]+\))?!?: \S.*", subject) or len(subject) > 72:
                deny.append(("G5", "commit subject must be 'type(scope): TICKET summary', 72 characters at most"))
            if re.search(r"\b" + TOOLKIT_LINK + r"\b|projects-dev-notes", message):
                deny.append(("G5", "commit messages must not reference the toolkit or story notes"))
        # ---- G7 stopping containers
        if re.search(r"\bdocker\s+(stop|rm|kill|restart)\b|\bdocker\s+compose\b.*\b(down|stop|rm)\b", bare):
            ask.append(("G7", "stopping or removing containers may affect other projects"))

    # ---- edits
    if is_edit or (paths and not command and not re.search(r"read|view|search|grep|list|open|get", low)):
        for p in paths:
            q = os.path.realpath(p) if os.path.isabs(p) else os.path.realpath(os.path.join(cwd, p))
            qs = q.replace("\\", "/")
            rel = qs[len(root) + 1:] if root and qs.startswith(root + "/") else qs
            for g in conf["protected"]:
                if glob_match(rel, g):
                    deny.append(("G5", f"protected file ({g}); see config/guards.conf"))
            if re.search(r"\.edit-approval$", qs):
                deny.append(("G1", "only the developer grants edit approval (approve.sh)"))
            owner = notes_owner(qs)
            if owner is not None:
                parts = qs[len(NOTES_ROOT) + 1:].split(os.sep)
                if len(parts) == 3 and parts[2] == parts[1] + ".md":
                    deny.append(("G5", "human-owned story file; never edited by an agent"))
                if owner != project:
                    ask.append(("G7", f"another project's notes folder ({owner})"))
                continue
            if qs == TOOLKIT or qs.startswith(TOOLKIT + "/"):
                ask.append(("G7", "the shared toolkit changes only with the developer's explicit confirmation"))
                continue
            if root and qs.startswith(root + "/"):
                for g in conf["ask"]:
                    if glob_match(rel, g):
                        ask.append(("G7", f"file outside the allowed locations ({g}); see config/guards.conf"))
                        break
                ok = False
                try:
                    ok = float(open(os.path.join(NOTES_ROOT, project, ".edit-approval")).read().strip() or 0) > time.time()
                except (OSError, ValueError):
                    ok = False
                if not ok and not rel.startswith(".git/info/"):
                    ask.append(("G1", "no recorded approval for source edits; run approve.sh after approving the plan"))

    # ---- MCP tools for GitHub / GitKraken
    if is_mcp:
        if re.search(r"merge", low):
            deny.append(("G4", "merging is never done by the agent"))
        if re.search(r"create_pull_request|update_pull_request|pull_request_create|git_push|add_issue_comment|issues_add_comment|create_issue|update_issue|push_files|create_or_update_file|delete_file|create_branch|pull_request_create_review|add_comment", low):
            ask.append(("G3", "this MCP tool changes something others can see"))
    return deny, ask


def run(dialect: str) -> None:
    try:
        raw = json.load(sys.stdin)
    except ValueError:
        if dialect == "claude":
            emit()
        else:
            emit("deny", "unreadable hook input", dialect=dialect)
        return
    if dialect == "claude":
        payload = raw
        event = str(payload.get("hook_event_name") or payload.get("hookEventName") or "")
        prompt = str(payload.get("prompt") or "")
        has_tool = bool(payload.get("tool_name") or payload.get("toolName"))
    else:
        normalized = normalize_payload(raw, dialect)
        payload = to_guard_payload(raw, dialect)
        event = normalized["event"]
        prompt = normalized["prompt"]
        has_tool = bool(normalized["tool"])
    if event == "UserPromptSubmit" or (prompt and not has_tool):
        if SECRET_SHAPES.search(prompt):
            emit(message="G9: your message contains something shaped like a credential (token, key or JWT). It is now in this "
                         "conversation; rotate it, and clear any IDE text selection of .env files before sending.", dialect=dialect)
        else:
            emit(dialect=dialect)
        return
    deny, ask = evaluate(payload, load_conf())
    if deny:
        emit("deny", "; ".join(f"{g}: {r}" for g, r in dict.fromkeys(deny)), dialect=dialect)
    elif ask:
        emit("ask", "; ".join(f"{g}: {r}" for g, r in dict.fromkeys(ask)), dialect=dialect)
    else:
        emit("allow", "", dialect=dialect)


def main(argv: list[str] | None = None) -> None:
    dialect = parse_dialect(argv)
    try:
        run(dialect)
    except Exception:
        if dialect == "claude":
            raise
        emit("deny", "internal guard error", dialect=dialect)


if __name__ == "__main__":
    main()
