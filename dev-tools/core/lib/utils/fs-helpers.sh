#!/usr/bin/env bash
# Filesystem Helpers

source "$AIDEV_HOME/dev-tools/core/lib/utils/logger.sh"

# Ensure directory exists
ensure_dir() {
    local dir="$1"
    mkdir -p "$dir"
}

# Safe copy with backup
safe_copy() {
    local src="$1"
    local dest="$2"
    
    if [[ -e "$dest" ]] && ! cmp -s "$src" "$dest" 2>/dev/null; then
        local backup="${dest}.bak.$(date +%Y%m%d-%H%M%S)"
        cp "$dest" "$backup"
        log_debug "Backed up existing $dest to $backup"
    fi
    
    cp "$src" "$dest"
}

# Safe copy directory
safe_copy_dir() {
    local src="$1"
    local dest="$2"
    
    if [[ -d "$dest" ]]; then
        # Backup any files that differ
        find "$src" -type f | while read -r file; do
            local rel="${file#$src/}"
            local dest_file="$dest/$rel"
            if [[ -f "$dest_file" ]] && ! cmp -s "$file" "$dest_file"; then
                local backup="${dest_file}.bak.$(date +%Y%m%d-%H%M%S)"
                cp "$dest_file" "$backup"
                log_debug "Backed up $dest_file to $backup"
            fi
        done
    fi
    
    rsync -a "$src/" "$dest/"
}

# Check if path is within repo
is_within_repo() {
    local path="$1"
    local repo_root="${2:-$(pwd)}"
    
    local abs_path=$(realpath "$path" 2>/dev/null)
    local abs_repo=$(realpath "$repo_root" 2>/dev/null)
    
    [[ "$abs_path" == "$abs_repo"* ]]
}

# Find file up the directory tree
find_up() {
    local name="$1"
    local start="${2:-$(pwd)}"
    local current="$start"
    
    while [[ "$current" != "/" ]]; do
        if [[ -e "$current/$name" ]]; then
            echo "$current/$name"
            return 0
        fi
        current=$(dirname "$current")
    done
    
    return 1
}

# Get relative path
rel_path() {
    local from="$1"
    local to="$2"
    python3 -c "import os.path; print(os.path.relpath('$to', '$from'))" 2>/dev/null || echo "$to"
}

# Atomic write (write to temp then move)
atomic_write() {
    local file="$1"
    local content="$2"
    local tmp="${file}.tmp.$$"
    
    echo "$content" > "$tmp"
    mv "$tmp" "$file"
}

# Read file safely
read_file() {
    local file="$1"
    if [[ -f "$file" ]]; then
        cat "$file"
    else
        return 1
    fi
}