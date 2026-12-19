# Story `CONTEXT.md`: the single shared primer

Each story keeps one agent-maintained primer at `ai-dev/projects-dev-notes/<project>/<STORY-ID>/CONTEXT.md`. Agents may create and update it (unlike `<STORY-ID>.md` and human plans). Other artifacts link to its sections (for example a relative link to the `#glossary` section of `CONTEXT.md`) instead of repeating long explanations. When research changes understanding, update it and log the update.

## Required sections, in order

1. **Summary**: the story in plain language, its business goal, who benefits.
2. **Players**: table `player | type (person / service / store / external) | role in this story | owned by / where documented`.
3. **Glossary**: table `term | plain-language meaning | maps to (code / data) | source link`, sorted alphabetically.
4. **Workflow**: the current workflow and, if the story changes it, the target workflow.
5. **Diagrams**: at least a context diagram of the players, a sequence diagram of the main flow, and an `erDiagram` when the story touches data.
6. **References**: every doc, source file and related story used.

## Skeleton

```markdown
# <STORY-ID> - <title>: context

## 1. Summary
## 2. Players
| player | type | role in this story | owned by / documented in |
## 3. Glossary
| term | meaning | maps to | source |
## 4. Workflow
### Today
### After this story
## 5. Diagrams
## 6. References
```
