// StudyLens dashboard: shows a student's weak spots from GET /student/{id}/memory.
// Open index.html?api=http://LAPTOP_IP:8000&student=demo
// Without ?api, or if the backend can't be reached, it shows sample-memory.json.
(function () {
  "use strict";

  var params = new URLSearchParams(location.search);
  var api = (params.get("api") || "").replace(/\/+$/, "");
  var student = params.get("student") || "demo";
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

  load();
  setInterval(load, REFRESH_MS); // live refresh during the demo
})();
