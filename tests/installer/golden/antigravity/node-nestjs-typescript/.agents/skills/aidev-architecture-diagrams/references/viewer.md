# The interactive viewer (not wired)

uml-viewer also has a desktop window (Quil/AWT) with these features:

- drill-down to source;
- CRAP and mutation colours;
- proposals;
- a mailbox (`.uml-viewer/to-agent.edn`, `to-viewer.edn`) that wakes a **Grok companion in tmux, started with `--yolo --trust`**.

It is **not** part of the ai-dev kit:

- the companion bypasses the guards;
- `get-uml-viewer` edits the tracked `.gitignore` and writes `./uml` into the repository;
- uml-viewer declares no licence.

Diagrams for documents come from the IR (this skill). If the developer wants the window later, it would run inside a noVNC container,
with no companion. An agent would handle mailbox commands only when the developer asks. That needs its own plan.
