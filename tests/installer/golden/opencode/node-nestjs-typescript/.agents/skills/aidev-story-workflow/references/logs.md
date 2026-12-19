# Logs

After **every** action (code change, decision, experiment, blocker, verification) create a log file immediately:

`ai-dev/projects-dev-notes/<project>/<STORY-ID>/logs/YYYY-MM-DD-HHMM-<STORY-ID>-<slug>.md` (24 h local time, zero-padded; subtasks mirror this under `subtasks/<SUBTASK-ID>/logs/`).

Each log states:

- **What changed** and which files.
- **Why.**
- **Deviations** from the plan (or "none").
- **Current state:** in progress / blocked / done.
- **Next steps.**
- **Context:** a line or short block naming the players and concepts the action touched, each defined briefly or linked to `CONTEXT.md` / a doc. Add a diagram only when it makes a decision or blocker clearer.

Logs stay short but must be readable alone. Reports stored under `logs/` (`curl-validation.md`, acceptance reports) are not logs: they follow the full artifact standard including diagrams (skill `aidev-acceptance-evidence`).

Verification summary table for the final log:

| Check | Result |
| --- | --- |
| Code change applied | yes / no |
| Unit tests | X/Y passed |
| Lint / typecheck / format | pass / fail |
| CRAP (changed functions) | all < 10 / n over (with reasons) / not applicable |
| Duplication ≥ 0.8 (changed functions) | none / n pairs (with reasons) / not applicable |
| Mutation killed / survived / uncovered (changed functions) | k / s / u / not applicable |
| Request validation (HTTP services) | pass / fail / not applicable |
| Docker verification | pass / fail |
| Standards review | deviations: N |

Never put secret values in a log. Record commit hashes after each commit.
