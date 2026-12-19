# Secrets: classes and hand-off

Two classes decide what an agent may do. The rule never changes with the environment (local or remote).

| Class | What | Agent may |
| --- | --- | --- |
| **A: infrastructure and service access** | key and certificate files (`.pem`, `.key`, `.p12`), `~/.aws`, `~/.ssh`, GitHub tokens, package registry tokens (`.npmrc`), cloud keys, private keys, Terraform variable and state files (`*.tfvars`, `*.tfstate`), `ai-dev/dev-tools/data/env/data.env`, `local-dev/env/**` (including the generated `database.env`), `local-dev/tmp/**`, `local-dev/logs/**`, `local-dev/backup/**`, the MCP user config, repository `.env` values of secret keys | **Never read, print, copy, move or edit.** Hand off (below). |
| **B: application-level test credentials** | development test-user tokens and passwords, test-user CSVs | Read and use in local requests. Capture tokens in a variable, do not echo them, mask them in shared reports, never put them in anything bound for a remote (pull request text, commits). |
| **C: metadata** | `local-dev/project.env`, `local-dev/README.md`, ports, hostnames, names | Read freely. |

## A repository `.env`

Never open it raw. Use the safe viewer, which shows key names and non-secret values and masks secret-named keys (`*TOKEN*`, `*SECRET*`, `*PASSWORD*`, `*KEY*`, `*CREDENTIAL*`) and values that look like credentials:

`ai-dev/dev-tools/core/bin/env-view.sh [file]`

If the developer's editor selection puts a secret in the conversation, say so at once, do not repeat it, and tell them to rotate it.

## Hand-off template (when a secret value or setting is needed)

> I need `<VAR>` to be set for `<why>`. I will not read it. Please check it yourself:
> `<command that checks without printing, e.g. grep -c '^VAR=.' path>`
> and, if it is missing, add it with: `<exact command or step>`. Tell me only what you want to share (for example "set" or "missing").

Provide commands for the developer to run; do not run commands that print or modify class A values, even locally. CLI tools that already carry their own login need no token from you.

## Output that prints secrets (avoid; the guard hook blocks most of it)

`env`, `printenv`, `echo $VAR` of a secret variable, `docker inspect` with environment output, `docker exec <c> printenv`, `docker compose config` without `--quiet` (it expands `env_file` values, including the database password), `gh auth token`, and `ai-dev/dev-tools/vector/bin/mcp-register.sh` (it opens the MCP user config, which can hold other servers' credentials: the developer runs it). Use `docker compose ps` for container state and `docker compose config --quiet` to validate.

## If a secret was exposed

Stop, say which kind (never the value), and tell the developer to rotate it. Record only that it happened, never the value, in the story's notes.
