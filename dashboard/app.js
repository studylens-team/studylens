// StudyLens dashboard: shows a student's weak spots from GET /student/{id}/memory.
// Open index.html?api=http://LAPTOP_IP:8000&student=s1
// Served by the backend at /dashboard/, it calls that same server (no ?api= needed).
// Without ?api, or if the backend can't be reached, it shows sample-memory.json.
// Also shows the error grid (GET /student/{id}/errors) and the rules parents and teachers set
// (GET /settings/{id}, changed on the /settings page), and what the harness did on the latest turns,
// tool by tool (GET /student/{id}/trace).
(function () {
  "use strict";

  var params = new URLSearchParams(location.search);
  var api = (params.get("api") || "").replace(/\/+$/, "");
  if (!api && /^https?:$/.test(location.protocol) && location.pathname.indexOf("/dashboard") === 0) {
    api = location.origin; // served by the backend itself
  }
  var student = params.get("student") || "s1";
  var REFRESH_MS = 5000;

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text; // textContent only: never inject HTML from data
    return node;
  }

  function ago(iso) {
    var t = Date.parse(iso);
    if (isNaN(t)) return "unknown";
    var mins = Math.round((Date.now() - t) / 60000);
    if (mins < 1) return "just now";
    if (mins < 60) return mins + " min ago";
    var hours = Math.round(mins / 60);
    if (hours < 24) return hours + " h ago";
    return Math.round(hours / 24) + " d ago";
  }

  // Group memory records by concept. A concept counts as mastered only if every record for it is mastered.
  function groupByConcept(records) {
    var map = {};
    records.forEach(function (r) {
      var c = map[r.concept] || (map[r.concept] = { concept: r.concept, total: 0, last_seen: null, mastered: true, mistakes: [] });
      c.total += Number(r.count) || 0;
      c.mastered = c.mastered && !!r.mastered;
      if (!c.last_seen || Date.parse(r.last_seen) > Date.parse(c.last_seen)) c.last_seen = r.last_seen;
      c.mistakes.push({ type: r.mistake_type, count: Number(r.count) || 0 });
    });
    return Object.keys(map).map(function (k) { return map[k]; }).sort(function (a, b) {
      if (a.mastered !== b.mastered) return a.mastered ? 1 : -1; // weak spots first
      return b.total - a.total;
    });
  }

  function render(data, source) {
    var records = Array.isArray(data && data.records) ? data.records : [];
    var concepts = groupByConcept(records);
    var weak = concepts.filter(function (c) { return !c.mastered; });

    document.getElementById("who").textContent = "Weak spots for " + (data.student_id || student);

    var banner = document.getElementById("banner");
    banner.hidden = source === "live";
    banner.textContent = source === "live" ? "" : "Showing sample data (" + source + ").";

    var summary = document.getElementById("summary");
    summary.replaceChildren();
    [
      [weak.length, "weak spots"],
      [concepts.length - weak.length, "mastered"],
      [concepts.reduce(function (s, c) { return s + c.total; }, 0), "mistakes logged"]
    ].forEach(function (s) {
      var box = el("div", "stat");
      box.appendChild(el("b", null, String(s[0])));
      box.appendChild(el("span", null, s[1]));
      summary.appendChild(box);
    });

    var main = document.getElementById("concepts");
    main.replaceChildren();
    if (!concepts.length) main.appendChild(el("p", "meta", "No mistakes recorded yet."));
    concepts.forEach(function (c) {
      var card = el("article", "concept" + (c.mastered ? " mastered" : ""));
      var h = el("h2", null, c.concept);
      h.appendChild(el("span", "badge", c.mastered ? "Mastered" : "Needs work"));
      card.appendChild(h);
      card.appendChild(el("div", "meta", c.total + " mistake" + (c.total === 1 ? "" : "s") + " · last seen " + ago(c.last_seen)));
      var ul = el("ul");
      c.mistakes.sort(function (a, b) { return b.count - a.count; }).forEach(function (m) {
        ul.appendChild(el("li", null, m.type + " (" + m.count + ")"));
      });
      card.appendChild(ul);
      main.appendChild(card);
    });

    document.getElementById("updated").textContent = "Updated " + new Date().toLocaleTimeString();
  }

  function loadSample(reason) {
    return fetch("sample-memory.json", { cache: "no-store" })
      .then(function (r) { return r.json(); })
      .then(function (d) { render(d, reason); });
  }

  function load() {
    if (!api) return loadSample("no ?api= set");
    return fetch(api + "/student/" + encodeURIComponent(student) + "/memory", { cache: "no-store" })
      .then(function (r) {
        if (!r.ok) throw new Error("HTTP " + r.status);
        return r.json();
      })
      .then(function (d) { render(d, "live"); })
      .catch(function () { return loadSample("backend not reachable"); });
  }

  var ERROR_NAMES = { inattention: "inattention slips", method: "method errors", habit: "habits (same trap again)" };

  function renderErrors(data) {
    var box = document.getElementById("errors");
    box.replaceChildren();
    var totals = (data && data.totals) || {};
    var any = Object.keys(totals).some(function (k) { return totals[k] > 0; });
    box.hidden = !any;
    if (!any) return;
    box.appendChild(el("h2", null, "How they make mistakes"));
    var grid = el("div", "grid3");
    ["inattention", "method", "habit"].forEach(function (k) {
      var s = el("div", "stat");
      s.appendChild(el("b", null, String(totals[k] || 0)));
      s.appendChild(el("span", null, ERROR_NAMES[k]));
      grid.appendChild(s);
    });
    box.appendChild(grid);
  }

  function renderRules(s) {
    var box = document.getElementById("rules");
    box.replaceChildren();
    box.hidden = !s;
    if (!s) return;
    box.appendChild(el("h2", null, "Tutor rules set by parents and teachers"));
    var ul = el("ul");
    ul.appendChild(el("li", null, s.allow_solution ? "Full solution after " + s.max_hints + " hints"
                                                   : "Hints only, never the full solution"));
    ul.appendChild(el("li", null, "Subjects: " + ((s.subjects && s.subjects.length) ? s.subjects.join(", ") : "all")));
    ul.appendChild(el("li", null, "Language: " + (s.language || "the student's own")));
    box.appendChild(ul);
    var a = el("a", null, "Change the rules");
    a.href = api + "/settings";
    box.appendChild(a);
  }

  var TOOL_NAMES = { transcribe: "Speech to text", course: "Course: find the right passage", controller: "Controller: choose hint, check or exercise", read_photo: "Vision: read the page", math_check: "Maths: check each step", check_work: "Codex: check the work",
                     write_hint: "Codex: write a hint", new_exercise: "Codex: new exercise", speak: "Voice" };

  // What the harness did on the latest turns (GET /student/{id}/trace): its decision, then each tool call.
  function renderTrace(data) {
    var box = document.getElementById("trace");
    box.replaceChildren();
    var turns = (data && Array.isArray(data.turns)) ? data.turns.slice(0, 5) : [];
    box.hidden = !turns.length;
    if (!turns.length) return;
    box.appendChild(el("h2", null, "What the harness did"));
    turns.forEach(function (t, i) {
      var card = el("article", "turn" + (i === 0 ? " latest" : ""));
      var h = el("div", "turn-head");
      h.appendChild(el("b", null, t.decision || t.mode));
      h.appendChild(el("span", "meta", t.route + " · " + t.mode + " · " + (t.total_ms / 1000).toFixed(1) + " s · " + ago(t.at)));
      card.appendChild(h);
      var ol = el("ol", "steps");
      (t.steps || []).forEach(function (s) {
        var li = el("li", s.ok ? "" : "failed");
        li.appendChild(el("span", "tool", TOOL_NAMES[s.tool] || s.tool));
        li.appendChild(el("span", "ms", (s.ms / 1000).toFixed(1) + " s"));
        li.appendChild(el("div", "meta", s.summary));
        ol.appendChild(li);
      });
      card.appendChild(ol);
      if (t.reply) card.appendChild(el("div", "reply", "Tutor: " + t.reply));
      box.appendChild(card);
    });
  }

  function loadExtras() {
    if (!api) { renderErrors(null); renderRules(null); renderTrace(null); return; }
    var id = encodeURIComponent(student);
    fetch(api + "/student/" + id + "/errors", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderErrors).catch(function () { renderErrors(null); });
    fetch(api + "/settings/" + id, { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderRules).catch(function () { renderRules(null); });
    fetch(api + "/student/" + id + "/trace?limit=5", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderTrace).catch(function () { renderTrace(null); });
  }

  function refresh() { load(); loadExtras(); }
  refresh();
  setInterval(refresh, REFRESH_MS); // live refresh during the demo
})();
