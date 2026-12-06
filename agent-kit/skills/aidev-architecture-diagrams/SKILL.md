---
name: aidev-architecture-diagrams
description: How to draw the REAL architecture of a repository from its source with uml-viewer, in Docker - write or update the policy, generate the IR, render Mermaid with dependency-rule violations in red and CRAP / mutation numbers in the boxes, drill into one component, and draw a proposed (what-if) design next to the as-is one. Use when a plan, CONTEXT.md, report, review or pull request needs a component, module, layer or dependency diagram, for architecture review, or "draw the architecture".
---

# Architecture diagrams (uml-viewer to Mermaid)

Hand-drawn component diagrams drift from the code. This skill generates them from the source with
[uml-viewer](https://github.com/unclebob/uml-viewer)'s IR generator. The diagrams are written into the story notes as Mermaid
(skill `aidev-document-writer`). Everything runs in the shared workbench, with the repository mounted read-only. Languages:
TypeScript, Python (and Go, Rust, Clojure). PHP is not scanned.

```mermaid
flowchart LR
  P["policy (.edn)<br/>source root, prefix,<br/>levels, proposals"] --> I["ub.sh uml ir<br/>(read-only scan)"]
  S["source"] --> I
  I --> R["IR (.edn)<br/>modules, edges"]
  R --> M["ub.sh uml render"]
  X[".metrics/<br/>(optional, aidev-quality-gates)"] --> M
  M --> D["Mermaid in the plan,<br/>CONTEXT.md or report"]
```

## When to use which diagram

| Need | Use |
| --- | --- |
| components, modules, layers, who depends on whom | **this skill** (generated) |
| a request's flow, a state machine, tables | hand-made Mermaid `sequenceDiagram`, `stateDiagram-v2`, `erDiagram` (skill `aidev-document-writer`) |
| the target design of a plan | this skill with a **proposal** in the policy, next to the as-is diagram |

## Steps

1. **Policy.** Use the project's `local-dev/uml/<project>.policy.edn`, or start from
   `ai-dev/dev-tools/workbench/templates/policy.<language>.edn`. The planner writes a story-specific copy into the story's `tmp/`.
   Rules are in [policy](references/policy.md). The tree **is** the source folders: never invent layers. A what-if grouping is a
   `:proposals` entry.
2. **IR.** From the repository root:
   `./ai-dev/dev-tools/workbench/bin/ub.sh uml ir --policy <policy.edn> --out <story>/tmp/uml`
   Needs `ub.sh init --uml` once per machine; ask the developer if `ub.sh status` does not show `+ uml`.
3. **Render.**
   `ub.sh uml render --ir <story>/tmp/uml/<name>.edn --out <story>/tmp/uml/components.md --title "<project>: components (as-is)" [--metrics]`
   For one component, add `--component <folder.sub>`. See [render](references/render.md).
4. **Embed.** Paste the Mermaid block into the document. Introduce it with one sentence, state the takeaway after it, and say it was
   generated (policy file and command). Keep each diagram within about 15–20 nodes; drill down instead of drawing everything.
5. **Explain the red.** Each red arrow breaks the policy's `:levels` (inner to outer). In a plan, say whether the story adds, keeps or
   removes such dependencies. Fixing old violations is out of scope unless the story asks for it.

## Who runs it

| Agent | Allowed |
| --- | --- |
| `aidev-planner` | `ub.sh uml ir` and `ub.sh uml render` only, with `--out` inside the story folder (its guard allows exactly that) |
| `aidev-implementer` | all, e.g. to refresh the diagram after the change |
| `aidev-verifier` | all; attaches the as-is and after diagrams to the acceptance report when the structure changed |

The interactive uml-viewer window and its companion agent are **not** used. See [viewer](references/viewer.md).
