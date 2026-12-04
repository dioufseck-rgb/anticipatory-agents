/* Execute the report's actual embedded JavaScript against a minimal DOM double.
 * This checks data binding and interactions, not browser layout, CSS, or pixels.
 * Usage: node scripts/check_contact_report.js [path/to/contact-v0.8-report.html]
 */
"use strict";

const fs = require("fs");
const vm = require("vm");
const assert = require("assert/strict");
const path = require("path");

const reportPath = process.argv[2] || path.join(__dirname, "../contact-v0.8-report.html");
const html = fs.readFileSync(reportPath, "utf8");
const jsonMatch = html.match(/<script id="report-data" type="application\/json">([\s\S]*?)<\/script>/);
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert(jsonMatch && scripts.length === 1, "one embedded dataset and one executable script required");
assert(!/__DATA__|__COMPARISON_IMAGE__|__TRAJECTORY_IMAGE__|__FREEZE_HASH__/.test(html), "unexpanded template marker");
assert(!/<script[^>]+src=|<link[^>]+href=|<img[^>]+src="https?:/i.test(html), "external asset dependency");
const embeddedImages = [...html.matchAll(/<img\b[^>]*src="(data:image\/png;base64,[^"]+)"/g)];
assert.equal(embeddedImages.length, 2, "both exact-data figures must be embedded");
for (const match of embeddedImages) {
  const bytes = Buffer.from(match[1].split(",")[1], "base64");
  assert(bytes.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])), "invalid embedded PNG signature");
}

const data = JSON.parse(jsonMatch[1]);
const conditions = ["clean", "terrain", "body", "both"];
const policies = ["LLM", "residual_adaptive", "fixed_fast", "cautious_fixed", "current_truth_reference"];
const conditionLabels = {clean: "Clean", terrain: "Height error", body: "Movement error", both: "Both errors"};
assert.equal(data.cases.length, 4, "four declared cases required");
assert.equal(data.records.length, 20, "four cases times five controller records required");
assert.equal(new Set(data.records.map(r => `${r.scenario}/${r.label}`)).size, 20, "duplicate record key");
for (const scenario of conditions) {
  assert.equal(data.cases.filter(c => c.scenario === scenario).length, 1, "case missing or duplicated");
  for (const label of policies) {
    const record = data.records.find(r => r.scenario === scenario && r.label === label);
    assert(record && record.frames.length > 0, `missing replay ${scenario}/${label}`);
    assert(Array.isArray(record.checks), "checkpoint collection must be an array");
  }
}

class Element {
  constructor(tagName, attributes = {}) {
    this.tagName = tagName.toUpperCase();
    this.attributes = {...attributes};
    this.handlers = {};
    this.value = attributes.value || "";
    this.checked = false;
    this.disabled = false;
    this.dataset = {};
    this._text = "";
    this._html = "";
    if (attributes["data-example"]) this.dataset.example = attributes["data-example"];
  }
  set textContent(value) { this._text = String(value); }
  get textContent() { return this._text; }
  set innerHTML(value) { this._html = String(value); }
  get innerHTML() { return this._html; }
  setAttribute(key, value) { this.attributes[key] = String(value); }
  getAttribute(key) { return this.attributes[key]; }
  addEventListener(name, handler) { (this.handlers[name] ||= []).push(handler); }
  dispatch(name) { for (const handler of this.handlers[name] || []) handler({target: this}); }
}

function attributes(source) {
  return Object.fromEntries([...source.matchAll(/([\w-]+)="([^"]*)"/g)].map(m => [m[1], m[2]]));
}
const tags = [...html.matchAll(/<([a-z][a-z0-9]*)\b([^>]*)>/gi)];
const elements = {};
const examples = [];
for (const [, tag, raw] of tags) {
  const attrs = attributes(raw);
  if (attrs.id) {
    assert(!elements[attrs.id], "duplicate HTML ID: " + attrs.id);
    elements[attrs.id] = new Element(tag, attrs);
  }
  if (attrs["data-example"]) examples.push(new Element(tag, attrs));
}
for (const match of html.matchAll(/<select\b([^>]*)>([\s\S]*?)<\/select>/g)) {
  const attrs = attributes(match[1]);
  const options = [...match[2].matchAll(/<option\b([^>]*)>/g)];
  const selected = options.find(m => /\bselected\b/.test(m[1])) || options[0];
  assert(selected && elements[attrs.id], "select without ID or options");
  elements[attrs.id].value = attributes(selected[1]).value;
}
elements["report-data"].textContent = jsonMatch[1];
assert.deepEqual(examples.map(e => e.dataset.example).sort(), ["body", "cancel", "correct", "ground", "repair"]);

let intervalId = 0;
const intervals = new Map();
const setIntervalDouble = callback => { const id = ++intervalId; intervals.set(id, callback); return id; };
const clearIntervalDouble = id => intervals.delete(id);
const document = {
  getElementById(id) { assert(elements[id], "missing HTML element: " + id); return elements[id]; },
  querySelectorAll(selector) {
    assert.equal(selector, "[data-example]", "unsupported selector in minimal DOM harness");
    return examples;
  }
};
const window = {setInterval: setIntervalDouble, clearInterval: clearIntervalDouble};
const context = vm.createContext({document, window, setInterval: setIntervalDouble, clearInterval: clearIntervalDouble});
new vm.Script(scripts[0][1], {filename: reportPath + "#embedded-script"}).runInContext(context, {timeout: 10000});
const api = window.__CONTACT_REPORT__;
assert(api && typeof api.render === "function" && typeof api.contactValues === "function", "report API missing");

const computedIds = ["successMetric", "contactsMetric", "resultsTable", "resultStatement", "frameLabel", "terrainMap",
  "mapCaption", "badges", "timeValue", "biasValue", "expectedValue", "actualValue", "contactTrace", "modelDetails",
  "diagnostic", "checkpointTables", "labSvg", "labFacts", "labExplanation"];
function checkComputedText() {
  for (const id of computedIds) {
    const element = elements[id];
    assert(!/\b(?:NaN|undefined|Infinity)\b/.test(element.textContent + element.innerHTML), `invalid rendered value in ${id}`);
  }
}
function numericHeightLabels(svg) {
  return [...svg.matchAll(/<text\b[^>]*>([^<]*)<\/text>/g)]
    .map(m => m[1]).filter(value => /^-?\d+(?:\.\d+)?$/.test(value)).map(Number);
}
function expectedHeights(record, frame, truth) {
  const physical = data.cases.find(c => c.scenario === record.scenario);
  const heights = (truth ? physical.heights_mm : frame.terrain.heights_mm).map(row => row.slice());
  if (truth && ["terrain", "both"].includes(record.scenario)) {
    for (const [x, y] of physical.terrain_cells) heights[y][x] += physical.terrain_offset_mm;
  }
  const values = [];
  physical.grid.forEach((row, y) => [...row].forEach((cell, x) => { if (cell === ".") values.push(heights[y][x]); }));
  return values;
}
function verifyFrame(record, index) {
  const frame = record.frames[index];
  assert.equal(api.getFrame(), index);
  assert.equal(Number(elements.frameSlider.value), index);
  assert.equal(Number(elements.frameSlider.max), record.frames.length - 1);
  assert.equal(elements.frameLabel.textContent, `${index + 1} / ${record.frames.length}`);
  assert.equal(elements.previous.disabled, index === 0);
  assert.equal(elements.next.disabled, index === record.frames.length - 1);
  assert.equal(elements.timeValue.textContent, `${(frame.clock_ms / 1000).toFixed(3)} s`);
  assert.equal(elements.biasValue.textContent, `${Number(frame.body.vertical_bias_mm).toFixed(0)} mm`);
  const obs = frame.observation;
  const expected = obs && obs.expected_contact_ms !== undefined ? Number(obs.expected_contact_ms).toFixed(0) : "300";
  const actual = obs && obs.actual_contact_ms !== undefined && obs.actual_contact_ms !== null
    ? Number(obs.actual_contact_ms).toFixed(0) + " ms" : "—";
  assert.equal(elements.expectedValue.textContent, expected + " ms");
  assert.equal(elements.actualValue.textContent, actual);
  assert(elements.modelDetails.textContent.includes(`Current: ${frame.terrain.id} · ${frame.body.id}`));
  assert(elements.modelDetails.textContent.includes(`Plan: ${frame.plan.id} uses ${frame.plan.dependencies.terrain_model_id} · ${frame.plan.dependencies.body_model_id}`));
  assert(elements.modelDetails.textContent.includes(`Executed stride attempts: ${frame.attempted_moves}`));
  const next = frame.plan.commands[frame.cursor];
  if (next) {
    assert(elements.modelDetails.textContent.includes(`Next target: [${next.target.join(", ")}]`));
    assert(elements.modelDetails.textContent.includes(`Compiled vertical target u: ${next.target_delta_mm} mm`));
  }
  const stale = frame.plan.dependencies.terrain_model_id !== frame.terrain.id || frame.plan.dependencies.body_model_id !== frame.body.id;
  assert.equal(elements.badges.innerHTML.includes("Plan still uses older models"), stale, "stale-plan label mismatch");
  assert.equal(elements.badges.innerHTML.includes("Privileged information"), record.label === "current_truth_reference");
  assert.equal(elements.rationale.textContent, frame.rationale);
  if (frame.diagnostic) assert(elements.diagnostic.textContent.includes(frame.diagnostic.kind));
  else assert.equal(elements.diagnostic.textContent, "");
  assert.deepEqual(numericHeightLabels(elements.terrainMap.innerHTML), expectedHeights(record, frame, false), "owned height matrix mismatch");
  const contacts = record.frames.slice(0, index + 1).filter(f => f.action === "advance" && f.observation && f.observation.actual_contact_ms != null);
  assert.equal((elements.contactTrace.innerHTML.match(/<circle\b/g) || []).length, contacts.length, "trace contact count mismatch");
  checkComputedText();
  elements.truthToggle.checked = true;
  elements.truthToggle.dispatch("change");
  assert.deepEqual(numericHeightLabels(elements.terrainMap.innerHTML), expectedHeights(record, frame, true), "truth overlay height mismatch");
  assert(elements.mapCaption.textContent.includes("Evaluator overlay"));
  const c = data.cases.find(c => c.scenario === record.scenario);
  const bias = ["body", "both"].includes(c.scenario) && frame.attempted_moves >= c.body_change_move_index ? c.body_bias_mm : 0;
  assert(elements.modelDetails.textContent.includes(`Evaluator: current physical bias ${bias} mm`));
  assert.equal(api.getFrame(), index, "truth toggle changed playback position");
  checkComputedText();
  elements.truthToggle.checked = false;
  elements.truthToggle.dispatch("change");
}

const live = data.records.filter(r => r.label === "LLM");
assert.equal(elements.successMetric.textContent, `${live.filter(r => r.summary.success).length} / ${live.length}`);
assert.equal(Number(elements.contactsMetric.textContent), live.reduce((sum, r) => sum + r.summary.contact_count, 0));
assert.equal((elements.resultsTable.innerHTML.match(/<tr>/g) || []).length, 4);
for (const label of Object.values(conditionLabels)) assert(elements.resultsTable.innerHTML.includes(label));
let framesChecked = 0;
let checkpointsChecked = 0;
let branchRowsChecked = 0;
for (const record of data.records) {
  elements.caseSelect.value = record.scenario;
  elements.caseSelect.dispatch("change");
  elements.policySelect.value = record.label;
  elements.policySelect.dispatch("change");
  assert.equal(api.getFrame(), 0, "record change must reset playback");
  assert.equal(intervals.size, 0, "record change must stop playback");
  elements.previous.dispatch("click");
  assert.equal(api.getFrame(), 0, "previous must clamp at start");
  for (let index = 0; index < record.frames.length; index++) {
    elements.frameSlider.value = String(index);
    elements.frameSlider.dispatch("input");
    verifyFrame(record, index);
    framesChecked++;
  }
  const tables = elements.checkpointTables.innerHTML;
  assert.equal((tables.match(/<table>/g) || []).length, record.checks.length, "checkpoint table count mismatch");
  if (!record.checks.length) assert(tables.includes("No model-dependent replan"));
  else {
    const expectedRows = record.checks.reduce((sum, check) => sum + Object.keys(check.branches).length, 0);
    assert.equal((tables.match(/<tr><td>/g) || []).length, expectedRows, "checkpoint branch row count mismatch");
    for (const label of ["Current models + replan", "Prior terrain", "Prior body", "Both prior models", "Retained installed commands"])
      assert(tables.includes(label), "missing checkpoint branch label: " + label);
    checkpointsChecked += record.checks.length;
    branchRowsChecked += expectedRows;
  }
  elements.next.dispatch("click");
  assert.equal(api.getFrame(), record.frames.length - 1, "next must clamp at end");
  elements.play.dispatch("click");
  assert.equal(api.getFrame(), 0, "play must restart a completed record");
  assert.equal(Number(elements.frameSlider.value), 0, "play restart must immediately render the first frame");
  assert.equal(elements.play.textContent, "Pause");
  assert.equal(intervals.size, 1);
  let ticks = 0;
  while (intervals.size) {
    assert(ticks++ <= record.frames.length, "playback failed to terminate");
    for (const callback of [...intervals.values()]) callback();
  }
  assert.equal(api.getFrame(), record.frames.length - 1);
  assert.equal(elements.play.textContent, "Play");
  elements.play.dispatch("click");
  elements.play.dispatch("click");
  assert.equal(intervals.size, 0, "manual pause must clear playback timer");
  elements.play.dispatch("click");
  elements.frameSlider.value = "0";
  elements.frameSlider.dispatch("input");
  assert.equal(intervals.size, 0, "moving slider must stop playback");
  elements.play.dispatch("click");
  elements.policySelect.dispatch("change");
  assert.equal(intervals.size, 0, "changing record must stop playback");
  api.setFrame(-50);
  assert.equal(api.getFrame(), 0, "negative frame must clamp");
  api.setFrame(record.frames.length + 50);
  assert.equal(api.getFrame(), record.frames.length - 1, "oversized frame must clamp");
}

// Round-to-even fixtures cover both parity branches, including negative ties.
const roundingCases = [[0.5, 0], [1.5, 2], [2.5, 2], [3.5, 4], [4.49, 4], [4.51, 5], [-0.5, 0], [-1.5, -2], [-2.5, -2]];
for (const [input, expected] of roundingCases) {
  const actual = vm.runInContext(`roundEven(${input})`, context);
  assert.equal(actual, expected, `half-even rounding mismatch at ${input}`);
}
const examplesExpected = {
  correct: {values: [16, 16, 0, 0], error: 0, contact: 300, elapsed: 528, recovery: false},
  ground: {values: [16, 8, 0, 0], error: 40, contact: 340, elapsed: 1128, recovery: true},
  body: {values: [16, 16, 0, 8], error: 40, contact: 340, elapsed: 1128, recovery: true},
  cancel: {values: [16, 24, 0, 8], error: 0, contact: 300, elapsed: 528, recovery: false},
  repair: {values: [8, 8, 8, 8], error: 0, contact: 300, elapsed: 400, recovery: false}
};
for (const button of examples) {
  elements.gaitSelect.value = "fast";
  button.dispatch("click");
  const expected = examplesExpected[button.dataset.example];
  assert.deepEqual(["dhat", "dtrue", "bhat", "btrue"].map(id => Number(elements[id].value)), expected.values);
  const actual = api.lab();
  for (const field of ["error", "contact", "elapsed", "recovery"]) assert.equal(actual[field], expected[field], `lab example ${button.dataset.example}: ${field}`);
  assert.equal(actual.outside, false);
  assert(elements.labFacts.innerHTML.includes(`${expected.contact} ms`));
  checkComputedText();
}

let equationChecks = 0;
for (const gait of ["fast", "cautious"]) {
  const base = gait === "fast" ? 400 : 700;
  const support = gait === "fast" ? 20 : 120;
  // Integer commands produce exact half-integer squared terms; independently
  // derive the even tie using integer arithmetic rather than the UI function.
  for (let u = -40; u <= 56; u++) {
    const square = u * u;
    const half = Math.floor(square / 2);
    const rounded = square % 2 === 0 ? half : half + (half % 2);
    for (const residual of [-125, -120, -25, -20, 0, 20, 25, 120, 125]) {
      const actual = api.contactValues(u, u - residual / 5, 0, 0, gait);
      const contact = 300 + residual;
      const duration = base + rounded;
      const outside = contact < 0 || contact > duration;
      const recover = outside || Math.abs(residual) > support;
      assert(Math.abs(actual.error - residual) < 1e-9, "contact equation residual mismatch");
      assert.equal(actual.duration, duration, "stride duration mismatch");
      assert.equal(actual.window, support, "support window mismatch");
      assert.equal(actual.outside, outside, "stroke boundary mismatch");
      assert.equal(actual.recovery, recover, "recovery boundary mismatch");
      assert.equal(actual.elapsed, duration + (recover ? 600 : 0), "recovery time mismatch");
      equationChecks++;
    }
  }
}

elements.gaitSelect.value = "cautious";
examples.find(button => button.dataset.example === "ground").dispatch("click");
const cautious = api.lab();
assert.equal(cautious.error, 40);
assert.equal(cautious.recovery, false);
assert.equal(cautious.elapsed, 828);
assert(elements.labExplanation.textContent.includes("prediction is still wrong"));
elements.dhat.value = "-24";
elements.dtrue.value = "40";
elements.bhat.value = "16";
elements.btrue.value = "-16";
elements.dtrue.dispatch("input");
assert(api.lab().outside, "negative-time contact must be outside modeled stroke");
assert(elements.labFacts.innerHTML.includes("Outside stroke"));
assert(elements.labExplanation.textContent.includes("stationary failed attempt"));
checkComputedText();

const result = {
  successful: true,
  records_checked: data.records.length,
  frames_checked: framesChecked,
  truth_overlays_checked: framesChecked,
  checkpoints_checked: checkpointsChecked,
  checkpoint_branch_rows_checked: branchRowsChecked,
  lab_examples_checked: examples.length,
  half_even_rounding_cases_checked: roundingCases.length,
  independent_contact_equation_checks: equationChecks,
  unique_html_ids: Object.keys(elements).length,
  embedded_png_figures: embeddedImages.length,
  external_asset_dependencies: 0,
  controls_checked: ["both selectors", "every frame slider value", "previous/start clamp", "next/end clamp",
    "play/end restart", "manual pause", "slider pauses playback", "record change pauses playback", "out-of-range frame clamp",
    "truth overlay", "five lab example buttons", "lab sliders", "gait support windows"],
  method: "Actual embedded JavaScript compiled and executed in Node vm against a minimal DOM test double; exact data and equation checks.",
  browser_layout_css_or_visual_rendering_checked: false
};
process.stdout.write(JSON.stringify(result, null, 2) + "\n");
