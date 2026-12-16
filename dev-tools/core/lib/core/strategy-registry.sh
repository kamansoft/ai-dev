#!/usr/bin/env bash
# Strategy Registry - Strategy pattern registry for platform installers

source "$AIDEV_HOME/dev-tools/core/lib/utils/logger.sh"

declare -A STRATEGIES
declare -A STRATEGY_LOADED

# Required functions each strategy must implement
readonly REQUIRED_STRATEGY_FUNCS=(
    "detect_platform"
    "get_config_paths"
    "install_skills"
    "install_agents"
    "install_mcp_servers"
    "install_hooks"
    "install_rules"
    "configure_permissions"
    "verify_installation"
    "uninstall"
)

# Register a strategy
register_strategy() {
    local platform="$1"
    local script_path="$2"
    
    STRATEGIES["$platform"]="$script_path"
    log_debug "Registered strategy for $platform: $script_path"
}

# Load strategy and verify interface
load_strategy() {
    local platform="$1"
    
    # Check if already loaded
    if [[ "${STRATEGY_LOADED[$platform]:-false}" == "true" ]]; then
        return 0
    fi
    
    local script_path="${STRATEGIES[$platform]}"
    
    if [[ -z "$script_path" ]]; then
        log_error "No strategy registered for platform: $platform"
        return 1
    fi
    
    if [[ ! -f "$script_path" ]]; then
        log_error "Strategy script not found: $script_path"
        return 1
    fi
    
    source "$script_path"
    
    # Verify required functions exist
    for func in "${REQUIRED_STRATEGY_FUNCS[@]}"; do
        if ! declare -f "$func" >/dev/null; then
            log_error "Strategy $platform missing required function: $func"
            return 1
        fi
    done
    
    STRATEGY_LOADED["$platform"]="true"
    log_debug "Strategy $platform loaded and verified"
    return 0
}

# Execute strategy function
execute_strategy_func() {
    local platform="$1"
    local func="$2"
    shift 2
    
    if ! load_strategy "$platform"; then
        return 1
    fi
    
    if ! declare -f "$func" >/dev/null; then
        log_error "Function $func not found in strategy $platform"
        return 1
    fi
    
    "$func" "$@"
}

# Execute full installation for a platform
execute_strategy_install() {
    local platform="$1"
    local scope="$2"
    local components="$3"
    local repo_root="${4:-$(pwd)}"
    local options="${5:-}"
    
    log_info "Executing $platform strategy (scope: $scope, components: $components)"
    
    if ! load_strategy "$platform"; then
        return 1
    fi
    
    # Execute component installations
    local IFS=','
    for component in $components; do
        case "$component" in
            skills)
                execute_strategy_func "$platform" "install_skills" "$scope" "$repo_root" "$options" ;;
            agents)
                execute_strategy_func "$platform" "install_agents" "$scope" "$repo_root" "$options" ;;
            mcp)
                execute_strategy_func "$platform" "install_mcp_servers" "$scope" "$repo_root" "$options" ;;
            hooks)
                execute_strategy_func "$platform" "install_hooks" "$scope" "$repo_root" "$options" ;;
            rules)
                execute_strategy_func "$platform" "install_rules" "$scope" "$repo_root" "$options" ;;
            docker)
                # Docker is handled separately
                ;;
            *)
                log_warn "Unknown component: $component"
                ;;
        esac
    done
    
    # Configure permissions
    execute_strategy_func "$platform" "configure_permissions" "$scope" "$repo_root" "$options"
    
    # Verify
    execute_strategy_func "$platform" "verify_installation" "$scope" "$repo_root" "$options"
}

# Execute uninstall for a platform
execute_strategy_uninstall() {
    local platform="$1"
    local scope="$2"
    local repo_root="${3:-$(pwd)}"
    local options="${4:-}"
    
    log_info "Uninstalling $platform (scope: $scope)"
    
    if ! load_strategy "$platform"; then
        return 1
    fi
    
    execute_strategy_func "$platform" "uninstall" "$scope" "$repo_root" "$options"
}

# Execute verify for a platform
execute_strategy_verify() {
    local platform="$1"
    local scope="$2"
    local repo_root="${3:-$(pwd)}"
    local options="${4:-}"
    
    if ! load_strategy "$platform"; then
        return 1
    fi
    
    execute_strategy_func "$platform" "verify_installation" "$scope" "$repo_root" "$options"
}

# Initialize registry with built-in strategies
init_strategy_registry() {
    local lib_dir="$AIDEV_HOME/dev-tools/core/lib/strategies"
    
    register_strategy "copilot" "$lib_dir/copilot-strategy.sh"
    register_strategy "kilocode" "$lib_dir/kilocode-strategy.sh"
    register_strategy "antigravity" "$lib_dir/antigravity-strategy.sh"
    register_strategy "cursor" "$lib_dir/cursor-strategy.sh"
    register_strategy "cloudcode" "$lib_dir/cloudcode-strategy.sh"
}

# List registered strategies
list_strategies() {
    for platform in "${!STRATEGIES[@]}"; do
        echo "$platform: ${STRATEGIES[$platform]}"
    done
}