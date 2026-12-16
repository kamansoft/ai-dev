#!/usr/bin/env bash
# Platform Detector - Detect installed AI platforms

source "$AIDEV_HOME/dev-tools/core/lib/utils/logger.sh"

# Detect GitHub Copilot (VS Code ecosystem)
detect_copilot() {
    local found=0
    
    # Check VS Code
    if command -v code >/dev/null 2>&1; then
        if code --list-extensions 2>/dev/null | grep -qi "github.copilot"; then
            echo "copilot:vscode"
            found=1
        fi
    fi
    
    # Check VS Code Insiders
    if command -v code-insiders >/dev/null 2>&1; then
        if code-insiders --list-extensions 2>/dev/null | grep -qi "github.copilot"; then
            echo "copilot:vscode-insiders"
            found=1
        fi
    fi
    
    # Check GitHub Codespaces
    if [[ -n "${CODESPACES:-}" ]] || [[ -d ~/.vscode-server ]]; then
        echo "copilot:codespaces"
        found=1
    fi
    
    # Check Copilot CLI
    if command -v gh >/dev/null 2>&1 && gh extension list 2>/dev/null | grep -qi "copilot"; then
        echo "copilot:cli"
        found=1
    fi
    
    return $((found == 0 ? 1 : 0))
}

# Detect Kilo Code
detect_kilocode() {
    # Check VS Code extension
    if command -v code >/dev/null 2>&1; then
        if code --list-extensions 2>/dev/null | grep -qi "kilocode.kilo-code"; then
            echo "kilocode:vscode"
            return 0
        fi
    fi
    
    # Check config file (Linux)
    if [[ -f ~/.config/kilo/kilo.jsonc ]]; then
        echo "kilocode:config"
        return 0
    fi
    
    # Check config file (macOS)
    if [[ -f ~/Library/Application\ Support/Code/User/globalStorage/kilocode.kilo-code/settings/custom_modes.yaml ]]; then
        echo "kilocode:config-mac"
        return 0
    fi
    
    # Check config file (Windows)
    if [[ -f "$APPDATA/Code/User/globalStorage/kilocode.kilo-code/settings/custom_modes.yaml" ]]; then
        echo "kilocode:config-win"
        return 0
    fi
    
    return 1
}

# Detect Antigravity
detect_antigravity() {
    # Check CLI
    if command -v agy >/dev/null 2>&1; then
        echo "antigravity:cli"
        return 0
    fi
    
    # Check config directory
    if [[ -d ~/.gemini/config ]] || [[ -d ~/.config/antigravity ]]; then
        echo "antigravity:config"
        return 0
    fi
    
    return 1
}

# Detect Cursor
detect_cursor() {
    # Check CLI
    if command -v cursor >/dev/null 2>&1; then
        echo "cursor:cli"
        return 0
    fi
    
    # Check config directory
    if [[ -d ~/.cursor ]] || [[ -d ~/.config/Cursor ]]; then
        echo "cursor:config"
        return 0
    fi
    
    return 1
}

# Main detection function - returns list of detected platforms
detect_all_platforms() {
    local platforms=()
    
    if detect_copilot >/dev/null; then
        platforms+=("copilot")
    fi
    if detect_kilocode >/dev/null; then
        platforms+=("kilocode")
    fi
    if detect_antigravity >/dev/null; then
        platforms+=("antigravity")
    fi
    if detect_cursor >/dev/null; then
        platforms+=("cursor")
    fi
    
    printf '%s\n' "${platforms[@]}"
}

# Get detailed detection info
detect_all_platforms_detailed() {
    local results=()
    
    local copilot_detail=$(detect_copilot)
    if [[ -n "$copilot_detail" ]]; then
        results+=("copilot:$copilot_detail")
    fi
    
    local kilocode_detail=$(detect_kilocode)
    if [[ -n "$kilocode_detail" ]]; then
        results+=("kilocode:$kilocode_detail")
    fi
    
    local antigravity_detail=$(detect_antigravity)
    if [[ -n "$antigravity_detail" ]]; then
        results+=("antigravity:$antigravity_detail")
    fi
    
    local cursor_detail=$(detect_cursor)
    if [[ -n "$cursor_detail" ]]; then
        results+=("cursor:$cursor_detail")
    fi
    
    printf '%s\n' "${results[@]}"
}