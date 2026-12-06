# Attack the premise

Trigger: **two fixes that share one premise fail the same gate** (the same test, lint rule, gate row or request case).

1. Stop. Do not start a third fix.
2. Write the premise in one sentence in a log entry. Example: "the import job assumes the catalogue is loaded before the prices".
3. Count the actors that hold that assumption (functions, services, tests, data) and list them.
4. Remove the assumption: change the design so the premise is no longer needed. If that is outside the approved plan, **stop and
   ask** the developer with the log entry. Write an inconsistency file when the documentation disagrees (skill
   `aidev-story-workflow`).
5. Only then start the next fix, and log which premise it no longer depends on.

Repeated failures on one gate mean the mental model is wrong, not the detail. A third fix on the same premise usually adds a guard
that hides the crash, which ub-mode forbids.
