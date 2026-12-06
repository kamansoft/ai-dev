#!/usr/bin/env bash
# validate-notes-structure.sh: Validates that project notes follow the mandatory structure
# Usage: ./validate-notes-structure.sh [project-name]
# Exits with 0 if valid, 1 if violations found

set -euo pipefail

PROJECT_NAME="${1:-listomenu-api}"
TOOLKIT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
NOTES_DIR="${TOOLKIT_ROOT}/projects-dev-notes/${PROJECT_NAME}"

if [[ ! -d "${NOTES_DIR}" ]]; then
    echo "ERROR: Notes directory not found: ${NOTES_DIR}"
    exit 1
fi

echo "Validating notes structure for project: ${PROJECT_NAME}"
echo "Notes directory: ${NOTES_DIR}"
echo ""

VIOLATIONS=0

# Pattern definitions
# STORY-ID must be kebab-case (lowercase with hyphens) for ALL NEW stories
# Examples: lmg-003, e2e-tests-fix, openspec-fix-admin, lmg-dev-optimization
STORY_ID_REGEX='^[a-z0-9]+(-[a-z0-9]+)*$'

# Grandfathered folders (created before LMG-003, allowed to keep existing naming)
# These folders are EXEMPT from the kebab-case rule but will not be renamed
GRANDFATHERED_FOLDERS=(
    "decouple-infra"
    "deployment"
    "docs-update"
    "full-playwright-validation"
    "general-integration"
    "listomenu-vps-dual-api"
    "sse-cors-fix"
    "working-with-knginx"
    "OPENSPEC_FIX_ADMIN_URL_E2E_ERRORS_SPECS"
    "LMG-AIDEV-INSTALL"
    "LMG-DEV-OPTIMIZATION"
    "LMG-LOCAL-ORCHESTRATION"
    "LMG-REMOVE-LISTO-ASSISTED"
    "LMG-CLOUDFLARE"
    "LMG-002"
    "E2E-TESTS-FIX"
    "PROXY-LOCAL"
    "LMG-003-PLAN-ORGANIZATION"
)

# Check if a folder name is grandfathered
is_grandfathered() {
    local folder="$1"
    for gf in "${GRANDFATHERED_FOLDERS[@]}"; do
        if [[ "$folder" == "$gf" ]]; then
            return 0
        fi
    done
    return 1
}
PLAN_FILE_REGEX='^[0-9]{2}-[a-z0-9-]+\.md$'
LOG_FILE_REGEX='^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4}-[a-z0-9-]+\.md$'

# 1. Check for .md files at project root (except PROJECT-OVERVIEW.md)
echo "1. Checking for .md files at project root..."
ROOT_MD_FILES=$(find "${NOTES_DIR}" -maxdepth 1 -name "*.md" -type f | grep -v "PROJECT-OVERVIEW.md" || true)
if [[ -n "${ROOT_MD_FILES}" ]]; then
    echo "   ❌ VIOLATION: Markdown files found at project root (only PROJECT-OVERVIEW.md allowed):"
    echo "${ROOT_MD_FILES}" | while read -r file; do
        echo "      - $(basename "${file}")"
    done
    VIOLATIONS=$((VIOLATIONS + 1))
else
    echo "   ✅ No markdown files at project root"
fi
echo ""

# 2. Check each story folder
echo "2. Checking story folders..."
for story_dir in "${NOTES_DIR}"/*/; do
    [[ -d "${story_dir}" ]] || continue
    STORY_NAME=$(basename "${story_dir}")
    
    # Skip special folders
    if [[ "${STORY_NAME}" == "local-dev" || "${STORY_NAME}" == "logs" ]]; then
        continue
    fi
    
    echo "   Checking story: ${STORY_NAME}"
    
    # Validate STORY-ID format (kebab-case for new stories, grandfathered allowed)
    if is_grandfathered "${STORY_NAME}"; then
        echo "      ✅ STORY-ID format valid (grandfathered: ${STORY_NAME})"
    elif [[ ! "${STORY_NAME}" =~ ${STORY_ID_REGEX} ]]; then
        echo "      ❌ VIOLATION: Invalid STORY-ID format: ${STORY_NAME} (must be kebab-case: lmg-003, e2e-tests-fix, etc.)"
        VIOLATIONS=$((VIOLATIONS + 1))
    else
        echo "      ✅ STORY-ID format valid (kebab-case)"
    fi
    
    # Check plans/ folder
    if [[ -d "${story_dir}/plans" ]]; then
        for plan_file in "${story_dir}/plans"/*.md; do
            [[ -f "${plan_file}" ]] || continue
            PLAN_NAME=$(basename "${plan_file}")
            if [[ ! "${PLAN_NAME}" =~ ${PLAN_FILE_REGEX} ]]; then
                if is_grandfathered "${STORY_NAME}"; then
                    echo "      ⚠️  WARNING (grandfathered): Plan file doesn't match NN-<slug>.md pattern: ${PLAN_NAME}"
                else
                    echo "      ❌ VIOLATION: Plan file doesn't match NN-<slug>.md pattern: ${PLAN_NAME}"
                    VIOLATIONS=$((VIOLATIONS + 1))
                fi
            else
                echo "      ✅ Plan file valid: ${PLAN_NAME}"
            fi
        done
    fi
    
    # Check logs/ folder
    if [[ -d "${story_dir}/logs" ]]; then
        for log_file in "${story_dir}/logs"/*.md; do
            [[ -f "${log_file}" ]] || continue
            LOG_NAME=$(basename "${log_file}")
            if [[ ! "${LOG_NAME}" =~ ${LOG_FILE_REGEX} ]]; then
                if is_grandfathered "${STORY_NAME}"; then
                    echo "      ⚠️  WARNING (grandfathered): Log file doesn't match YYYY-MM-DD-HHMM-<slug>.md pattern: ${LOG_NAME}"
                else
                    echo "      ❌ VIOLATION: Log file doesn't match YYYY-MM-DD-HHMM-<slug>.md pattern: ${LOG_NAME}"
                    VIOLATIONS=$((VIOLATIONS + 1))
                fi
            else
                echo "      ✅ Log file valid: ${LOG_NAME}"
            fi
        done
    fi
    
    # Check CONTEXT.md at story root
    if [[ -f "${story_dir}/CONTEXT.md" ]]; then
        echo "      ✅ CONTEXT.md found at story root"
    elif [[ -f "${story_dir}/context.md" ]]; then
        echo "      ⚠️  WARNING: context.md found (should be CONTEXT.md)"
    fi
    
    # Check for unexpected files at story root
    ROOT_FILES=$(find "${story_dir}" -maxdepth 1 -type f ! -name "CONTEXT.md" ! -name "${STORY_NAME}.md" ! -name ".edit-approval" | grep -v "/plans/" | grep -v "/logs/" | grep -v "/scripts/" | grep -v "/tmp/" | grep -v "/research/" || true)
    if [[ -n "${ROOT_FILES}" ]]; then
        # Allow inconsistency files and deployment records for grandfathered folders
        FILTERED_FILES=""
        while IFS= read -r file; do
            BASENAME=$(basename "${file}")
            if [[ "${BASENAME}" == inconsistency-*.md || "${BASENAME}" == DEPLOYMENT_RECORD.md || "${BASENAME}" == proposal.md ]]; then
                if is_grandfathered "${STORY_NAME}"; then
                    echo "      ⚠️  WARNING (grandfathered): Allowed special file at story root: ${BASENAME}"
                    continue
                fi
            fi
            FILTERED_FILES="${FILTERED_FILES}${file}"$'\n'
        done <<< "${ROOT_FILES}"
        
        if [[ -n "${FILTERED_FILES}" ]]; then
            echo "      ❌ VIOLATION: Unexpected files at story root:"
            echo "${FILTERED_FILES}" | while read -r file; do
                [[ -n "${file}" ]] && echo "         - $(basename "${file}")"
            done
            VIOLATIONS=$((VIOLATIONS + 1))
        fi
    fi
    
    # Check scripts/ folder exists
    if [[ ! -d "${story_dir}/scripts" ]]; then
        echo "      ⚠️  WARNING: scripts/ folder missing"
    fi
    
    # Check tmp/ folder exists
    if [[ ! -d "${story_dir}/tmp" ]]; then
        echo "      ⚠️  WARNING: tmp/ folder missing"
    fi
    
    echo ""
done

# 3. Check OpenSpec structure if present
echo "3. Checking OpenSpec structure..."
OPENSPEC_DIR="${NOTES_DIR}/OPENSPEC_FIX_ADMIN_URL_E2E_ERRORS_SPECS"
if [[ -d "${OPENSPEC_DIR}" ]]; then
    echo "   Checking OpenSpec: OPENSPEC_FIX_ADMIN_URL_E2E_ERRORS_SPECS"
    for subdir in proposal.md design/design.md specs/specs.md tasks/tasks.md; do
        if [[ -f "${OPENSPEC_DIR}/${subdir}" ]]; then
            echo "      ✅ ${subdir} exists"
        else
            echo "      ⚠️  WARNING: ${subdir} missing"
        fi
    done
fi
echo ""

# Summary
echo "========================================="
if [[ ${VIOLATIONS} -eq 0 ]]; then
    echo "✅ VALIDATION PASSED: No violations found"
    exit 0
else
    echo "❌ VALIDATION FAILED: ${VIOLATIONS} violation(s) found"
    echo ""
    echo "To fix violations:"
    echo "  - Move root-level .md files to appropriate STORY-ID/plans/ or STORY-ID/logs/"
    echo "  - Rename plan files to NN-<slug>.md format"
    echo "  - Rename log files to YYYY-MM-DD-HHMM-<slug>.md format"
    echo "  - Ensure CONTEXT.md is at STORY-ID/CONTEXT.md"
    echo "  - Use valid STORY-ID format: LMG-XXX, E2E-*, OPENSPEC-*"
    exit 1
fi