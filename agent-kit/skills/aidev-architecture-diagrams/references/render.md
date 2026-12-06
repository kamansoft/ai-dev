# Rendering and embedding

`ub.sh uml render` runs `dev-tools/workbench/lib/ir2mermaid.py` in the workbench. It prints one fenced Mermaid `flowchart TB`.

| Option | Effect |
| --- | --- |
| (none) | component view: one box per top-level folder after the prefix; one arrow per pair, labelled with the number of module imports it bundles |
| `--component a.b` | one box per child of `a.b`; everything outside is collapsed into ovals named after its top-level folder |
| `--metrics` | adds `CRAP μ <mean> max <worst> (<n> ≥ 10)` and `mut k/s/u` to each box from `.metrics/` (run `ub.sh crap` / `mutate` first) |
| `--title T` | Mermaid front-matter title (quoted automatically) |
| `--crap-max N` | threshold used in the box labels |

Box labels end with ` · L<n>`, the level from the policy (0 is innermost). Red arrows (`linkStyle … stroke:#d00`) carry
`<n> violating` in the label.

## Embedding checklist (skill `aidev-document-writer`)

- One sentence before the diagram ("Generated from the source with `ub.sh uml render`, policy `<file>`"), and the takeaway after it.
- About 15–20 nodes. Above that, render a `--component` drill-down instead.
- Check that it renders, for example with mermaid-cli in Docker:
  `docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/tmp/uml:/data" minlag/mermaid-cli -i /data/components.md -o /data/check.md`
- Metrics reflect the last `ub.sh` run: say when they were produced.
- No local paths, internal hostnames or secrets in diagrams that leave the machine.
