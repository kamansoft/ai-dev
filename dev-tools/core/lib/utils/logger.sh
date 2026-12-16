#!/usr/bin/env bash
# Logger Utility - Structured logging with levels

# Log levels: debug=0, info=1, warn=2, error=3
LOG_LEVELS=("debug" "info" "warn" "error")
LOG_LEVEL_NUM=0

# Set log level
set_log_level() {
    local level="$1"
    for i in "${!LOG_LEVELS[@]}"; do
        if [[ "${LOG_LEVELS[$i]}" == "$level" ]]; then
            LOG_LEVEL_NUM=$i
            return
        fi
    done
    LOG_LEVEL_NUM=1  # default info
}

# Initialize from environment
[[ -n "${LOG_LEVEL:-}" ]] && set_log_level "$LOG_LEVEL" || set_log_level "info"

# Color codes
readonly LOG_RED='\033[0;31m'
readonly LOG_GREEN='\033[0;32m'
readonly LOG_YELLOW='\033[1;33m'
readonly LOG_BLUE='\033[0;34m'
readonly LOG_MAGENTA='\033[0;35m'
readonly LOG_CYAN='\033[0;36m'
readonly LOG_BOLD='\033[1m'
readonly LOG_RESET='\033[0m'

# Internal log function
_log() {
    local level_num="$1"
    local color="$2"
    local prefix="$3"
    shift 3
    local message="$*"
    
    if [[ $level_num -ge $LOG_LEVEL_NUM ]]; then
        echo -e "${color}${prefix}${LOG_RESET} $message" >&2
    fi
}

# Public log functions
log_debug() { _log 0 "$LOG_CYAN" "[DEBUG]" "$*"; }
log_info()  { _log 1 "$LOG_GREEN" "[INFO]" "$*"; }
log_warn()  { _log 2 "$LOG_YELLOW" "[WARN]" "$*"; }
log_error() { _log 3 "$LOG_RED" "[ERROR]" "$*"; }

# Success/error helpers
log_success() { echo -e "${LOG_GREEN}✓${LOG_RESET} $*" >&2; }
log_fail() { echo -e "${LOG_RED}✗${LOG_RESET} $*" >&2; }

# Key-value display
show_kv() {
    local key="$1"
    local value="$2"
    printf "  ${LOG_BOLD}%-30s${LOG_RESET} %s\n" "$key:" "$value"
}