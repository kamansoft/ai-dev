# Verification (implementation is done only after this)

Run everything in Docker (skill `aidev-local-env`). Use the repository's own commands; the profile decides which steps apply.

| Profile | Steps |
| --- | --- |
| `compose-app` | all of the steps below |
| `node`, `python`, `php`, `library` | steps 2, 3 and 6 (no running application: use a throwaway container with the toolchain, for example `docker compose run --rm --no-deps <service> <cmd>` or the repository's documented container) |
| `terraform`, `plain` | the repository's own validate or preview commands, and step 6 |

1. **Smoke test.** Ask once "Is the app running?" (`docker compose ps`). If not, start the shared stacks the project needs (`ai-dev/dev-tools/data/bin/up.sh` for a database) and then `ai-dev/dev-tools/core/bin/run.sh up` (skill `aidev-local-env`).
2. **Lint, typecheck, format check, tests**: story files only where the tool allows it, inside the container. All must pass; re-run after any fix. The commands come from the standards pack for the language (skill `aidev-coding-standards`, `Enforcement`) unless the repository defines its own.
3. **Quality gates** on the changed functions (skill `aidev-quality-gates`; TypeScript, NestJS and Python): `./ai-dev/dev-tools/workbench/bin/ub.sh gate --story <STORY-ID>` writes `logs/<date>-<STORY-ID>-quality.md`. Each changed function: CRAP < 10, no duplicate ≥ 0.8, no survived or uncovered mutant, or a logged reason. Exit 3 or 4 means a setup problem: report it, never the numbers. Problems in unchanged code are observations only.
4. **Standards review** of the diff against the pack and the reviewer checks of skill `aidev-ub-mode` (behaviour tests, boundary checks, no silenced type checker, no edit outside the plan's file list); log `file - rule - ok / deviation`.
5. **Request validation (HTTP services, mandatory for API changes).** Real requests (no placeholders) covering the whole story workflow, from inside Docker. Write the full request (full URL, method, all headers, whole body) and the full prettified response (status, headers, entire body, never truncated; see skill `aidev-acceptance-evidence`), a plain-language explanation and pass/fail per request into `logs/curl-validation.md`. It is a report: open it with players, concepts and a sequence diagram. Baselines, with the project's real ports from `local-dev/project.env`:
   ```bash
   docker compose exec -T <service> curl -i http://localhost:<port>/<health-path>
   ai-dev/dev-tools/core/bin/probe.sh sh -c 'curl -s http://localhost:<port>/<path> | jq'
   ```
   Fix any regression before continuing.
6. **Another environment (optional).** Only when the developer asks and gives the target: repeat the same coverage against that URL and append to the log. A bearer token is class B when it belongs to a test user (readable) but stays out of anything bound for a remote, and is captured in a variable rather than echoed. Anything else is class A: hand off.
7. **Final log entry:** the summary table (see logs.md), fixes made, and that the story is ready for review.

**Log everything you run.** Each step above gets its own log right after it runs (exact command, exit code, complete output). HTTP requests are logged with full URL, full payload and full response, prettified and never truncated (skill `aidev-document-writer`, "HTTP requests and responses").
