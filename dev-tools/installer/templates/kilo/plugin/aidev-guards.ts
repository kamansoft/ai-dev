import type { Plugin } from "@kilocode/plugin"

const aidevGuards: Plugin = async ({ directory }) => ({
  "tool.execute.before": async (input, output) => {
    const child = Bun.spawn(
      ["python3", "ai-dev/hooks/aidev-guards.py", "--dialect", "plugin-json"],
      {
        cwd: directory,
        stdin: "pipe",
        stdout: "pipe",
        stderr: "pipe",
      },
    )
    child.stdin.write(
      JSON.stringify({
        tool: input.tool,
        args: output.args,
        cwd: directory,
      }),
    )
    child.stdin.end()
    const raw = await new Response(child.stdout).text()
    const exitCode = await child.exited
    if (exitCode !== 0) {
      throw new Error("ai-dev guard failed")
    }
    const decision = JSON.parse(raw) as { decision?: string; reason?: string }
    if (decision.decision === "deny") {
      throw new Error(decision.reason || "ai-dev guard denied this tool call")
    }
  },
})

export default { id: "aidev-guards", server: aidevGuards }
