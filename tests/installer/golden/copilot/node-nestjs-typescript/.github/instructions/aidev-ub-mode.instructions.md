---
applyTo: "**/*.{ts,tsx,js,jsx,mjs,cjs,py}"
---
# ub-mode - the rules most often broken

Full method: skill `aidev-ub-mode`. Gates: skill `aidev-quality-gates`. The golden rules and the language pack win when they disagree.

- **Never touch code unrelated to the current task.** What you notice elsewhere goes into the story log as an observation.
- Write the failing test first and see it fail for the expected reason; then make the smallest change that passes.
- Test behaviour the way the caller sees it. A test that would pass if the function returned nothing is not a test.
- Check outside data where it enters (DTO validation, schema, client parsing) and trust it inside; business decisions are pure functions.
- Do not silence the type checker (`@ts-ignore`, `any`, `!`, `# type: ignore`). A guard that only hides a crash is not a fix.
- One decision lives in one place; do not copy a rule into a second layer.
- Changed functions: CRAP < 10, no duplicate ≥ 0.8, no surviving or uncovered mutant without a logged reason (`ub.sh gate`).
- Small commits; the body says why, what changed, and how it was proved. Ask before every push; never merge.
