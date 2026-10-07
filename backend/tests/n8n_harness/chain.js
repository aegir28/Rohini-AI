// A deterministic stand-in for n8n that runs the COMMITTED workflow JSON (n8n/workflows/*.json): the real Code nodes
// of 00 Master (Build begin call, Evaluate condition, Build finish call), 10 Run stage and 05 Signed backend call, wired
// through their Execute Workflow nodes exactly as the files connect them. The only things replaced are n8n's own
// runtime: `$json`, `$input`, `$('Node')`, `$vars`, `$execution` and `this.helpers.httpRequest`, which RECORDS the request
// (method, url, headers, the body as the exact string passed) instead of sending it. A python test then replays each
// recorded request against the real backend verification.
//
// usage: node chain.js '<scenario json>'
//   scenario = { start: "begin" | "stage" | "skip" | "finish" | "direct05", workflows: <dir>, secret, base,
//                run_id, stage_id?, descriptor?, input? , http_status? }
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const sc = JSON.parse(process.argv[2]);
const dir = sc.workflows;
const flows = {};
for (const f of fs.readdirSync(dir)) {
  if (!f.endsWith('.json')) continue;
  const w = JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
  flows[w.id] = w;
}
const captured = [];
const executed = [];
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;

function nodeProxy(results, name) {
  const out = results[name];
  return {
    isExecuted: out !== undefined,
    first: () => (out && out[0]) || undefined,
    last: () => (out && out[out.length - 1]) || undefined,
    all: () => out || [],
    item: out && out[0],
  };
}

async function runCode(node, items, results, wfId) {
  const code = node.parameters.jsCode;
  const first = items[0] || { json: {} };
  const helpers = {
    httpRequest: async (opts) => {
      captured.push({
        workflow: wfId,
        node: node.name,
        method: opts.method,
        url: opts.url,
        headers: opts.headers || {},
        body: opts.body === undefined ? null : opts.body,
        body_type: opts.body === undefined ? 'none' : typeof opts.body,
      });
      const status = sc.http_status || 200;
      if (status >= 400) {
        const e = new Error('Request failed');
        // n8n's helpers.httpRequest rejects with an AxiosError (`status`, no httpCode); other shapes for older builds
        const shape = sc.err_shape || 'axios';
        if (shape === 'axios') { e.name = 'AxiosError'; e.status = status; }
        else if (shape === 'httpCode') e.httpCode = String(status);
        else if (shape === 'response') e.response = { status };
        throw e;
      }
      return { schema_version: 'stage_result.v1', run_id: sc.run_id, status: 'ok', counts: {}, flags: {} };
    },
  };
  const fn = new AsyncFunction(
    '$json', '$input', '$', '$vars', '$env', '$execution', '$workflow', 'require', code,
  );
  const out = await fn.call(
    { helpers },
    first.json,
    { first: () => items[0], all: () => items, item: items[0] },
    (name) => nodeProxy(results, name),
    { ADVISORAI_N8N_HMAC_SECRET: sc.secret, ADVISORAI_API_BASE_URL: sc.base, ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS: '300' },
    {},
    { id: sc.execution_id || '4711' },
    { id: wfId },
    require,
  );
  return out;
}

async function runWorkflow(wfId, items, entry) {
  const wf = flows[wfId];
  if (!wf) throw new Error('unknown workflow ' + wfId);
  const results = Object.assign({}, entry && entry.results);
  results['Verify signature'] = results['Verify signature'] || [{ json: { run_id: sc.run_id } }];
  executed.push(wfId);
  const byName = Object.fromEntries(wf.nodes.map((n) => [n.name, n]));
  let name = (entry && entry.start) || wf.nodes.find((n) => n.type.endsWith('executeWorkflowTrigger')).name;
  let cur = items;
  while (name) {
    const node = byName[name];
    if (node.type.endsWith('executeWorkflowTrigger')) {
      // inputSource "passthrough": the items arrive unchanged
    } else if (node.type.endsWith('.code')) {
      cur = await runCode(node, cur, results, wfId);
    } else if (node.type.endsWith('.executeWorkflow')) {
      const target = node.parameters.workflowId.value;
      cur = await runWorkflow(target, cur);
    } else {
      throw new Error('node type not emulated: ' + node.type + ' (' + name + ')');
    }
    results[name] = cur;
    if (entry && entry.stop === name) return cur;
    const next = ((wf.connections[name] || {}).main || [[]])[0];
    name = next && next[0] ? next[0].node : null;
  }
  return cur;
}

(async () => {
  let output;
  const master = 'advisorai-master';
  if (sc.start === 'direct05') {
    output = await runWorkflow('advisorai-signed-call', [{ json: sc.input }]);
  } else if (sc.start === 'begin') {
    output = await runWorkflow(master, [{ json: {} }], { start: 'Build begin call', stop: 'Begin run' });
  } else if (sc.start === 'finish') {
    output = await runWorkflow(master, [{ json: {} }], { start: 'Build finish call', stop: 'Finish run' });
  } else if (sc.start === 'stage' || sc.start === 'skip') {
    // the master: "Evaluate condition" turns the stage descriptor into the call; the Switch then runs or skips it
    const d = Object.assign({ run_id: sc.run_id, id: sc.stage_id, kind: 'single', retries: 2, backoff_seconds: 5, timeout_seconds: 180 }, sc.descriptor || {});
    const ev = await runWorkflow(master, [{ json: d }], { start: 'Evaluate condition', stop: 'Evaluate condition' });
    const action = ev[0].json.action;
    if (sc.start === 'stage' && action !== 'run') throw new Error('expected action run, got ' + action);
    if (sc.start === 'skip' && action !== 'skip') throw new Error('expected action skip, got ' + action);
    const nodeName = action === 'run' ? 'Run stage' : 'Skip stage';
    const mwf = flows[master];
    const target = mwf.nodes.find((n) => n.name === nodeName).parameters.workflowId.value;
    output = await runWorkflow(target, ev);
  } else {
    throw new Error('unknown start ' + sc.start);
  }
  process.stdout.write(JSON.stringify({ captured, executed, output }));
})().catch((e) => {
  process.stdout.write(JSON.stringify({ error: String(e && e.stack || e), captured, executed }));
  process.exit(0);
});
