# Mermaid patterns

Explain concepts with Mermaid as well as text. Pick by subject; each row is required whenever its subject appears in the artifact.

| Subject | Diagram | Shows |
| --- | --- | --- |
| Players and system boundaries | `flowchart` (context) | who and what is involved and how they connect |
| A workflow or request flow | `sequenceDiagram` | ordered messages between players, payloads, error branches |
| Process or decision logic | `flowchart` | steps, branches, outcomes |
| Dependencies (steps, files, services, tickets, migrations) | `flowchart` / `graph` | what depends on what, in which order |
| Data entities and relations | `erDiagram` | tables, keys, cardinality, fields in scope |
| Lifecycles and statuses | `stateDiagram-v2` | states, transitions, triggers |
| Before vs after | two diagrams, or one with highlighted nodes | what the story changes |
| Timeline or rollout | `gantt` / `timeline` | phases, order, environments |
| Branch history | `gitGraph` | commits and branches |

Minimum per artifact: **plans**: target workflow sequence, dependency graph, `erDiagram` when data changes; **inconsistency files**: the divergence; **reports**: the flow under test and a criteria-to-cases graph; **CONTEXT.md**: see its template.

## Rules

- One sentence before the diagram says what it shows and how to read it; the text after it states the takeaway. The diagram supports the text, it does not replace it.
- Same names as the text and the code. Add a legend when colour, shape or line style carries meaning (`classDef` to highlight changed nodes).
- About 15 to 20 nodes at most; split bigger ones by concern.
- It must render: quote labels with special characters (`"..."`), `<br/>` for line breaks, no reserved words as ids (`end`), no raw `|` or `(` in unquoted labels.
- **Sequence diagrams: a message must not contain a semicolon** (it ends the statement and breaks the parse). Use a comma or a dash, and put long explanations in a `Note over` line.
- Check rendering when possible, in a container: `docker run --rm -v "$PWD":/data minlag/mermaid-cli -i in.mmd -o out.svg` (the image's entrypoint is the Mermaid CLI).
