// Runs a save's page and each option with the game's own deploy/scene.js, util.js and
// navigator.js, the page UI stubbed out. Usage: node game.js <dir with the three files>
// Reads {scenes: {name: text}, save: {...}} on stdin; writes JSON results on stdout.
const vm = require("vm"), fs = require("fs");
const dir = process.argv[2];
const input = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { console, JSON, Math, Date, Object, Array, String, Number, isNaN, parseFloat, parseInt };
vm.createContext(ctx);
for (const f of ["util.js", "navigator.js", "scene.js"]) {
  vm.runInContext(fs.readFileSync(`${dir}/${f}`, "utf8"), ctx, { filename: f });
}
vm.runInContext(`
var window = this; var stats = {}; var isWeb = false; var main = {}; var tempStatWrites = {};
var document = { getElementById: function() { return { appendChild: function() {} }; },
                 createElement: function() { return { appendChild: function() {}, setAttribute: function() {} }; } };
var queue = [], button = null, events = [];
function safeTimeout(fn) { queue.push(fn); }
function safeCall(obj, fn) { fn.call(obj); }
function clearScreen(fn) { queue.push(fn); }
function printButton(name, target, isSubmit, cb) { button = cb; return {}; }
function printFooter() {} function println() {} function printParagraph() {}
function doneLoading() {} function startLoading() {} function trackEvent() {}
function saveCookie(cb) { if (cb) cb(); } function computeCookie() { return ""; }
function setClass() {} function delayBreakStart() {} function delayBreakEnd() {}
function printFollowButtons() {} function printImage() {} function printLink() {} function achieve() {}
var asking = null;
function printInput(target, opts, cb) { events.push({ kind: opts && opts.numeric ? "input_number" : "input_text", scene: asking.scene, line: asking.line }); }
["input_text", "input_number"].forEach(function(c) { var f = Scene.prototype[c]; Scene.prototype[c] = function(d) { asking = { scene: this, line: this.lineNum }; return f.call(this, d); }; });
Scene.prototype.feedback = function() { this.stats.choice_feedback_requested = true; this.paragraph(); var self = this; this.finished = true; button = function() { self.finished = false; self.resetPage(); }; };
function subscribe(target, options, cb) { button = function() { cb(); }; }
Scene.prototype.checkSum = function() { return true; };
Scene.prototype.stat_chart = function() { this.parseStatChart(); this.screenEmpty = false; };
Scene.prototype.paragraph = function() { this.accumulatedParagraph = []; };
Scene.prototype.renderOptions = function(groups, options, cb) { events.push({ kind: "choice", options: options, scene: this, line: this._choiceLine }); };
var choiceOriginal = Scene.prototype.choice;
Scene.prototype.choice = function(data, fake) { this._choiceLine = this.lineNum; return choiceOriginal.call(this, data, fake); };
["ending", "restart", "abort", "end_trial", "delay_ending"].forEach(function(c) {
  Scene.prototype[c] = function() { events.push({ kind: "end", scene: this, line: this.lineNum }); this.finished = true; };
});
`, ctx);
const run = vm.runInContext(`(function(input) {
  allScenes = {};
  for (var name in input.scenes) {
    var s = new Scene(name, {}, null); s.loadLines(input.scenes[name].replace(/^\ufeff/, ""));
    allScenes[name] = { crc: s.crc, lines: s.lines, labels: s.labels };
  }
  nav = new SceneNavigator(["startup"]);
  function load(scene) { var r = allScenes[scene.name]; scene.loadLinesFast(r.crc, r.lines, r.labels); }
  if (allScenes.startup) {
    var startup = new Scene("startup", {}, nav, { secondaryMode: "startup" });
    startup.startupCallback = function() {};
    load(startup); startup.execute();
  }
  function clone(x) { return JSON.parse(JSON.stringify(x)); }
  function go(start) {
    queue = []; button = null; events = []; var pages = 0;
    try {
      start();
      for (var guard = 0; guard < 100000; guard++) {
        while (queue.length && !events.length) queue.shift()();
        if (events.length) break;
        if (!button) return { kind: "stuck", pages: pages };
        var b = button; button = null; pages++; queue.push(b);
      }
    } catch (e) {
      return { kind: "error", message: String(e && e.message || e), pages: pages };
    }
    var ev = events[0], sc = ev.scene;
    var out = { kind: ev.kind, pages: pages };
    if (sc) {
      var stats = sc.stats; var keep = stats.scene; delete stats.scene;
      out.scene = sc.name; out.line = (ev.line || 0) + 1; out.stats = clone(stats); out.temps = clone(sc.temps);
      stats.scene = keep;
      out.state = { name: sc.name, lineNum: sc.lineNum, indent: sc.indent, coverage: clone(sc.localCoverage || {}), screenEmpty: sc.screenEmpty };
    }
    if (ev.kind === "choice") out.options = ev.options.map(function(o) { return { line: o.line, name: o.name, reuse: o.reuse || null, unselectable: !!o.unselectable, raw: o }; });
    return out;
  }
  var save = input.save;
  var page = go(function() {
    var st = clone(save.stats); stats = st;
    var scene = new Scene(st.sceneName, st, nav, {});
    scene.temps = clone(save.temps); scene.lineNum = save.lineNum; scene.indent = save.indent;
    load(scene); scene.execute();
  });
  var result = { page: page, options: [] };
  if (page.kind === "choice") {
    var at = page;
    for (var i = 0; i < at.options.length; i++) {
      var opt = at.options[i];
      result.options.push(go(function() {
        var st = clone(at.stats); stats = st;
        var scene = new Scene(at.state.name, st, nav, {});
        scene.temps = clone(at.temps); load(scene);
        scene.lineNum = at.state.lineNum; scene.indent = at.state.indent;
        scene.localCoverage = clone(at.state.coverage); scene.screenEmpty = at.state.screenEmpty;
        scene.standardResolution(opt.raw);
      }));
      result.options[i].option = opt.line;
    }
  }
  delete page.state;
  for (var j = 0; j < result.options.length; j++) delete result.options[j].state;
  if (page.options) page.options.forEach(function(o) { delete o.raw; });
  return JSON.stringify(result);
})`, ctx);
process.stdout.write(run(input));
