import { Plugin } from "@opencode/plugin"

interface GuardDecision {
  decision?: string
  reason?: string
}

function guardArguments(action: string, resources: readonly string[]): Record<string, string> {
  const resource = resources[0] || ""
  if (action === "shell") {
    return { command: resource }
  }
  if (action === "edit" || action === "read") {
    return { path: resource }
  }
  return { resource }
}

async function evaluateGuard(
  payload: Record<string, unknown>,
  cwd: string,
): Promise<GuardDecision> {
  const child = Bun.spawn(
    ["python3", "ai-dev/hooks/aidev-guards.py", "--dialect", "plugin-json"],
    {
      cwd,
      stdin: "pipe",
      stdout: "pipe",
      stderr: "pipe",
    },
  )
  child.stdin.write(JSON.stringify(payload))
  child.stdin.end()
  const raw = await new Response(child.stdout).text()
  const exitCode = await child.exited
  if (exitCode !== 0) {
    return { decision: "deny", reason: "ai-dev guard failed" }
  }
  try {
    return JSON.parse(raw) as GuardDecision
  } catch {
    return { decision: "deny", reason: "ai-dev guard returned invalid output" }
  }
}

export default Plugin.define({
  id: "aidev-guards",
  setup: async (ctx) => {
    await ctx.permission.hook("evaluate", async (event) => {
      const payload = {
        tool: event.action,
        args: guardArguments(event.action, event.resources),
        cwd: ctx.location.directory,
      }
      const decision = await evaluateGuard(payload, ctx.location.directory)
      if (decision.decision === "deny") {
        event.effect = "deny"
        event.message = decision.reason || "ai-dev guard denied this tool call"
      }
    })
  },
})
