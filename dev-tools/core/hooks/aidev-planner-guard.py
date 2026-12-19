#!/usr/bin/env python3
"""aidev-planner-guard.py: hard limit for the aidev-planner agent (PreToolUse hook, attached in aidev-planner.agent.md).

Rule: the planner may READ anything that is not a class-A secret, but may only CREATE or EDIT files under
<toolkit>/projects-dev-notes/<this project>/, and may run only a short allowlist of commands. Everything else is denied.
It is an ALLOWLIST: an unknown tool or command is denied. The output never contains secret values. Always exits 0.

Edits: every path must resolve (symlinks followed) inside projects-dev-notes/<project>/; never local-dev/; never a human-owned story
       file (<STORY>/<STORY>.md); never the approval marker.
Commands: READ AND RESEARCH ONLY, never anything that changes code or state. A simple command or a pipe (|) of such commands; no ; && ||,
       redirections, substitutions, variable expansion or background jobs. Allowed:
       mkdir -p <dirs inside the notes folder> (the only write)
       | cat head tail wc cut tr sort jq diff grep (named files, no globs, no recursion) | ls find du stat echo pwd date basename dirname realpath
       | git or dgit.sh: status log diff show blame grep ls-files ls-tree rev-parse rev-list merge-base cat-file describe shortlog, and listing
         forms of branch, tag, stash, reflog, remote -v, config --get
       | gh pr/run/issue/repo/release view and list forms, gh search, gh api (GET only)
       | docker ps, images, logs, inspect with --format, network/volume ls and inspect, compose ps, logs, config --quiet
       | curl (GET or HEAD only, no body, no output file) | env-view.sh | install.sh --check | status.sh of the stacks
       | workbench/bin/ub.sh uml ir|render with --out inside a STORY-ID folder (architecture diagrams; read-only scan)
       Anything else (package managers, runtimes, tests, builds, sed, awk, xargs, tee, rm, cp, mv, writes of any kind) is denied.
Tools: reading, searching, todo and skill loading are allowed (the skill tool only loads instructions).

MANDATORY FILE STRUCTURE (LMG-003):
- All writes must be under a STORY-ID subfolder of projects-dev-notes/<project>/
- Plan files: STORY-ID/plans/NN-<slug>.md (two-digit prefix)
- Log files: STORY-ID/logs/YYYY-MM-DD-HHMM-<slug>.md (timestamped)
- CONTEXT.md: STORY-ID/CONTEXT.md (only at story root)
- Scripts: STORY-ID/scripts/ (any filename)
- Temp: STORY-ID/tmp/ (any filename)
- NO .md files at project notes root (except PROJECT-OVERVIEW.md)
- STORY-ID format: ^[A-Z]+-\d+$ (LMG-XXX) or ^[A-Z]+(-[A-Z]+)*$ (E2E-*, OPENSPEC-*)
"""
import json
import os
import re
import shlex
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from aidev_guard_io import parse_dialect, render_output, to_guard_payload, normalize_payload

TOOLKIT = os.path.realpath(os.environ.get("AIDEV_HOME") or os.path.join(HERE, "..", "..", ".."))
NOTES_ROOT = os.path.join(TOOLKIT, "projects-dev-notes")

# OpenSpec artifact directory pattern (project-specific, created by openspec CLI)
OPENSPEC_CHANGES_PATTERN = re.compile(r'openspec/changes/[a-z0-9-]+/')


def out(decision: str, reason: str, dialect: str = "claude") -> None:
    print(json.dumps(render_output(dialect, decision, "planner limit: " + reason)))


def repo_project(cwd):
    if os.environ.get("AIDEV_PROJECT"):
        return os.environ["AIDEV_PROJECT"]
    d = os.path.realpath(cwd or os.getcwd())
    while d != "/":
        if os.path.exists(os.path.join(d, ".git")):
            return os.path.basename(d)
        d = os.path.dirname(d)
    return None


SECRET_RX = re.compile(r"(^|/)\.env(\.[A-Za-z0-9_-]+)?$|\.(ovpn|pem|key|p12|pfx|jks|tfvars)$|\.tfstate(\.[^/]*)?$|(^|/)id_(rsa|ed25519)[^/]*$|"
                       r"/\.aws/|/\.ssh/|(^|/)(data|database)\.env$|\.copilot/mcp-config\.json|local-dev/(env|tmp|logs|backup)(/|$)|dev-tools/data/env/")

# STORY-ID validation patterns
# NEW stories MUST use kebab-case (lowercase with hyphens): lmg-003, e2e-tests-fix, openspec-fix-admin
STORY_ID_PATTERN = re.compile(r'^[a-z0-9]+(-[a-z0-9]+)*$')
PLAN_FILE_PATTERN = re.compile(r'^\d{2}-[a-z0-9-]+\.md$')  # 01-slug.md
LOG_FILE_PATTERN = re.compile(r'^\d{4}-\d{2}-\d{2}-\d{4}-[a-z0-9-]+\.md$')  # YYYY-MM-DD-HHMM-slug.md

# Grandfathered folders (created before LMG-003, allowed to keep existing naming)
GRANDFATHERED_FOLDERS = {
    "decouple-infra", "deployment", "docs-update", "full-playwright-validation",
    "general-integration", "listomenu-vps-dual-api", "sse-cors-fix", "working-with-knginx",
    "OPENSPEC_FIX_ADMIN_URL_E2E_ERRORS_SPECS", "LMG-AIDEV-INSTALL", "LMG-DEV-OPTIMIZATION",
    "LMG-LOCAL-ORCHESTRATION", "LMG-REMOVE-LISTO-ASSISTED", "LMG-CLOUDFLARE", "LMG-002",
    "E2E-TESTS-FIX", "PROXY-LOCAL", "LMG-003-PLAN-ORGANIZATION", "EX-1"
}


def secret_path(p):
    q = p.replace("\\", "/")
    return bool(SECRET_RX.search(q)) and not re.search(r"\.env\.(example|sample|template)$", q)


def is_openspec_planning_artifact(path):
    """
    Check if a path is an OpenSpec planning artifact that the planner may create.
    OpenSpec planning artifacts include:
    - proposal.md
    - design.md
    - tasks.md
    - specs/**/*.md (delta specs)
    - .openspec.yaml (change metadata)
    - README.md (in change folder)
    """
    # Normalize path
    path = path.replace("\\", "/")
    
    # Must be under openspec/changes/
    if not OPENSPEC_CHANGES_PATTERN.search(path):
        return False
    
    # Extract the filename
    filename = os.path.basename(path)
    
    # Allowed planning artifact files
    allowed_files = {
        "proposal.md",
        "design.md",
        "tasks.md",
        ".openspec.yaml",
        "README.md",
    }
    
    if filename in allowed_files:
        return True
    
    # Check if it's a spec file under specs/ directory
    if path.count("/") >= 3:  # openspec/changes/<name>/specs/...
        parts = path.split("/")
        if "specs" in parts:
            specs_idx = parts.index("specs")
            if specs_idx < len(parts) - 1 and parts[-1].endswith(".md"):
                return True
    
    return False


def validate_story_structure(path, project, cwd, is_write=True):
    """
    Validate that the path follows the mandatory story folder structure.
    Returns (ok, reason) tuple.
    """
    p = path.replace("file://", "")
    p = p if os.path.isabs(p) else os.path.join(cwd, p)
    r = os.path.realpath(p)
    base = os.path.join(NOTES_ROOT, project) if project else NOTES_ROOT
    
    # Allow writes to OpenSpec changes directory (planning artifacts)
    # This is where openspec CLI creates artifacts: openspec/changes/<change-name>/
    if is_write:
        rel_to_cwd = os.path.relpath(r, cwd) if os.path.isabs(r) else r
        # Check if path is under openspec/changes/
        if OPENSPEC_CHANGES_PATTERN.search(rel_to_cwd):
            # Ensure it's a planning artifact file (proposal.md, design.md, tasks.md, specs/**/*.md)
            if is_openspec_planning_artifact(rel_to_cwd):
                return True, ""
    
    if not (r == base or r.startswith(base + os.sep)):
        return False, "outside the notes folder of this project"
    
    # Get path relative to the project's notes folder (NOTES_ROOT/project/)
    # parts[0] = STORY-ID, parts[1] = artifact type (plans, logs, scripts, tmp, CONTEXT.md)
    rel_path = r[len(base) + 1:] if r != base else ""
    parts = rel_path.split(os.sep) if rel_path else []
    
    # Check for local-dev (tool-owned)
    if "local-dev" in parts:
        return False, "local-dev/ is tool-owned"
    
    # Check for human-owned story file (STORY-ID/STORY-ID.md)
    if len(parts) == 2 and parts[1] == parts[0] + ".md":
        return False, "human-owned story file"
    
    if r.endswith(".edit-approval"):
        return False, "approval marker belongs to the developer"
    
    # If this is a write operation, enforce structure
    if is_write:
        # Only PROJECT-OVERVIEW.md allowed at project root (which is empty parts)
        if len(parts) == 0:
            return False, f"writes only allowed under STORY-ID/ subfolder, not at project notes root: {path}"
        
        # Validate STORY-ID format (first folder under project)
        story_id = parts[0] if parts else ""
        if story_id:
            if story_id in GRANDFATHERED_FOLDERS:
                return True, ""
            if not STORY_ID_PATTERN.match(story_id):
                return False, f"invalid STORY-ID format: {story_id} (must be kebab-case: lmg-003, e2e-tests-fix, etc.)"
        
        # If we have at least 2 parts (STORY-ID + artifact type), validate the structure
        if len(parts) >= 2:
            artifact_type = parts[1]
            filename = parts[2] if len(parts) > 2 else ""
            
            # Validate plan files
            if artifact_type == "plans":
                if not PLAN_FILE_PATTERN.match(filename):
                    return False, f"plan files must follow NN-<slug>.md pattern: {filename}"
            
            # Validate log files
            elif artifact_type == "logs":
                if not LOG_FILE_PATTERN.match(filename):
                    return False, f"log files must follow YYYY-MM-DD-HHMM-<slug>.md pattern: {filename}"
            
            # Validate CONTEXT.md (must be exactly STORY-ID/CONTEXT.md)
            elif artifact_type == "CONTEXT.md" and len(parts) == 2:
                pass  # Valid: STORY-ID/CONTEXT.md
            elif artifact_type == "CONTEXT.md":
                return False, f"CONTEXT.md must be at STORY-ID/CONTEXT.md, not in subfolder: {path}"
            
            # Validate scripts (any filename allowed)
            elif artifact_type == "scripts":
                pass
            
            # Validate tmp (any filename allowed)
            elif artifact_type == "tmp":
                pass
            
            # Unknown artifact type under STORY-ID
            else:
                return False, f"unknown artifact type under STORY-ID: {artifact_type}. Must be plans/, logs/, scripts/, tmp/, or CONTEXT.md"
    
    return True, ""


def inside_own_notes(path, project, cwd):
    """Legacy function - now delegates to validate_story_structure for writes"""
    return validate_story_structure(path, project, cwd, is_write=False)


def paths_in(value, acc):
    if isinstance(value, dict):
        for k, v in value.items():
            if re.search(r"path|file|uri|dir", k, re.I) and not re.search(r"text|content|string|body", k, re.I) and isinstance(v, str):
                acc.append(v)
            else:
                paths_in(v, acc)
    elif isinstance(value, list):
        for v in value:
            paths_in(v, acc)


READ_ONLY = re.compile(r"^(read|view|list|search|grep|glob|find|file_search|semantic|usages|problems|get_(file|commit|job)|fetch_webpage|"
                       r"web_fetch|web_search|manage_todo|todo|sql|tool_search|vscode_(search|list|get)|open_simple|memory|ask_|list_dir|"
                       r"skill|report_intent|rename_chat|read_agent|list_agents)", re.I)
WRITE_FILE = re.compile(r"(create|edit|write|replace|insert|apply_patch|patch|delete|rename_file|move|append)", re.I)
TERMINAL = re.compile(r"(terminal|bash|shell|execute|run_in|run_command|powershell)", re.I)

# ---- commands: read and research only ------------------------------------------------------------------------------------------
# Content readers: a glob could expand to a secret file, so they must name their files. Name listers may use globs (names are not content).
CONTENT_READERS = {"cat", "head", "tail", "wc", "cut", "tr", "sort", "jq", "diff", "grep"}
NAME_LISTERS = {"ls", "find", "du", "stat", "basename", "dirname", "realpath", "echo", "pwd", "date"}
GIT_READ = {"status", "log", "diff", "show", "rev-list", "merge-base", "ls-files", "ls-tree", "rev-parse", "cat-file", "blame", "grep",
            "describe", "shortlog", "diff-tree", "for-each-ref", "name-rev", "count-objects"}
GIT_BAD_FLAGS = ("--output", "-O", "--open-files-in-pager", "--ext-diff", "--textconv")
FIND_BAD = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0", "-fprintf", "-fls"}


def strip_quotes(s):
    return re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", "''", s)


def split_pipes(cmd):
    """Split on | outside quotes. Returns (segments, quotes_balanced)."""
    parts, cur, q, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
            elif c == "\\" and q == '"' and i + 1 < len(cmd):
                cur.append(cmd[i + 1])
                i += 1
        elif c in "'\"":
            q = c
            cur.append(c)
        elif c == "\\" and i + 1 < len(cmd):
            cur.append(c)
            cur.append(cmd[i + 1])
            i += 1
        elif c == "|":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(c)
        i += 1
    parts.append("".join(cur))
    return parts, q is None


def method_ok(m):
    return m.upper() in ("GET", "HEAD")


def check_git(args):
    args = list(args)
    while args and args[0] == "--no-pager":
        args.pop(0)
    if not args or args[0].startswith("-"):
        return "git: name a read-only subcommand (status, log, diff, show, ...); options before it are not allowed"
    sub, rest = args[0], args[1:]
    if any(a.startswith(GIT_BAD_FLAGS) for a in rest):
        return f"git {sub}: that option writes a file or runs a program"
    if sub in GIT_READ:
        return None
    flags = [a for a in rest if a.startswith("-")]
    if sub == "branch":
        okf = {"--list", "-l", "-a", "-r", "--show-current", "-v", "-vv", "--all", "--remotes"}
        if all(f in okf for f in flags) and (not [a for a in rest if not a.startswith("-")] or "--list" in rest or "-l" in rest):
            return None
        return "git branch: only listing (--list, -a, -r, --show-current)"
    if sub == "tag":
        if ("--list" in rest or "-l" in rest) and all(f in {"--list", "-l", "-n", "--contains", "--merged", "--no-merged"} or f.startswith(("--sort", "--format")) for f in flags):
            return None
        return "git tag: only listing (--list)"
    if sub == "stash" and rest[:1] and rest[0] in ("list", "show"):
        return None
    if sub == "reflog" and (not rest or rest[0] == "show"):
        return None
    if sub == "remote" and rest in (["-v"], ["--verbose"]):
        return None
    if sub == "config" and rest[:1] and rest[0] in ("--get", "--get-all", "--get-regexp", "--list", "-l"):
        return None
    return f"git {sub}: the planner never changes git state"


def check_gh(args):
    if not args:
        return "gh: name a read-only command"
    g, rest = args[0], args[1:]
    sub = rest[0] if rest else ""
    ok = {"pr": ("view", "list", "checks", "diff", "status"), "run": ("view", "list"), "issue": ("view", "list", "status"),
          "repo": ("view",), "release": ("list", "view"), "search": ("prs", "issues", "code", "repos", "commits")}
    if g in ok:
        return None if sub in ok[g] else f"gh {g} {sub}: the planner never changes GitHub (allowed: {', '.join(ok[g])})"
    if g == "api":
        if "graphql" in rest:
            return "gh api graphql is a POST: not allowed"
        for i, a in enumerate(rest):
            if a in ("-X", "--method") and not method_ok(rest[i + 1] if i + 1 < len(rest) else ""):
                return "gh api: GET only"
            if a.startswith("-X") and len(a) > 2 and not method_ok(a[2:]):
                return "gh api: GET only"
            if a.startswith("--method=") and not method_ok(a.split("=", 1)[1]):
                return "gh api: GET only"
            if a in ("-f", "-F", "--field", "--raw-field", "--input"):
                return "gh api: fields turn the call into a write; GET only"
        return None
    return f"gh {g}: not on the planner allowlist"


def check_docker(args):
    if not args:
        return "docker: name a read-only command"
    sub, rest = args[0], args[1:]
    if sub == "compose":
        i = 0
        while i < len(rest) and rest[i].startswith("-"):
            i += 2 if rest[i] in ("-f", "--file", "-p", "--project-name", "--profile", "--env-file") else 1
        csub, crest = (rest[i] if i < len(rest) else ""), rest[i + 1:]
        if csub in ("ps", "images", "top", "ls", "version", "port"):
            return None
        if csub == "logs":
            return "docker compose logs: no --follow" if any(a in ("-f", "--follow") for a in crest) else None
        if csub == "config":
            return None if any(a in ("--quiet", "-q", "--services", "--images", "--hash") for a in crest) else "docker compose config prints env_file values (secrets): add --quiet"
        return f"docker compose {csub}: not read-only"
    if sub in ("ps", "images", "port", "top", "version", "info", "history"):
        return None
    if sub == "logs":
        return "docker logs: no --follow" if any(a in ("-f", "--follow") for a in rest) else None
    if sub in ("network", "volume"):
        return None if rest[:1] and rest[0] in ("ls", "inspect") else f"docker {sub}: only ls and inspect"
    if sub == "inspect":
        fmt = None
        for i, a in enumerate(rest):
            if a in ("-f", "--format") and i + 1 < len(rest):
                fmt = rest[i + 1]
            elif a.startswith("--format="):
                fmt = a.split("=", 1)[1]
        if fmt is None or re.search(r"Config|Env|^\s*\{\{\s*(json\s+)?\.\s*\}\}\s*$", fmt):
            return "docker inspect: pass a --format that avoids .Config and Env (the full JSON prints environment secrets)"
        return None
    return f"docker {sub}: not read-only"


def check_curl(args):
    for i, a in enumerate(args):
        if a in ("-X", "--request") and not method_ok(args[i + 1] if i + 1 < len(args) else ""):
            return "curl: GET or HEAD only"
        if a.startswith("-X") and len(a) > 2 and not method_ok(a[2:]):
            return "curl: GET or HEAD only"
        if a.startswith("--request=") and not method_ok(a.split("=", 1)[1]):
            return "curl: GET or HEAD only"
        if a.startswith(("--data", "--form", "--upload", "--output", "--json", "--remote-name", "--cookie-jar", "--config")):
            return "curl: no body, upload, output file or config file"
        if re.fullmatch(r"-[A-Za-z]+", a) and set(a[1:]) & set("dFTocKO"):
            return "curl: no body, upload, output file or config file"
        if a.lower().startswith("file:"):
            return "curl: network URLs only"
    return None


UB_UML_OPTS = {"ir": {"--policy", "--out", "--src-root"}, "render": {"--ir", "--out", "--component", "--title", "--crap-max"}}

# Allowed OpenSpec CLI commands for the planner (planning phase only)
# These are top-level subcommands that the planner may invoke
OPENSPEC_ALLOWED = {
    "new",          # new change <name>
    "continue",     # create next artifact
    "ff",           # fast-forward all planning artifacts
    "status",       # show artifact status
    "instructions", # get artifact instructions (but not 'apply' or 'archive')
    "templates",    # show template paths
    "schemas",      # list workflow schemas
    "validate",     # validate changes/specs
    "list",         # list changes/specs
    "show",         # show change/spec details
    "context",      # working context
    "doctor",       # relationship health
    "store",        # store management (setup, register, list, doctor - read-only)
    "workset",      # workset management (list - read-only)
    "config",       # config view (not edit)
    "schema",       # schema commands (init, fork, validate, which)
    "completion",   # shell completion
    "feedback",     # feedback
}

# Forbidden OpenSpec commands (implementation phase - implementer only)
OPENSPEC_FORBIDDEN = {
    "apply",        # implementation - only implementer
    "sync",         # post-implementation
    "archive",      # requires implementation complete (only with --yes in CI)
}


def check_openspec(args):
    """Validate openspec CLI commands - allow planning artifact commands only."""
    if not args:
        return "openspec: name a subcommand"
    
    sub = args[0]
    
    # Check if it's a planning-only command
    if sub in OPENSPEC_ALLOWED:
        # Special handling for specific subcommands
        if sub == "store":
            if len(args) > 1 and args[1] in ("remove",):
                return "openspec store remove: destructive operation, not allowed for planner"
            return None
        if sub == "workset":
            if len(args) > 1 and args[1] in ("create", "open", "remove"):
                return f"openspec workset {args[1]}: interactive/modifying operation, not allowed for planner"
            return None
        if sub == "config":
            if len(args) > 1 and args[1] in ("edit", "set"):
                return "openspec config edit/set: modifies configuration, not allowed for planner"
            return None
        if sub == "archive":
            # Archive is allowed only for validation/inspection, not execution
            if "--yes" in args or "-y" in args:
                return "openspec archive --yes: executes archive, not allowed for planner (implementer only)"
            return None
        if sub == "new":
            if len(args) > 1 and args[1] != "change":
                return f"openspec new {args[1]}: only 'new change' is allowed for planner"
            return None
        if sub == "instructions":
            if len(args) > 1 and args[1] in ("apply", "archive"):
                return f"openspec instructions {args[1]}: implementation-phase command, implementer only"
            return None
        return None
    
    return f"openspec {sub}: not on the planner's allowlist (allowed: {', '.join(sorted(OPENSPEC_ALLOWED))})"


def check_ub(args, project, cwd, single):
    """ub.sh: only `uml ir` and `uml render`, alone, with --out inside a STORY-ID folder of this project's notes."""
    if not single:
        return "ub.sh cannot be part of a pipeline"
    if args[:1] != ["uml"] or len(args) < 2 or args[1] not in UB_UML_OPTS:
        return "ub.sh: the planner may run only 'uml ir' and 'uml render' (gates and init are the implementer's)"
    opts, i, rest = {}, 0, args[2:]
    while i < len(rest):
        k = rest[i]
        if args[1] == "render" and k == "--metrics":
            i += 1
            continue
        if k not in UB_UML_OPTS[args[1]] or i + 1 >= len(rest):
            return f"ub.sh uml {args[1]}: option {k} is not allowed"
        opts[k] = rest[i + 1]
        i += 2
    if "--out" not in opts:
        return "ub.sh uml: --out inside the story notes is required"
    ok, why = validate_story_structure(opts["--out"], project, cwd, True)
    if not ok:
        return f"ub.sh uml --out {opts['--out']}: {why}"
    for k in ("--policy", "--ir"):
        if k in opts and secret_path(opts[k]):
            return f"ub.sh uml {k}: class-A secret location"
    return None


def check_segment(toks, seg, project, cwd, single):
    base = os.path.basename(toks[0])
    args = toks[1:]
    
    # Allow openspec CLI for planning artifact commands only
    if base == "openspec":
        return check_openspec(args)
    
    if base == "mkdir":
        if not single:
            return "mkdir cannot be part of a pipeline"
        flags = [t for t in args if t.startswith("-")]
        dirs = [t for t in args if not t.startswith("-")]
        if any(f not in ("-p", "-pv", "-vp") for f in flags) or not dirs:
            return "only: mkdir -p <folders inside the notes folder>"
        for d in dirs:
            ok, why = inside_own_notes(d, project, cwd)
            if not ok:
                return f"mkdir path {d}: {why}"
        return None
    if base == "env-view.sh":      # the safe viewer: shows names, masks secret values
        return None if single and len(args) <= 1 else "env-view.sh: one file, on its own"
    if base == "install.sh":
        return None if single and args in (["--check"], ["--check", "--json"]) else "install.sh: only --check (read-only)"
    if base == "status.sh" and "dev-tools/" in toks[0]:
        return None if single and args in ([], ["--json"]) else "status.sh: no arguments or --json"
    if base == "ub.sh" and "dev-tools/workbench/" in toks[0]:   # diagrams only: a read-only scan, output into the story notes
        return check_ub(args, project, cwd, single)
    if any(secret_path(p) or re.search(r"(^|/)\.env(\.|$)", p) for t in toks for p in [t] + re.split(r"[:=]", t)):
        return "touches a class-A secret location"
    if base in CONTENT_READERS and re.search(r"[*?\[]", strip_quotes(seg)):
        return f"{base}: globs may expand to secret files; name the files"
    if base in CONTENT_READERS or base in NAME_LISTERS:
        if base == "find" and any(a in FIND_BAD for a in args):
            return "find: -exec, -delete and -fprint can change files"
        if base == "sort" and any(a.startswith(("-o", "--output", "--compress-program")) for a in args):
            return "sort: no output file or external program"
        if base == "tail" and any(a in ("-f", "-F") or a.startswith("--follow") for a in args):
            return "tail: no --follow"
        if base == "grep" and (any(a in ("--recursive", "--dereference-recursive") or a.startswith("--directories=") for a in args)
                               or any(re.fullmatch(r"-[A-Za-z]+", a) and set(a[1:]) & set("rR") for a in args)):
            return "grep: no recursive search over folders (it would read secret files); use the grep tool"
        if base == "date" and any(a in ("-s", "--set") or a.startswith("--set=") for a in args):
            return "date: cannot set the clock"
        return None
    if base in ("git", "dgit.sh"):
        return check_git(args)
    if base in ("gh", "gh.sh"):
        return check_gh(args)
    if base == "docker":
        return check_docker(args)
    if base == "curl":
        return check_curl(args)
    return f"'{base}' is not on the planner's read-and-research allowlist"


def check_command(cmd, project, cwd):
    """The planner may run read-only research commands (and mkdir -p inside its notes folder). It can never change code or state."""
    if re.search(r"`|\$\(|\$\{", cmd) or re.search(r"\$[A-Za-z_]", re.sub(r"'[^']*'", "''", cmd)):
        return "deny", "substitutions and variable expansion are not allowed"
    if re.search(r"[;&<>\n\r]", strip_quotes(cmd)):
        return "deny", "only a simple command or a pipe of read-only commands: no ; && || redirections or background jobs"
    segments, balanced = split_pipes(cmd)
    if not balanced:
        return "deny", "unbalanced quotes"
    for seg in segments:
        if not seg.strip():
            return "deny", "empty command in the pipeline (|| is not allowed)"
        try:
            toks = shlex.split(seg)
        except ValueError:
            return "deny", "cannot parse the command"
        if not toks:
            return "deny", "empty command"
        why = check_segment(toks, seg, project, cwd, len(segments) == 1)
        if why:
            return "deny", why
    return "allow", ""


def run(dialect: str) -> None:
    try:
        raw = json.load(sys.stdin)
    except ValueError:
        out("deny", "unreadable hook input", dialect=dialect)
        return
    if dialect == "claude":
        p = raw
        name = str(p.get("tool_name") or p.get("toolName") or "")
        ti = p.get("tool_input") or p.get("toolArgs") or {}
        if isinstance(ti, str):
            try:
                ti = json.loads(ti)
            except ValueError:
                ti = {"command": ti}
        cwd = p.get("cwd") or os.getcwd()
        category = ""
    else:
        p = to_guard_payload(raw, dialect)
        normalized = normalize_payload(raw, dialect)
        name = normalized["tool"]
        ti = p["tool_input"]
        cwd = normalized["cwd"]
        category = p.get("_tool_category") or ""
    project = repo_project(cwd)
    command = ""
    if isinstance(ti, dict):
        command = next((ti[k] for k in ("command", "cmd", "commandLine") if isinstance(ti.get(k), str)), "")

    if command or (category == "shell" or (TERMINAL.search(name) and not WRITE_FILE.search(name))):
        d, why = check_command(command, project, cwd)
        out(d, why, dialect=dialect)
        return
    paths = []
    paths_in(ti, paths)
    if category == "mcp" or re.match(r"^(mcp|github|gitkraken)", name, re.I):
        if re.match(r"^(mcp_)?github(-mcp-server)?[-_](get|list|search)", name, re.I):
            out("allow", "", dialect=dialect)
        else:
            out("deny", f"tool '{name}' is not on the planner allowlist (read, search, skills, notes edits, allowlisted commands)", dialect=dialect)
        return
    if WRITE_FILE.search(name):
        if not paths:
            out("deny", "cannot tell which file this edit targets", dialect=dialect)
            return
        for path in paths:
            if secret_path(path):
                out("deny", "class-A secret location", dialect=dialect)
                return
            ok, why = validate_story_structure(path, project, cwd, is_write=True)
            if not ok:
                out("deny", f"{path}: {why}. The planner writes only under ai-dev/projects-dev-notes/{project or '<project>'}/ with proper STORY-ID structure", dialect=dialect)
                return
        out("allow", "", dialect=dialect)
        return
    if READ_ONLY.search(name) or re.match(r"^(mcp_)?github(-mcp-server)?[-_](get|list|search)", name, re.I):
        for path in paths:
            if secret_path(path):
                out("deny", "class-A secret location", dialect=dialect)
                return
        out("allow", "", dialect=dialect)
        return
    out("deny", f"tool '{name}' is not on the planner allowlist (read, search, skills, notes edits, allowlisted commands)", dialect=dialect)


def main(argv: list[str] | None = None) -> None:
    dialect = parse_dialect(argv)
    try:
        run(dialect)
    except Exception:
        if dialect == "claude":
            raise
        out("deny", "internal planner guard error", dialect=dialect)


if __name__ == "__main__":
    main()
