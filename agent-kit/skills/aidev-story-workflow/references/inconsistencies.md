# Handling inconsistencies

If a request or plan conflicts with the docs, **do not implement**. Create
`ai-dev/projects-dev-notes/<project>/<STORY-ID>/inconsistency-<slug>.md` containing:

1. The conflict, quoting or linking the exact doc and requirement passages that disagree.
2. At least one Mermaid diagram of the divergence (documented vs requested behavior).
3. At least two resolution options with trade-offs, and a recommendation.

Then wait for an explicit decision. The file follows the artifact standard (skill `aidev-document-writer`): it explains the players and concepts involved so a reader with no context can decide.

Not an inconsistency: the repository's own `docs/` describe the team-wide setup (plain `docker compose`); on this machine the ai-dev launchers (`run.sh`, `probe.sh`, `dgit.sh`) wrap those commands. Do not edit `docs/` for that or log it as a conflict.

Standard vs existing repository pattern: see the precedence rule in skill `aidev-coding-standards`; raise an inconsistency only when the result would match neither.
