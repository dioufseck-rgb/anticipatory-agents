/* Execute the report's actual UI script against a small DOM test double.
 * Checks data binding and controls, not browser layout, CSS or rendering.
 */
"use strict";
const fs = require("fs");
const vm = require("vm");
const assert = require("assert/strict");
const path = require("path");

const reportPath = process.argv[2] || path.join(__dirname, "../navigation-v0.7-report.html");
const html = fs.readFileSync(reportPath, "utf8");
const jsonMatch = html.match(/<script id="report-data" type="application\/json">([\s\S]*?)<\/script>/);
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert(jsonMatch && scripts.length === 1, "one embedded dataset and one executable script required");
const data = JSON.parse(jsonMatch[1]);
const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
assert.equal(new Set(ids).size, ids.length, "duplicate HTML IDs");
assert(!/<script[^>]+src=|<link[^>]+href=|<img[^>]+src="https?:/i.test(html), "external asset dependency");

class Element {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.attributes = {};
    this.handlers = {}; this.textContent = ""; this.value = "0";
    this.scrollHeight = 0;
  }
  setAttribute(key, value) { this.attributes[key] = String(value); }
  append(...items) { this.children.push(...items); this.scrollHeight = this.children.length; }
  replaceChildren(...items) { this.children = items; this.scrollHeight = items.length; }
  addEventListener(name, handler) { (this.handlers[name] ||= []).push(handler); }
  dispatch(name) { for (const handler of this.handlers[name] || []) handler(); }
}
const elements = Object.fromEntries(ids.map(id => [id, new Element(id)]));
elements["report-data"].textContent = jsonMatch[1];
let intervalId = 0;
const intervals = new Map();
const document = new Element("document");
Object.assign(document, {
  hidden: false,
  getElementById(id) { assert(elements[id], "missing HTML element: " + id); return elements[id]; },
  createElement(name) { return new Element(name); },
  createElementNS(namespace, name) { assert.equal(namespace, "http://www.w3.org/2000/svg"); return new Element(name); }
});
const window = {
  setInterval(fn) { const id = ++intervalId; intervals.set(id, fn); return id; },
  clearInterval(id) { intervals.delete(id); }
};
vm.runInNewContext(scripts[0][1], {document, window}, {timeout: 10000});
assert.equal(elements["case-select"].children.length, data.cases.length);
let frames = 0;
for (let index = 0; index < data.cases.length; index++) {
  const item = data.cases[index];
  elements["case-select"].value = String(index);
  elements["case-select"].dispatch("change");
  assert.equal(Number(elements["tick-range"].value), 0);
  assert.equal(Number(elements["tick-range"].max), item.frames.length - 1);
  elements.previous.dispatch("click");
  assert.equal(Number(elements["tick-range"].value), 0, "previous must clamp at start");
  for (const frame of item.frames) {
    elements["tick-range"].value = String(frame.tick);
    elements["tick-range"].dispatch("input");
    assert.equal(elements["tick-label"].textContent, `${frame.tick} / ${item.frames.length-1}`);
    assert.equal(elements["map-value"].textContent, frame.map_model_id);
    assert.equal(elements["position-value"].textContent,
                 `[${frame.position.join(", ")}] → goal [${item.case.goal.join(", ")}]`);
    assert(elements["execution-value"].textContent.includes(`${frame.quarter_turns*90}°`));
    assert(elements["actual-map"].children.length > frame.actual_grid.length * frame.actual_grid[0].length);
    assert(elements["owned-map"].children.length > frame.owned_grid.length * frame.owned_grid[0].length);
    frames++;
  }
  elements.next.dispatch("click");
  assert.equal(Number(elements["tick-range"].value), item.frames.length-1, "next must clamp at end");
  elements.play.dispatch("click");
  assert.equal(Number(elements["tick-range"].value), 0, "play restarts a finished case");
  let turns = 0;
  while (intervals.size) {
    assert(turns++ <= item.frames.length, "playback failed to terminate");
    for (const callback of [...intervals.values()]) callback();
  }
  assert.equal(Number(elements["tick-range"].value), item.frames.length-1);
  assert.equal(elements.play.textContent, "Play");
  assert.equal(elements.play.attributes["aria-pressed"], "false");
  elements.play.dispatch("click");
  document.hidden = true; document.dispatch("visibilitychange");
  assert.equal(intervals.size, 0, "hidden document must stop playback");
  document.hidden = false;
}
const result = {successful: true, cases_checked: data.cases.length, frames_checked: frames,
  unique_html_ids: ids.length, external_dependencies: 0,
  controls_checked: ["case selector", "tick slider", "previous/start clamp", "next/end clamp",
                     "playback and end restart", "pause on hidden document"],
  method: "Actual embedded JavaScript executed against a minimal DOM test double in Node vm.",
  browser_layout_css_or_rendering_checked: false};
process.stdout.write(JSON.stringify(result, null, 2) + "\n");
