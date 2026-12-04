#!/usr/bin/env node
// Check embedded data and execute every selector/cursor state with a minimal DOM.
// This validates data/interaction code, not a browser's CSS layout engine.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '..');
const file = path.join(root, 'reports/thermal-v0.10.html');
const html = fs.readFileSync(file, 'utf8');
assert(!html.includes('@@'), 'Unreplaced template marker');
assert(!/<script[^>]+src=/i.test(html), 'External script dependency');
assert(!/<link[^>]+href=/i.test(html), 'External stylesheet dependency');
const payload = html.match(/<script id="report-data" type="application\/json">([\s\S]*?)<\/script>/);
assert(payload, 'Missing embedded JSON');
const data = JSON.parse(payload[1]);
assert.equal(data.runs.length, 20);
const summary = JSON.parse(fs.readFileSync(path.join(root, 'results-v0.10/thermal/summary.json')));
for (const row of data.runs) {
  const original = summary.runs.find(r => r.scenario === row.scenario && r.controller === row.controller);
  assert(original, 'Unexpected report run');
  assert.deepEqual(row.summary, original.summary, 'Report summary differs from verified experiment');
  assert.equal(row.observations.length, 24);
}
const nodes = new Map();
function node(id) {
  if (!nodes.has(id)) nodes.set(id, {id, innerHTML:'', textContent:'', value:id==='cursor'?'10':'',
    listeners:{}, addEventListener(event, fn) {this.listeners[event]=fn;}});
  return nodes.get(id);
}
node('report-data').textContent = payload[1];
const buttons = data.scenarios.map(s => ({dataset:{scenario:s}, attributes:{}, listeners:{},
  classList:{toggle(){}}, setAttribute(k,v){this.attributes[k]=v;},
  addEventListener(event,fn){this.listeners[event]=fn;}}));
const document = {getElementById:node, querySelectorAll(selector){
  assert.equal(selector,'#conditions button'); return buttons;
}};
const blocks = [...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
assert.equal(blocks.length,2);
const sandbox = {document, console};
vm.createContext(sandbox);
vm.runInContext(blocks[1],sandbox,{timeout:3000});
assert.equal((node('resultsTable').innerHTML.match(/<tr\b/g)||[]).length,20);
assert.equal((node('conditions').innerHTML.match(/<button\b/g)||[]).length,4);
let states=0;
for (const button of buttons) {
  button.listeners.click();
  const selected=data.runs.find(r=>r.scenario===button.dataset.scenario&&r.controller==='fresh_llm');
  assert(node('decisionHeading').textContent.includes(data.names[button.dataset.scenario]));
  assert.equal((node('decisions').innerHTML.match(/<article\b/g)||[]).length,selected.decisions.length);
  for(let clock=0;clock<=24;clock++) {
    node('cursor').value=String(clock);
    node('cursor').listeners.input();
    const chart=node('temperatureChart').innerHTML;
    assert(chart.includes('<svg')&&chart.includes('</svg>'));
    assert(!/NaN|Infinity|undefined/.test(chart));
    const temperature=clock?selected.observations[clock-1].temperature_after_c:data.task.initial_temperature_c;
    assert(node('pointDetails').innerHTML.includes(temperature.toFixed(2)+' °C'));
    assert(node('cursorTime').textContent.includes(String(clock*10)+' minutes'));
    states++;
  }
}
const images=[...html.matchAll(/<img src="data:image\/png;base64,([^"]+)"/g)];
assert.equal(images.length,2);
for(const match of images){
  const bytes=Buffer.from(match[1],'base64');
  assert.equal(bytes.subarray(0,8).toString('hex'),'89504e470d0a1a0a');
  assert(bytes.length>10000);
}
const result={passed:true, report:'reports/thermal-v0.10.html', embedded_runs:20,
  condition_cursor_states_checked:states, embedded_figures:2, source_summaries_match:true,
  javascript_executed:true, external_dependencies:0,
  scope:'JSON/source correspondence and all condition/cursor states under a minimal DOM; PNG figures receive a separate visual inspection.'};
fs.writeFileSync(path.join(root,'validation/v010-report-validation.json'),JSON.stringify(result,null,2)+'\n');
console.log(JSON.stringify(result,null,2));
