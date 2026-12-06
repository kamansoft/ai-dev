'use strict';
// mcp-call <server> <project> --list | <tool> '<json-arguments>'
// Starts mcp-<server> --project <project> over stdio, performs the MCP handshake, then lists its tools (with their input schemas, as
// JSON) or calls one tool and prints the text of the result. Exit code 1 when the tool reports an error. Used to check the servers
// from the host without an editor (bin/call.sh) and by the test suite.
const { spawn } = require('node:child_process');

const [server, project, tool, rawArgs] = process.argv.slice(2);
if (!server || !project || !tool) {
  console.error("usage: mcp-call <qdrant|better-qdrant|aperio> <project> --list | <tool> '<json-arguments>'");
  process.exit(2);
}
let args = {};
try {
  args = rawArgs ? JSON.parse(rawArgs) : {};
} catch {
  console.error('[mcp-call] ERROR: the arguments are not valid JSON');
  process.exit(2);
}
const timeoutMs = Number(process.env.MCP_CALL_TIMEOUT_MS || 10 * 60 * 1000);

const child = spawn(`mcp-${server}`, ['--project', project], { stdio: ['pipe', 'pipe', 'inherit'] });
const send = (msg) => child.stdin.write(JSON.stringify(msg) + '\n');
const timer = setTimeout(() => fail(`timed out after ${timeoutMs} ms`), timeoutMs);

function fail(message) {
  console.error(`[mcp-call] ERROR: ${message}`);
  child.kill();
  process.exit(1);
}

let buffer = '';
child.stdout.on('data', (chunk) => {
  buffer += chunk;
  let nl;
  while ((nl = buffer.indexOf('\n')) >= 0) {
    const line = buffer.slice(0, nl).trim();
    buffer = buffer.slice(nl + 1);
    if (!line) continue;
    let msg;
    try {
      msg = JSON.parse(line);
    } catch {
      continue;
    }
    if (msg.id === 1) {
      send({ jsonrpc: '2.0', method: 'notifications/initialized' });
      if (tool === '--list') send({ jsonrpc: '2.0', id: 2, method: 'tools/list', params: {} });
      else send({ jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: tool, arguments: args } });
    } else if (msg.id === 2) {
      clearTimeout(timer);
      if (msg.error) fail(JSON.stringify(msg.error));
      if (tool === '--list') {
        console.log(JSON.stringify((msg.result?.tools || []).map((t) => ({ name: t.name, inputSchema: t.inputSchema }))));
        child.kill();
        process.exit(0);
      }
      console.log((msg.result?.content || []).map((c) => c.text).join('\n'));
      child.kill();
      process.exit(msg.result?.isError ? 1 : 0);
    }
  }
});
child.on('exit', (code) => {
  if (code) fail(`mcp-${server} exited with code ${code}`);
});

send({
  jsonrpc: '2.0',
  id: 1,
  method: 'initialize',
  params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'ai-dev-mcp-call', version: '1.0.0' } },
});
