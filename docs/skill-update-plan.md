# Plan: Update All Skills to Follow the 6 Best Patterns

Based on "The Anatomy of a Perfect Skill" (Globant), each skill must follow these 6 patterns:
1. **Description tells WHEN, not just WHAT** - Include trigger keywords and use cases in first 250 chars
2. **Be directive, not conversational** - Use imperative verbs, numbered steps
3. **Specify the output format** - Explicit format specification
4. **Include the "read first" step** - Tell agent to read existing project files first
5. **Define what the skill does NOT do** - Explicit "Out of Scope" section
6. **Keep under 500 lines** - Split if longer, use progressive disclosure

## Current State Summary

All 10 skills are under 500 lines (✅ Pattern 6) and have good descriptions (✅ Pattern 1).
Most are directive (✅ Pattern 2).

**Missing from ALL skills:**
- **Pattern 4**: "Read first" step - tell agent to read project files before acting
- **Pattern 5**: "Out of Scope" section - explicit list of what skill doesn't do

**Partially missing (Pattern 3):**
- Most skills imply output format but don't specify it explicitly

## Update Plan for Each Skill

### 1. aidev-acceptance-evidence/SKILL.md
**Changes needed:**
- Add "Read First" step: Read story's acceptance criteria, existing reports, spec.json/cases.jsonl
- Add "Out of Scope" section: Doesn't write code, doesn't run tests directly, doesn't create fake requests
- Make output format explicit: Report structure with sections 0-7, transcript .jsonl naming

### 2. aidev-architecture-diagrams/SKILL.md
**Changes needed:**
- Add "Read First" step: Read project's existing policy.edn, existing diagrams in CONTEXT.md/plans
- Add "Out of Scope": Doesn't draw sequence/state/ER diagrams by hand, doesn't create policy from scratch without template
- Make output format explicit: Mermaid component diagram with specific structure (nodes, edges, red violations)

### 3. aidev-coding-standards/SKILL.md
**Changes needed:**
- Add "Read First" step: Read project's docs/standards/ if exists, package.json/pyproject.toml/composer.json for versions
- Add "Out of Scope": Doesn't rewrite existing code to match pack, doesn't decide folder structure (repository decides WHERE)
- Make output format explicit: Log format "file - rule - ok / deviation", commit message format

### 4. aidev-document-writer/SKILL.md
**Changes needed:**
- Add "Read First" step: Read existing CONTEXT.md, plans, logs in story folder; check for existing glossary terms
- Add "Out of Scope": Doesn't write human-owned files (<STORY-ID>.md, human plans), doesn't create diagrams from scratch (use aidev-architecture-diagrams)
- Make output format explicit: Artifact structure with numbered sections 1-5, diagram intro/takeaway pattern

### 5. aidev-git-workflow/SKILL.md
**Changes needed:**
- Add "Read First" step: Read AIDEV_DEFAULT_BRANCH from project.env, check existing branch naming, read recent commits for style
- Add "Out of Scope": Doesn't merge, doesn't push without explicit yes, doesn't write ai-dev paths in commits
- Make output format explicit: Commit message format (type(scope): desc + bullets), PR description structure

### 6. aidev-local-env/SKILL.md
**Changes needed:**
- Add "Read First" step: Read project.env for ports/alias, check docker-compose.yml for services, read registry/ports.tsv
- Add "Out of Scope": Doesn't run host tooling, doesn't expose ports beyond 127.0.0.1, doesn't manage other projects' containers
- Make output format explicit: Probe command format, curl+jq pattern, status check format

### 7. aidev-quality-gates/SKILL.md
**Changes needed:**
- Add "Read First" step: Read project's local-dev/project.env for UB_* knobs, check docker-compose.override.ub.yaml exists
- Add "Out of Scope": Doesn't fix untouched functions, doesn't run on PHP, doesn't block by hook (reported only)
- Make output format explicit: Report table columns, verdict per function, exception logging format

### 8. aidev-story-workflow/SKILL.md
**Changes needed:**
- Add "Read First" step: Read AGENTS.md, check install.sh --check, read existing CONTEXT.md if story exists
- Add "Out of Scope": Doesn't edit human-owned files, doesn't modify ai-dev/ outside notes, doesn't push/merge
- Make output format explicit: Log file naming (YYYY-MM-DD-HHMM-<slug>.md), plan naming (NN-<slug>.md)

### 9. aidev-ub-mode/SKILL.md
**Changes needed:**
- Add "Read First" step: Read plan's Data Shape and Approach sections, check existing tests for patterns
- Add "Out of Scope": Doesn't fix code outside plan's file list, doesn't apply gates to untouched functions
- Make output format explicit: Commit message format (why, what, proof), log entry structure, gate report format

### 10. aidev-vector-stack/SKILL.md
**Changes needed:**
- Add "Read First" step: Read project's AIDEV_SOURCE_DIR, check status.sh --json for freshness
- Add "Out of Scope": Doesn't read secrets, doesn't index outside workspace roots, doesn't run scripts via aperio
- Make output format explicit: Search result format, wiki page naming (<STORY-ID>-requirements), remember format

## Implementation Approach

For each skill:
1. Read the current SKILL.md
2. Create updated version following all 6 patterns
3. Use the /commit skill example as template structure
4. Ensure YAML frontmatter has rich description with trigger keywords
5. Add "## Process" with numbered imperative steps
6. Add "## Rules" with explicit constraints
7. Add "## Output Format" section
8. Add "## Read First" step at start of process
9. Add "## Out of Scope" section
10. Keep under 200 lines for SKILL.md (reference files can be longer)

## Dependencies

- Some skills reference others (e.g., aidev-document-writer references aidev-architecture-diagrams)
- Update order doesn't matter since they're independent files
- All reference files in `references/` folders remain unchanged

## Validation

After each update, verify:
- [ ] Description has trigger keywords in first 250 chars
- [ ] Instructions use imperative verbs, numbered steps
- [ ] Output format explicitly specified
- [ ] "Read First" step included
- [ ] "Out of Scope" section present
- [ ] Total length under 500 lines (target under 200)

## Files to Modify

```
agent-kit/skills/aidev-acceptance-evidence/SKILL.md
agent-kit/skills/aidev-architecture-diagrams/SKILL.md
agent-kit/skills/aidev-coding-standards/SKILL.md
agent-kit/skills/aidev-document-writer/SKILL.md
agent-kit/skills/aidev-git-workflow/SKILL.md
agent-kit/skills/aidev-local-env/SKILL.md
agent-kit/skills/aidev-quality-gates/SKILL.md
agent-kit/skills/aidev-story-workflow/SKILL.md
agent-kit/skills/aidev-ub-mode/SKILL.md
agent-kit/skills/aidev-vector-stack/SKILL.md
```

Total: 10 SKILL.md files