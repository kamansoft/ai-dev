# AI Fluency 4D Framework Compliance Analysis

This document analyzes how the **ai-dev** toolkit aligns with and implements the **Anthropic AI Fluency 4D Framework** (Delegation, Description, Discernment, Diligence). The framework was developed by Professors Rick Dakan (Ringling College) and Joseph Feller (University College Cork) in partnership with Anthropic, and is taught in the free course "AI Fluency: Framework & Foundations" at the [Claude Academy](https://academy.claude.com/courses/ai-fluency-framework-foundations/introduction-to-ai-fluency#introduction-to-ai-fluency).

---

## Executive Summary

The ai-dev toolkit is a **self-contained toolkit for AI-assisted software development** that embodies the 4D competencies through its architecture, agents, skills, and enforcement mechanisms. Rather than merely using AI fluency principles, ai-dev **operationalizes** them as enforceable rules, automated workflows, and auditable artifacts.

---

## 1. Delegation: Deciding Whether, When, and How to Engage with AI

**Framework Definition:** *Setting goals and deciding whether, when and how to engage with AI. Sub-skills: Problem Awareness, Platform Awareness, Task Delegation.*

### How ai-dev Implements Delegation

| Sub-skill | ai-dev Implementation | Evidence |
|-----------|----------------------|----------|
| **Problem Awareness** | **Story-based workflow**: Every unit of work is a "story" (ticket/task) with explicit requirements (`<STORY-ID>.md`), context (`CONTEXT.md`), and acceptance criteria. The `aidev-planner` agent *only* plans—it never implements—forcing deliberate problem definition before AI engagement. | [`agent-kit/skills/aidev-story-workflow/SKILL.md`](agent-kit/skills/aidev-story-workflow/SKILL.md), [`agent-kit/agents/aidev-planner.agent.md`](agent-kit/agents/aidev-planner.agent.md) |
| **Platform Awareness** | **Profile & language detection**: The installer (`ai-dev init`) detects repository type (profile: `compose-app`, `node`, `python`, `php`, `terraform`, `library`, `plain`) and language (`nestjs-typescript`, `typescript`, `python`, `php`, `none`), then loads only the relevant skills, standards packs, and agents. The agent manifest (`manifest.tsv`) maps each skill/agent to profiles and languages. | [`dev-tools/core/README.md`](dev-tools/core/README.md#profiles-and-languages), [`agent-kit/manifest.tsv`](agent-kit/manifest.tsv) |
| **Task Delegation** | **Three specialized agents with non-overlapping roles**: `aidev-planner` (plans only, notes-only, hook-enforced), `aidev-implementer` (implements approved plans in Docker), `aidev-verifier` (verifies, never fixes). Each agent has hard limits enforced by hooks (`aidev-guards.py`). The planner cannot touch source code; the implementer cannot push/merge without explicit approval; the verifier cannot rewrite code. | [`agent-kit/agents/aidev-planner.agent.md`](agent-kit/agents/aidev-planner.agent.md), [`agent-kit/agents/aidev-implementer.agent.md`](agent-kit/agents/aidev-implementer.agent.md), [`agent-kit/agents/aidev-verifier.agent.md`](agent-kit/agents/aidev-verifier.agent.md) |
| | **Approval gate**: No code changes before explicit developer approval of a plan. The `approve.sh` script opens a time-limited edit window; until then, every source edit triggers an "ask" guard (G1). | [`agent-kit/skills/aidev-story-workflow/references/verification.md`](agent-kit/skills/aidev-story-workflow/references/verification.md), [`config/guards.conf`](config/guards.conf) |
| | **Three modes of interaction mapped to agents**: <br>• **Automation**: `aidev-implementer` executes specific tasks in containers<br>• **Augmentation**: `aidev-planner` collaborates on planning; `aidev-verifier` reviews with human<br>• **Agency**: Skills (`aidev-vector-stack`, `aidev-quality-gates`, `aidev-architecture-diagrams`) configure AI to work independently on indexing, quality analysis, diagram generation | [`adoption-guide.md`](docs/adoption-guide.md#three-modes-of-human-ai-interaction) |

### Delegation Anti-patterns Prevented

| Anti-pattern | How ai-dev Prevents It |
|--------------|------------------------|
| Handing AI tasks needing judgment it lacks | Planner hook blocks source edits; implementer runs only approved plans; verifier checks behavior tests (not just status codes) |
| Keeping tasks AI would do faster | Vector stack (code search, memory) and quality gates (crapper, dryer, mutator) automate what humans do slowly |
| No clear task boundaries | Story folder structure enforces separation: requirements, context, plans, logs, scripts, reports |

---

## 2. Description: Effectively Describing Goals to Prompt Useful AI Behaviors

**Framework Definition:** *Effectively describing goals to prompt useful AI behaviors and outputs. Sub-skills: Product Description, Process Description, Performance Description.*

### How ai-dev Implements Description

| Sub-skill | ai-dev Implementation | Evidence |
|-----------|----------------------|----------|
| **Product Description** | **Structured plan templates**: The planner produces plans with mandatory sections (Goal, Context, Approach, Endpoint Contract, Steps, Files to Create/Modify, Risks). Acceptance evidence reports follow a rigid schema: criteria→cases table, results summary, full HTTP transcripts, non-HTTP criteria section. | [`agent-kit/skills/aidev-story-workflow/references/planning.md`](agent-kit/skills/aidev-story-workflow/references/planning.md), [`agent-kit/skills/aidev-acceptance-evidence/SKILL.md`](agent-kit/skills/aidev-acceptance-evidence/SKILL.md) |
| | **Agent specifications**: Each agent has a formal spec (name, description, argument-hint, tools, hooks) in YAML frontmatter, making capabilities explicit and discoverable. | [`agent-kit/agents/aidev-planner.agent.md`](agent-kit/agents/aidev-planner.agent.md) (and implementer, verifier) |
| | **Skills as reusable procedures**: Each skill has a `SKILL.md` with description, when to use it, and references. Skills declare their triggers ("Use when..."), making delegation explicit. | [`agent-kit/skills/`](agent-kit/skills/) (all skills) |
| **Process Description** | **Step-by-step workflows**: The story workflow skill defines a 7-step procedure (Startup → Research → Plan → Approval → Implement → Verify → Git) with decision points. Each reference file (startup, research, planning, logs, verification) details the process. | [`agent-kit/skills/aidev-story-workflow/SKILL.md`](agent-kit/skills/aidev-story-workflow/SKILL.md) |
| | **ub-mode method**: "Make it work (failing test first) → Make it right (behaviour tests, quality gates, refactoring) → Practice (log, small commits)". This is a process description embedded in every code change. | [`agent-kit/skills/aidev-ub-mode/SKILL.md`](agent-kit/skills/aidev-ub-mode/SKILL.md), [`AGENTS.md`](AGENTS.md#ub-mode) |
| | **Docker-only execution**: All builds, tests, linting, API calls run in containers (`docker compose exec`, `docker compose run --rm --no-deps`). The process is described once in launchers (`run.sh`, `probe.sh`, `dgit.sh`) and reused. | [`dev-tools/core/README.md`](dev-tools/core/README.md), [`docs/adoption-guide.md`](docs/adoption-guide.md#4-work-a-story) |
| **Performance Description** | **Agent behavior contracts**: Agent files specify tools, hooks, and hard limits. The planner's hook (`aidev-planner-guard.py`) enforces "read/research only, write only in notes folder". The implementer's guard (`aidev-guards.py`) enforces scope, Docker execution, secrets handling. | [`agent-kit/agents/aidev-planner.agent.md`](agent-kit/agents/aidev-planner.agent.md#hooks), [`agent-kit/hooks/aidev-guards.json`](agent-kit/hooks/aidev-guards.json) |
| | **Guard rules as performance specs**: 9 guards (G1–G9) codify allowed/denied/asked behaviors: G1 (approval window), G2 (Class A secrets deny), G3 (visible actions ask), G4 (merge/force deny), G5 (commit hygiene deny), G6 (host tooling deny), G7 (scope ask), G8 (assistant review deny), G9 (credential warn). | [`config/guards.conf`](config/guards.conf), [`docs/glossary.md`](docs/glossary.md#guards) |
| | **Coding standards packs**: Language-specific standards (NestJS+TypeScript, Python, PHP) define HOW code must be written (naming, structure, comments, testing). The repository decides WHERE; installed versions beat the pack. | [`agent-kit/skills/aidev-coding-standards/SKILL.md`](agent-kit/skills/aidev-coding-standards/SKILL.md), [`agent-kit/skills/aidev-coding-standards/references/`](agent-kit/skills/aidev-coding-standards/references/) |

### Description Artifacts Produced

| Artifact | Purpose | 4D Dimension |
|----------|---------|--------------|
| `CONTEXT.md` | Primer: summary, players, glossary, workflow, diagrams | Product Description (what the story is) |
| `plans/NN-<slug>.md` | Technical plan with data shape, redesign, subtract-before-add steps | Process Description (how to build) |
| `logs/YYYY-MM-DD-HHMM-<slug>.md` | Every action: what changed, why, deviations, state, next step | Performance Description (what happened) |
| Acceptance reports | Criteria→cases, full HTTP transcripts, diagrams | Product + Process Description (what good looks like) |
| Quality gate reports | CRAP, duplication, mutation per changed function | Performance Description (measurable quality) |

---

## 3. Discernment: Accurately Assessing the Usefulness of AI Outputs and Behaviors

**Framework Definition:** *Accurately assessing the usefulness of AI outputs and behaviors. Sub-skills: Product Discernment, Process Discernment, Performance Discernment.*

### How ai-dev Implements Discernment

| Sub-skill | ai-dev Implementation | Evidence |
|-----------|----------------------|----------|
| **Product Discernment** | **Quality gates on changed functions**: `ub.sh gate --story <STORY-ID>` runs crapper (CRAP < 10), dryer (no duplicate ≥ 0.8), mutator (0 survived, 0 uncovered mutants) on *only the functions the story changed*. Exit codes 3/4 indicate setup problems (reported, not masked). | [`agent-kit/skills/aidev-quality-gates/SKILL.md`](agent-kit/skills/aidev-quality-gates/SKILL.md), [`agent-kit/skills/aidev-story-workflow/references/verification.md`](agent-kit/skills/aidev-story-workflow/references/verification.md#3-quality-gates) |
| | **Behaviour tests required**: The verifier rejects tests that "would pass if the function returned nothing". Tests must assert behavior (id same/distinct, field null, message names field), not just status codes. | [`agent-kit/skills/aidev-ub-mode/SKILL.md`](agent-kit/skills/aidev-ub-mode/SKILL.md), [`agent-kit/skills/aidev-story-workflow/references/verification.md`](agent-kit/skills/aidev-story-workflow/references/verification.md#4-standards-review) |
| | **Standards review of diff**: Verifier logs `file - rule - ok / deviation` against the coding standards pack for the language. Project's own `docs/standards/` wins. | [`agent-kit/skills/aidev-coding-standards/SKILL.md`](agent-kit/skills/aidev-coding-standards/SKILL.md) |
| | **Acceptance evidence reports**: Full, untruncated HTTP request/response transcripts (method, URL, headers, pretty-printed JSON body, latency). Every case maps to ≥1 acceptance criterion; no orphan cases. | [`agent-kit/skills/aidev-acceptance-evidence/SKILL.md`](agent-kit/skills/aidev-acceptance-evidence/SKILL.md) |
| **Process Discernment** | **Log every action immediately**: After each action, a log entry with what changed, why, deviations, state, next step. The log template includes a verification summary table (code change, unit tests X/Y, lint/typecheck, curl validation, Docker verification). | [`agent-kit/skills/aidev-story-workflow/references/logs.md`](agent-kit/skills/aidev-story-workflow/references/logs.md) |
| | **Architecture diagram validation**: When structure changes, `ub.sh uml ir` + `ub.sh uml render` generates as-is and proposed component diagrams with dependency-rule violations in red. Verifier attaches both to acceptance report. | [`agent-kit/skills/aidev-architecture-diagrams/SKILL.md`](agent-kit/skills/aidev-architecture-diagrams/SKILL.md) |
| | **Vector stack freshness tracking**: `vector/bin/status.sh` reports index state: `fresh`, `stale` (N files changed), `never`, `unknown`. Agents fall back to built-in search if index is stale. | [`dev-tools/vector/README.md`](dev-tools/vector/README.md), [`docs/adoption-guide.md`](docs/adoption-guide.md#7-when-something-is-wrong) |
| **Performance Discernment** | **Guard hook decisions on every tool call**: `aidev-guards.py` reads the tool call, prints allow/ask/deny, runs nothing of the project. Decisions are logged and reviewable. | [`agent-kit/hooks/aidev-guards.json`](agent-kit/hooks/aidev-guards.json), [`config/guards.conf`](config/guards.conf) |
| | **Planner hard limit enforcement**: Hook (`aidev-planner-guard.py`) runs before *every* planner tool call. Blocks any write outside `projects-dev-notes/<project>/<STORY-ID>/`. A block is final—agent must tell developer what it needed. | [`agent-kit/agents/aidev-planner.agent.md`](agent-kit/agents/aidev-planner.agent.md#hooks) |
| | **No silent failures**: All commands run in Docker with full output captured. HTTP validation logs full request/response. Test runs show exact command, exit code, complete output. Nothing is summarized away. | [`agent-kit/skills/aidev-story-workflow/references/verification.md`](agent-kit/skills/aidev-story-workflow/references/verification.md) |
| | **Self-contained artifacts**: Every report written for "a reader who knows nothing about the story" with players, concepts, workflow, references, Mermaid diagrams. No tribal knowledge assumed. | [`AGENTS.md`](AGENTS.md#golden-rules), [`agent-kit/skills/aidev-document-writer/SKILL.md`](agent-kit/skills/aidev-document-writer/SKILL.md) |

### Discernment Loop (Description ↔ Discernment)

The framework emphasizes that Description and Discernment work as a loop: *describe → judge → use judgment to describe better*. ai-dev operationalizes this loop:

1. **Plan** (Description) → **Approve** (Human Discernment) → **Implement** (Description execution)
2. **Verify** (Discernment: lint, typecheck, tests, quality gates, standards review, HTTP validation)
3. **Log** (Discernment evidence) → **Report** (Description for next cycle)
4. **Git commit** (Description of change with proof) → **Push/PR** (Human Discernment gate)

The verifier *rejects* and sends back to implementer—closing the loop until discernment criteria are met.

---

## 4. Diligence: Taking Responsibility for What We Do with AI and How We Do It

**Framework Definition:** *Taking responsibility for what we do with AI and how we do it. Sub-skills: Creation Diligence, Transparency Diligence, Deployment Diligence.*

### How ai-dev Implements Diligence

| Sub-skill | ai-dev Implementation | Evidence |
|-----------|----------------------|----------|
| **Creation Diligence** | **Self-contained, no external dependencies**: Own network (`aidev-net`), own ports (registry `ports.tsv`), own data (Postgres per project), own vector stack. No dependency on other toolkits. Installer refuses a repository wired to another toolkit. | [`README.md`](README.md#principles), [`docs/adoption-guide.md`](docs/adoption-guide.md#1-what-you-get-and-what-it-will-not-do) |
| | **Nothing tracked changes**: Installer adds only symlinks and git-excluded files. `.gitignore` never touched. `docker-compose.override.yaml` is git-excluded. `dgit.sh`, agent links all excluded. | [`README.md`](README.md#principles), [`dev-tools/core/README.md`](dev-tools/core/README.md#what-the-installer-will-never-do) |
| | **Secrets never read by agents**: Class A (infrastructure secrets) never opened—`env-view.sh` masks them. Class B (test users) captured in variables, never echoed. Class C (metadata) free. Guard G2 denies `.env`, keys, cloud config, `docker compose config`, MCP user config. | [`AGENTS.md`](AGENTS.md#secrets), [`docs/glossary.md`](docs/glossary.md#class-a-b-c), [`config/guards.conf`](config/guards.conf) |
| | **Everything runs in Docker**: Builds, lint, typecheck, tests, package installs, API calls—all in containers. Host tooling blocked by G6. `run.sh`, `probe.sh`, `dgit.sh` are the only entry points. | [`AGENTS.md`](AGENTS.md#golden-rules), [`dev-tools/core/README.md`](dev-tools/core/README.md) |
| **Transparency Diligence** | **Audit trail for every story**: Complete folder structure with human-owned requirements (`<STORY-ID>.md`), agent-maintained context (`CONTEXT.md`), plans, logs, scripts, reports. Every action logged with timestamp. | [`AGENTS.md`](AGENTS.md#story-layout), [`agent-kit/skills/aidev-story-workflow/references/logs.md`](agent-kit/skills/aidev-story-workflow/references/logs.md) |
| | **Self-contained reports**: Acceptance reports include players, concepts, workflow, Mermaid diagrams, full HTTP transcripts (no truncation), criteria→cases mapping. Written for a reviewer who never saw the ticket. | [`agent-kit/skills/aidev-acceptance-evidence/SKILL.md`](agent-kit/skills/aidev-acceptance-evidence/SKILL.md) |
| | **No AI references in code/commits**: Golden rule: "Do not reference `ai-dev/` or story notes in code comments or commit messages; ticket ids are fine." | [`AGENTS.md`](AGENTS.md#golden-rules) |
| | **Guard G9 warns on credential-shaped strings** in prompts, preventing accidental secret leakage into conversation history. | [`docs/glossary.md`](docs/glossary.md#guards) |
| **Deployment Diligence** | **Verification before deployment**: Verifier runs lint, typecheck, tests, quality gates, standards review, HTTP validation, Docker verification. Summary table in final log: code applied ✅/❌, unit tests X/Y, lint/typecheck ✅/❌, quality gates ✅/❌, curl validation ✅/❌, Docker verification ✅/❌. | [`agent-kit/skills/aidev-story-workflow/references/verification.md`](agent-kit/skills/aidev-story-workflow/references/verification.md#7-final-log-entry) |
| | **Human gates for visible actions**: Push, PR create/edit, merging require explicit developer "yes" each time (G3, G4). Agents never merge; never request automated reviews (G8). | [`AGENTS.md`](AGENTS.md#git), [`docs/glossary.md`](docs/glossary.md#guards) |
| | **Rebase onto default branch**: Commits use Conventional Commit subject (`type(scope): TICKET summary`) with body explaining why, what changed, how proved. `dgit.sh` runs git inside container so hooks have toolchain. | [`agent-kit/skills/aidev-git-workflow/SKILL.md`](agent-kit/skills/aidev-git-workflow/SKILL.md), [`dev-tools/core/README.md`](dev-tools/core/README.md#scripts) |
| | **Protected files never modified**: `config/guards.conf` lists protected files; human-owned story files (`<STORY-ID>.md`, human plans) never edited by agents. | [`AGENTS.md`](AGENTS.md#scope), [`config/guards.conf`](config/guards.conf) |

---

## 5. Cross-Cutting: The Three Modes of Human-AI Interaction

The 4D framework describes three modes. ai-dev maps each to specific agents and workflows:

| Mode | Definition | ai-dev Mapping |
|------|------------|----------------|
| **Automation** | AI executes specific tasks based on instructions | `aidev-implementer` runs approved plan steps in Docker; `ub.sh gate` runs quality tools; `probe.sh` executes curl/jq/python in throwaway containers |
| **Augmentation** | Human and AI collaborate as thinking partners | `aidev-planner` researches and drafts plans with human; `aidev-verifier` reviews diff with human; developer approves/rejects plans |
| **Agency** | Human configures AI to work independently | Skills (`aidev-vector-stack`, `aidev-quality-gates`, `aidev-architecture-diagrams`) configure indexing, quality analysis, diagram generation; MCP servers provide persistent code search/memory |

**Fluent switching**: The story workflow explicitly sequences these modes: Plan (augmentation) → Approve (human gate) → Implement (automation) → Verify (automation + augmentation) → Git (human gate).

---

## 6. Compliance Summary Table

| 4D Competency | Framework Sub-skills | ai-dev Mechanisms | Enforcement |
|---------------|---------------------|-------------------|-------------|
| **Delegation** | Problem Awareness, Platform Awareness, Task Delegation | Story workflow, profile/language detection, 3 specialized agents, approval gate, mode mapping | Planner hook (notes-only), guard G1 (approval window), guard G7 (scope) |
| **Description** | Product, Process, Performance Description | Plan templates, agent specs, skill triggers, ub-mode, Docker launchers, guard rules, coding standards | Agent frontmatter, `aidev-guards.py`, `aidev-coding-standards`, `aidev-ub-mode` |
| **Discernment** | Product, Process, Performance Discernment | Quality gates (CRAP/dryer/mutator), behaviour tests, standards review, acceptance reports, log every action, architecture diagrams, vector freshness, guard decisions | `ub.sh gate`, verifier agent, `aidev-acceptance-evidence`, `aidev-architecture-diagrams`, `aidev-planner-guard.py`, `aidev-guards.py` |
| **Diligence** | Creation, Transparency, Deployment Diligence | Self-contained toolkit, nothing tracked changes, secrets handling, Docker-only, audit trails, self-contained reports, human gates, protected files | Guard G2 (secrets), G3 (visible actions), G4 (merge), G5 (commits), G6 (host tooling), G8 (assistant review), `config/guards.conf` |

---

## 7. Evidence Artifacts (For AI Fluency Level 4 Evidence Pack)

If building an evidence pack per the [AI Fluency Evidence Pack skill](https://github.com/anthropics/claude-code/tree/main/.github/skills/ai-fluency-evidence-pack), the following ai-dev artifacts demonstrate 4D competency:

| Dimension | Evidence Artifact | Location |
|-----------|-------------------|----------|
| **Delegation** | Planner agent spec with hard limit hook | `agent-kit/agents/aidev-planner.agent.md`, `dev-tools/core/hooks/aidev-planner-guard.py` |
| | Story workflow with approval gate | `agent-kit/skills/aidev-story-workflow/SKILL.md` |
| | Manifest mapping skills→profiles/languages | `agent-kit/manifest.tsv` |
| **Description** | Plan template with mandatory sections | `agent-kit/skills/aidev-story-workflow/references/planning.md` |
| | ub-mode method description | `agent-kit/skills/aidev-ub-mode/SKILL.md` |
| | Coding standards packs (3 languages) | `agent-kit/skills/aidev-coding-standards/references/` |
| **Discernment** | Quality gates skill with CRAP/dryer/mutator | `agent-kit/skills/aidev-quality-gates/SKILL.md` |
| | Acceptance evidence report schema | `agent-kit/skills/aidev-acceptance-evidence/SKILL.md` |
| | Verification procedure with summary table | `agent-kit/skills/aidev-story-workflow/references/verification.md` |
| **Diligence** | Guards configuration (G1–G9) | `config/guards.conf`, `docs/glossary.md#guards` |
| | Secrets classification and handling | `AGENTS.md#secrets`, `docs/glossary.md#class-a-b-c` |
| | Git workflow with human gates | `agent-kit/skills/aidev-git-workflow/SKILL.md` |

---

## 8. References

1. **Anthropic AI Fluency Course**: [Introduction to AI Fluency](https://academy.claude.com/courses/ai-fluency-framework-foundations/introduction-to-ai-fluency#introduction-to-ai-fluency)
2. **The 4D Framework Lesson**: [The 4D Framework](https://academy.claude.com/courses/ai-fluency-framework-foundations/the-4d-framework)
3. **AI Fluency Key Terminology Cheat Sheet**: [PDF](https://assets.claude.com/4286688a2f9d88c74d98f740778a9fc81fb18ba7.pdf)
4. **Operator Intelligence 4D Guide**: [AI Fluency Framework: The 4Ds Explained](https://operatorintelligence.ai/resources/ai-fluency-framework)
5. **ai-dev Repository**: This toolkit's source code and documentation

---

## 9. Why ai-dev Does Not Merely *Follow* the Framework—It *Operationalizes* It

### The Critical Distinction

**Following** a framework means adopting its principles as guidelines, best practices, or cultural norms—relying on human discipline, training, and good intentions to apply them consistently.

**Operationalizing** a framework means encoding its principles into **executable, enforced, and auditable mechanisms** that make compliance the path of least resistance and non-compliance structurally difficult or impossible.

### Where ai-dev Goes Beyond "Following"

| Framework Principle | "Following" (Guideline) | ai-dev "Operationalizing" (Mechanism) | Why This Matters |
|---------------------|------------------------|----------------------------------------|------------------|
| **Delegation**: Decide what AI should do | "Think before you prompt" | Planner agent *cannot write source code* (hook-enforced); approval gate *blocks all edits* until plan approved | Removes reliance on willpower; makes wrong delegation structurally impossible |
| **Description**: Communicate clearly | "Write good prompts" | Agent specs (YAML), skill triggers ("Use when..."), plan templates (mandatory sections), guard rules as performance contracts | Description becomes machine-readable and enforceable, not just human advice |
| **Discernment**: Evaluate outputs critically | "Review AI output carefully" | Quality gates *run automatically* on changed functions (CRAP, duplication, mutation); verifier *rejects* non-behavior tests; full HTTP transcripts *required* | Judgment is codified as automated checks with pass/fail criteria, not subjective review |
| **Diligence**: Take responsibility | "Be careful with secrets" | Guard G2 *denies* reading `.env`, keys, `docker compose config`; Class A secrets *never reach agent context*; Docker-only execution *enforced by G6* | Responsibility is architecturally enforced, not a pledge |

### What Makes This Operationalization Possible

1. **Hooks as the enforcement layer**: Every agent tool call passes through `aidev-guards.py` (and `aidev-planner-guard.py` for the planner). The hook *reads the tool call*, *prints a decision* (allow/ask/deny), and *runs nothing of the project*. This is the "rule of law" vs. "rule of men" for AI agents.

2. **Docker as the isolation boundary**: All execution (builds, tests, API calls, git hooks via `dgit.sh`) happens in containers. Host tooling is blocked (G6). This makes "run it in Docker" not a guideline but the only way the system works.

3. **Git-excluded symlinks as the distribution model**: The installer writes *only* untracked/excluded files. The toolkit is a **runtime environment**, not a library you import. This means the framework travels with the project, not the developer.

4. **Story folder as the audit boundary**: Every story has a rigid folder structure (`CONTEXT.md`, `plans/`, `logs/`, `scripts/`, `tmp/`) enforced by the planner hook. Artifacts are self-contained by structure, not convention.

5. **Three-agent separation of concerns**: Planner (notes-only), Implementer (approved plans only), Verifier (checks only, never fixes). This mirrors judicial separation of powers—legislative, executive, judicial—for AI-assisted development.

### What Would Be Needed to Achieve This Level of Operationalization in Another Codebase

If you wanted to replicate this in a different project or toolkit, you would need:

| Requirement | Why It's Necessary | Difficulty |
|-------------|-------------------|------------|
| **Agent runtime with hook support** | Need to intercept every tool call before execution | High (requires editor/IDE support like VS Code Copilot hooks) |
| **Container-first execution model** | All tools (lint, test, build, git) must run in Docker | Medium (requires Dockerized toolchains for each language) |
| **Declarative agent/skill manifest** | Machine-readable mapping of capabilities to contexts | Medium (YAML/TSV manifest + installer) |
| **Guard rule engine** | Configurable allow/ask/deny decisions per tool call | High (policy engine + secret classification) |
| **Story/ticket as first-class artifact** | Work unit with required structure, not just a Jira ticket | Medium (folder conventions + validation) |
| **Approval gate mechanism** | Time-limited edit window opened only by human | Medium (file-based flag + hook check) |
| **Self-contained report renderer** | Criteria→cases→transcripts with diagrams, no truncation | Medium (template engine + Mermaid) |
| **Quality gate tooling per language** | CRAP, duplication, mutation testing integrated | High (language-specific tooling: crapper/dryer/mutator) |

**Key insight**: ai-dev achieves this because it *controls the entire stack*—agent definitions, hook runtime, container orchestration, installer, and test suites. Most organizations adopting AI fluency only control *policy documents* and *training*, not the execution environment.

---

## 10. Suitability Assessment: Does This Work for General-Purpose Software Development?

### Short Answer

**Yes, but with significant caveats.** ai-dev is purpose-built for **teams that accept its opinionated constraints** in exchange for enforceable AI fluency. It is not a drop-in addition to an arbitrary workflow.

### Where It Works Well

| Context | Why It Fits |
|---------|-------------|
| **Greenfield projects** adopting AI-assisted development from day one | No legacy workflow to conflict; installer sets up everything |
| **Regulated/high-assurance environments** (fintech, healthtech, defense) | Audit trails, secrets handling, quality gates, human gates map directly to compliance requirements |
| **Teams already using Docker-first workflows** | Container execution model feels natural, not imposed |
| **Organizations wanting to standardize AI collaboration** across repos | One toolkit, shared network, consistent ports, uniform story structure |
| **Projects needing long-term maintainability** of AI-assisted code | Self-contained artifacts, behavior tests, architecture diagrams survive team turnover |

### Where It Struggles or Requires Adaptation

| Context | Friction Point | Mitigation |
|---------|----------------|------------|
| **Existing projects with custom CI/CD** | Installer refuses repos with other toolkits; compose override may conflict | Use `--profile plain` for kit-only (no harness); adapt `docker-compose.override.yaml` manually |
| **Non-Docker environments** (serverless, bare metal, VM-only) | Core principle: "Everything runs in Docker" | Not compatible without significant redesign |
| **Monorepos with mixed languages** | Single profile/language per repo; manifest chooses one standards pack | Use `library` profile for shared code; wire subprojects separately |
| **Teams without VS Code Copilot / Copilot CLI** | Agents written for Copilot's agent runtime; hooks need Python on host | Other editors need equivalent hook support; CLI agents may work |
| **Rapid prototyping / spike work** | Approval gate, story structure, quality gates add overhead | Use `plain` profile for lighter workflow; accept lower gate coverage |
| **Legacy codebases with technical debt** | Quality gates (CRAP < 10, 0 mutants) will fail on existing code | Gates apply *only to changed functions*; legacy code is "observations only" |
| **Projects needing MCP tools beyond vector stack** | Only 3 MCP servers provided (code search, Qdrant, memory/wiki) | Extensible via `mcp-register.sh`; add custom MCP servers |

### Honest Trade-offs

| Benefit | Cost |
|---------|------|
| **Enforceable AI fluency** (not aspirational) | **Opinionated stack**: Docker, VS Code Copilot, specific agents, specific guards |
| **Complete audit trail** for every AI-assisted change | **Ceremony overhead**: Story folder, plan approval, log every action, verification report |
| **Quality gates prevent AI-generated slop** | **False positives**: CRAP/mutation on complex but correct code; requires logged exceptions |
| **Secrets never leak to agents** | **Developer friction**: Must run `env-view.sh` or provide values manually for Class A |
| **Self-contained, portable toolkit** | **Bootstrap cost**: Installer, shared stacks, vector stack, MCP registration (~15 min first time) |
| **Three-agent separation prevents hallucination cascades** | **Latency**: Plan → Approve → Implement → Verify → Git is sequential, not parallel |

### Decision Framework: Should Your Team Adopt ai-dev?

| Question | If Yes → Consider ai-dev | If No → Look Elsewhere |
|----------|-------------------------|------------------------|
| Do you want AI fluency **enforced**, not encouraged? | ✅ | ❌ |
| Is Docker your **standard execution environment**? | ✅ | ❌ |
| Do you need **audit-grade traceability** of AI contributions? | ✅ | ❌ |
| Can you accept **sequential, gated workflow** (plan→approve→implement→verify)? | ✅ | ❌ |
| Are you willing to **invest in setup** (shared stacks, vector index, MCP)? | ✅ | ❌ |
| Do you use **VS Code Copilot or Copilot CLI**? | ✅ | ⚠️ (other editors need hook support) |
| Is your team **comfortable with YAML/TSV configuration**? | ✅ | ❌ |

### Verdict for General-Purpose Development

**ai-dev is not a general-purpose "add AI to your workflow" tool.** It is a **complete AI-assisted development platform** with its own runtime, conventions, and enforcement model.

- **For teams that want to *buy into* a holistic AI fluency system**: Excellent. The integration of agents, hooks, Docker, quality gates, and audit trails creates a coherent whole greater than the sum of parts.
- **For teams that want to *pick and choose* AI assistance features**: Poor fit. The constraints (Docker-only, approval gates, story structure, three-agent model) are interlocking—removing one weakens the others.
- **For organizations evaluating AI fluency adoption**: ai-dev is a **reference implementation** of what "operationalized 4D" looks like. Even if you don't adopt it, studying its mechanisms (hooks as policy enforcement, story folders as audit boundaries, three-agent separation) informs how to build your own.

---

## 9. Conclusion

The ai-dev toolkit does not merely *follow* the AI Fluency 4D framework—it **embodies** it as executable architecture. Every framework competency maps to multiple concrete mechanisms (agents, skills, hooks, scripts, artifacts) with **enforcement** (guards, hooks, Docker isolation, approval gates) and **auditability** (logs, reports, self-contained artifacts).

This makes ai-dev a rare example of a toolkit where AI fluency is not aspirational but **operationalized, enforced, and verifiable**—exactly what the 4D framework intends for organizations building lasting AI collaboration capabilities.

**However**, this operationalization comes with real trade-offs: opinionated tooling, ceremony overhead, and a sequential gated workflow. Teams should adopt ai-dev when they want *enforceable* AI fluency and can accept its constraints—not as a lightweight add-on to existing practices.