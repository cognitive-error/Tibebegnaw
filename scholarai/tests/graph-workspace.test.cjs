const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const context = vm.createContext({});
vm.runInContext(fs.readFileSync("app/static/js/graph-style.js", "utf8"), context);
test("all mode preserves all types", () => {
  assert.equal(context.researchGraphModeAllows({type:"concept"}, "all"), true);
});
test("gap and hypothesis modes separate evidence from drafts", () => {
  assert.equal(context.researchGraphModeAllows({type:"research_gap"}, "gaps"), true);
  assert.equal(context.researchGraphModeAllows({type:"hypothesis"}, "hypothesis"), true);
  assert.equal(context.researchGraphModeAllows({type:"paper"}, "hypothesis"), false);
});
test("citation mode only includes papers", () => {
  assert.equal(context.researchGraphModeAllows({type:"paper"}, "citations"), true);
  assert.equal(context.researchGraphModeAllows({type:"claim"}, "citations"), false);
});
