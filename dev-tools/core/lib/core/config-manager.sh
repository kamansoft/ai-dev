#!/usr/bin/env bash
# Config Manager - Unified configuration path management (project-scoped only)

source "$AIDEV_HOME/dev-tools/core/lib/utils/logger.sh"

# Get Copilot project paths
get_copilot_paths() {
    local repo_root="${1:-$(pwd)}"
    
    cat <<EOF
skills:$repo_root/.github/skills
skills:$repo_root/.vscode/skills
agents:$repo_root/.github/agents
agents:$repo_root/.vscode/agents
instructions:$repo_root/.github/instructions
instructions:$repo_root/.vscode/instructions
mcp:$repo_root/.vscode/mcp.json
settings:$repo_root/.vscode/settings.json
extensions:$repo_root/.vscode/extensions
EOF
}

# Get Kilo Code project paths
get_kilocode_paths() {
    local repo_root="${1:-$(pwd)}"
    
    cat <<EOF
config:$repo_root/kilo.jsonc
config:$repo_root/.kilo/kilo.jsonc
skills:$repo_root/.kilo/skills
EOF
}

# Get Antigravity project paths
get_antigravity_paths() {
    local repo_root="${1:-$(pwd)}"
    
    cat <<EOF
mcp:$repo_root/.agents/mcp_config.json
agents:$repo_root/.agents/agents
skills:$repo_root/.agents/skills
plugins:$repo_root/plugins
hooks:$repo_root/.agents/hooks.json
rules:$repo_root/.agents/rules
EOF
}

# Get Cursor project paths
get_cursor_paths() {
    local repo_root="${1:-$(pwd)}"
    
    cat <<EOF
skills:$repo_root/.cursor/skills
skills:$repo_root/.claude/skills
skills:$repo_root/.codex/skills
agents:$repo_root/.cursor/agents
mcp:$repo_root/.cursor/mcp.json
permissions:$repo_root/.cursor/permissions.json
hooks:$repo_root/.cursor/hooks.json
sandbox:$repo_root/.cursor/sandbox.json
rules:$repo_root/.cursor/rules
EOF
}

# Unified path resolver - only project scope
resolve_paths() {
    local platform="$1"
    local repo_root="${2:-$(pwd)}"
    
    case "$platform" in
        copilot) get_copilot_paths "$repo_root" ;;
        kilocode) get_kilocode_paths "$repo_root" ;;
        antigravity) get_antigravity_paths "$repo_root" ;;
        cursor) get_cursor_paths "$repo_root" ;;
        *) log_error "Unknown platform: $platform"; return 1 ;;
    esac
}

# Get all paths for all platforms
resolve_all_paths() {
    local repo_root="${1:-$(pwd)}"
    
    for platform in copilot kilocode antigravity cursor; do
        echo "=== $platform ==="
        resolve_paths "$platform" "$repo_root"
        echo ""
    done
}

# Create directory structure for platform
create_platform_dirs() {
    local platform="$1"
    local repo_root="${2:-$(pwd)}"
    
    resolve_paths "$platform" "$repo_root" | while IFS=':' read -r type path; do
        if [[ "$path" != *.json && "$path" != *.yaml && "$path" != *.yml ]]; then
            mkdir -p "$path"
        else
            mkdir -p "$(dirname "$path")"
        fi
    done
}

# Get skill target directory for platform
get_skill_target_dir() {
    local platform="$1"
    local repo_root="${2:-$(pwd)}"
    local skill_name="$3"
    
    case "$platform" in
        copilot)
            echo "$repo_root/.github/skills/$skill_name"
            ;;
        kilocode)
            echo "$repo_root/.kilo/skills/$skill_name"
            ;;
        antigravity)
            echo "$repo_root/.agents/skills/$skill_name"
            ;;
        cursor)
            echo "$repo_root/.cursor/skills/$skill_name"
            ;;
        *)
            log_error "Unknown platform: $platform"
            return 1
            ;;
    esac
}

# Get agent target directory for platform
get_agent_target_dir() {
    local platform="$1"
    local repo_root="${2:-$(pwd)}"
    
    case "$platform" in
        copilot)
            echo "$repo_root/.github/agents"
            ;;
        kilocode)
            # Kilo uses kilo.jsonc, not separate agent files
            echo "$repo_root"
            ;;
        antigravity)
            echo "$repo_root/.agents/agents"
            ;;
        cursor)
            echo "$repo_root/.cursor/agents"
            ;;
        *)
            log_error "Unknown platform: $platform"
            return 1
            ;;
    esac
}

# Get MCP config file for platform
get_mcp_config_file() {
    local platform="$1"
    local repo_root="${2:-$(pwd)}"
    
    case "$platform" in
        copilot)
            echo "$repo_root/.vscode/mcp.json"
            ;;
        kilocode)
            echo "$repo_root/.vscode/mcp.json"
            ;;
        antigravity)
            echo "$repo_root/.agents/mcp_config.json"
            ;;
        cursor)
            echo "$repo_root/.cursor/mcp.json"
            ;;
        *)
            log_error "Unknown platform: $platform"
            return 1
            ;;
    esac
}