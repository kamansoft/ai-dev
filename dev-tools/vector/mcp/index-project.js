'use strict';
// Drives mcp-qdrant over stdio: initialize, then tools/call index_codebase, then wait for the result.
const { spawn } = require('node:child_process');

// `--capabilities` lets bin/reindex.sh confirm that this image honours the exclusion list.
if (process.argv[2] === '--capabilities') {
  console.log('ignorePatterns');
  process.exit(0);
}
const [project, path] = process.argv.slice(2);
if (!project || !path) {
  console.error('usage: index-project <project> <container-path>');
  process.exit(2);
}
let ignorePatterns = [];
try {
  ignorePatterns = JSON.parse(process.env.INDEX_IGNORE_PATTERNS || '[]');
} catch {
  console.error('[index-project] ERROR: INDEX_IGNORE_PATTERNS is not a JSON array');
  process.exit(2);
}
const timeoutMs = Number(process.env.INDEX_TIMEOUT_MS || 30 * 60 * 1000);

const child = spawn('mcp-qdrant', ['--project', project], { stdio: ['pipe', 'pipe', 'inherit'] });
const send = (msg) => child.stdin.write(JSON.stringify(msg) + '\n');
const timer = setTimeout(() => fail(`timed out after ${timeoutMs} ms`), timeoutMs);

function fail(message) {
  console.error(`[index-project] ERROR: ${message}`);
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
      send({
        jsonrpc: '2.0',
        id: 2,
        method: 'tools/call',
        params: { name: 'index_codebase', arguments: { path, ignorePatterns } },
      });
    } else if (msg.id === 2) {
      clearTimeout(timer);
      if (msg.error) fail(JSON.stringify(msg.error));
      const text = (msg.result?.content || []).map((c) => c.text).join('\n');
      console.log(text);
      child.kill();
      process.exit(msg.result?.isError ? 1 : 0);
    }
  }
});
child.on('exit', (code) => {
  if (code) fail(`mcp-qdrant exited with code ${code}`);
});

send({
  jsonrpc: '2.0',
  id: 1,
  method: 'initialize',
  params: {
    protocolVersion: '2024-11-05',
    capabilities: {},
    clientInfo: { name: 'ai-dev-index-project', version: '1.0.0' },
  },
});
