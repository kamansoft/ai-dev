# Writing a uml-viewer policy

The policy is EDN, Clojure's data format: maps `{:key value}`, vectors `[a b]`, keywords `:name`, comments `;`. uml-viewer reads it
and scans the source.

## Keys

| Key | Role |
| --- | --- |
| `:title` | diagram title |
| `:src` | source root (one language), relative to the repository root, e.g. `"src"` |
| `:lang` | `:typescript`, `:python`, `:go`, `:rust` or `:clojure` |
| `:sources` | several roots instead of `:src`: `[{:lang :typescript :root "src" :prefix "api"}]` |
| `:prefix` | removed from every module id; the remaining dots are the tree |
| `:hierarchical` | `true`: the namespace tree is the diagram |
| `:order` | order of the existing top-level folders (visual only) |
| `:levels` | groups of top-level folders, **inner first**. A dependency from an inner level to an outer one is a violation (red) |
| `:foreign` | external libraries to keep as ovals; unlisted externals are dropped |
| `:omit` | modules left off the diagram |
| `:edge-kinds` | `{[:from :to] :association}` to reclassify an import |
| `:proposals` | named groupings that are **not** in the code (what-if) |

## Rules (from the uml-viewer README)

- **Do not invent layers.** The boxes are real folders. To show a grouping that is not in the code, add a proposal; never rename
  folders in the policy.
- `:levels` is a design decision: write it in the plan with the reason.
- Keep proposals when you rewrite a policy, and do not invent them unless the story asks for a target design.

## Examples (the toolkit's sample projects)

```clojure
;; examples/nest-api
{:title "nest-api" :prefix "api" :sources [{:lang :typescript :root "src" :prefix "api"}] :hierarchical true}

;; examples/python-api
{:title "python-api" :prefix "python_api" :lang :python :src "src" :hierarchical true}
```

## A proposal (target design)

```clojure
:proposals [{:id :ports
             :name "orders behind ports"
             :layers [{:id :domain :label "Domain" :nses [orders shared]}
                      {:id :adapters :label "Adapters" :nses [db http]}]}]
```

`ub.sh uml render` draws the real tree. Render a proposal by writing it into a policy copy whose `:levels` follow the proposal's
layer order; label that diagram **PROPOSAL - not in the code**.

## TypeScript note

uml-viewer does not map NodeNext `./x.js` import specifiers to `./x.ts`. `ub.sh uml ir` rewrites them in a temporary copy. Never
change the source to please the scanner.
