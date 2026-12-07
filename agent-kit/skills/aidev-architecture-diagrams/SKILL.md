---
name: aidev-architecture-diagrams
description: Generate real architecture diagrams from source code using uml-viewer in Docker - write policy, generate IR, render Mermaid with dependency violations in red, drill into components, draw proposed designs. Use when a plan, CONTEXT.md, report, review, or PR needs a component/module/layer/dependency diagram, for architecture review, or when user says "draw the architecture", "component diagram", "dependency graph", "show structure".
---

# Architecture Diagrams (uml-viewer to Mermaid)

Generate accurate component diagrams from source code using uml-viewer's IR generator. Diagrams are written as Mermaid into story notes. Everything runs in the shared workbench with the repository mounted read-only. Supported: TypeScript, Python, Go, Rust, Clojure. PHP not scanned.

## Read First

Before generating diagrams:
1. Read the project's existing policy at `local-dev/uml/<project>.policy.edn` (or template at `ai-dev/dev-tools/workbench/templates/policy.<language>.edn`)
2. Read existing diagrams in the story's `CONTEXT.md` and `plans/` to avoid duplication
3. Check `ub.sh status` for `+ uml` — if missing, ask developer to run `ub.sh init --uml` once per machine

## Process

1. **Create/update policy** (`.edn`):
   - Use project's policy or start from language template
   - Write story-specific copy to `<STORY-ID>/tmp/uml/<name>.policy.edn`
   - Rules: tree IS source folders (never invent layers); what-if groupings go in `:proposals`
   - Reference: [policy](references/policy.md)

2. **Generate IR** from repository root:
   ```bash
   ./ai-dev/dev-tools/workbench/bin/ub.sh uml ir --policy <STORY-ID>/tmp/uml/<name>.policy.edn --out <STORY-ID>/tmp/uml
   ```

3. **Render Mermaid**:
   ```bash
   ./ai-dev/dev-tools/workbench/bin/ub.sh uml render --ir <STORY-ID>/tmp/uml/<name>.edn --out <STORY-ID>/tmp/uml/components.md --title "<project>: components (as-is)" [--metrics]
   ```
   - For one component: add `--component <folder.sub>`
   - Reference: [render](references/render.md)

4. **Embed in document**:
   - Paste Mermaid block into plan/CONTEXT.md/report
   - Introduce with one sentence, state takeaway after, note it was generated (policy file + command)
   - Keep 15–20 nodes max; drill down instead of drawing everything

5. **Explain red arrows**:
   - Each red arrow = policy `:levels` violation (inner→outer)
   - In plan: state whether story adds, keeps, or removes such dependencies
   - Fixing old violations is out of scope unless story asks

## Output Format

**Mermaid Component Diagram** (embedded in Markdown):
```mermaid
flowchart LR
  subgraph "Layer: outer"
    A["module.A"]
  end
  subgraph "Layer: inner"
    B["module.B"]
  end
  A -.->|violates| B
```
- Nodes: module names from source folders
- Edges: dependencies (solid = allowed, red dashed = violation)
- With `--metrics`: CRAP/mutation numbers in node labels
- Title format: `<project>: components (as-is)` or `<project>: components (proposal)`

**Policy File** (`.edn`):
```clojure
{:source-root "src"
 :prefix "com.example"
 :levels ["domain" "application" "infrastructure"]
 :proposals [{:name "new-layer" :modules ["domain.new"]}]}
```

## Rules

- Tree IS source folders — never invent layers not in the code
- What-if groupings only in `:proposals` entries
- Each diagram ≤20 nodes; drill down for detail
- Generated diagrams only — never hand-drawn component/module diagrams
- State policy file and command used to generate
- Red arrows explained in text after diagram

## Out of Scope

This skill does NOT:
- Draw sequence diagrams, state machines, or ER diagrams by hand (use `aidev-document-writer` for `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`)
- Create policy from scratch without using the language template
- Scan PHP code (not supported by uml-viewer)
- Run the interactive uml-viewer window or its companion agent
- Modify source code to fix violations (that's `aidev-implementer` / `aidev-ub-mode`)
- Decide whether violations are acceptable (planner proposes, developer decides)

## Who Runs It

| Agent | Allowed |
| --- | --- |
| `aidev-planner` | `ub.sh uml ir` and `ub.sh uml render` with `--out` inside story folder |
| `aidev-implementer` | All operations (e.g., refresh diagram after change) |
| `aidev-verifier` | All; attaches as-is and after diagrams to acceptance report when structure changed |

## References

- Policy reference: `references/policy.md`
- Render reference: `references/render.md`
- Viewer (not used): `references/viewer.md`
- Document writer: `aidev-document-writer`
- Quality gates (metrics): `aidev-quality-gates`
