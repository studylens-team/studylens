// StudyLens dashboard: shows a student's weak spots from GET /student/{id}/memory.
// Open index.html?api=http://LAPTOP_IP:8000&student=s1
// Served by the backend at /dashboard/, it calls that same server (no ?api= needed).
// Without ?api, or if the backend can't be reached, it shows sample-memory.json.
// Also shows the error grid (GET /student/{id}/errors) and the rules parents and teachers set
// (GET /settings/{id}, changed on the /settings page), and what the harness did on the latest turns,
// tool by tool (GET /student/{id}/trace).
// Dec 12 design: a progress ring (share of concepts mastered), activity by day (from the latest traced
// turns) and the frequent mistakes (from the error grid). Real data only: a widget with no data is hidden.
(function () {
  "use strict";

  var params = new URLSearchParams(location.search);
  var api = (params.get("api") || "").replace(/\/+$/, "");
  if (!api && /^https?:$/.test(location.protocol) && location.pathname.indexOf("/dashboard") === 0) {
    api = location.origin; // served by the backend itself
  }
  var student = params.get("student") || "s1";
  var REFRESH_MS = 5000;
  var SVG = "http://www.w3.org/2000/svg";
  if (api) {
    document.getElementById("toLive").href = api + "/live/test";
    document.getElementById("toSettings").href = api + "/settings";
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text; // textContent only: never inject HTML from data
    return node;
  }

  function ago(iso) {
    var t = Date.parse(iso);
    if (isNaN(t)) return "date inconnue";
    var mins = Math.round((Date.now() - t) / 60000);
    if (mins < 1) return "à l'instant";
    if (mins < 60) return "il y a " + mins + " min";
    var hours = Math.round(mins / 60);
    if (hours < 24) return "il y a " + hours + " h";
    return "il y a " + Math.round(hours / 24) + " j";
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

    document.getElementById("who").textContent = "Progrès de l'élève " + (data.student_id || student);

    var banner = document.getElementById("banner");
    banner.hidden = source === "live";
    banner.textContent = source === "live" ? "" : "Données d'exemple affichées (" + source + ").";

    var summary = document.getElementById("summary");
    summary.replaceChildren();
    [
      [weak.length, "points faibles"],
      [concepts.length - weak.length, "notions maîtrisées"],
      [concepts.reduce(function (s, c) { return s + c.total; }, 0), "erreurs notées"]
    ].forEach(function (s) {
      var box = el("div", "stat");
      box.appendChild(el("b", null, String(s[0])));
      box.appendChild(el("span", null, s[1]));
      summary.appendChild(box);
    });

    var main = document.getElementById("concepts");
    main.replaceChildren();
    if (!concepts.length) main.appendChild(el("p", "meta", "Aucune erreur notée pour l'instant."));
    concepts.forEach(function (c) {
      var card = el("article", "concept" + (c.mastered ? " mastered" : ""));
      var h = el("h2", null, c.concept);
      h.appendChild(el("span", "badge", c.mastered ? "Maîtrisé" : "À travailler"));
      card.appendChild(h);
      card.appendChild(el("div", "meta", c.total + " erreur" + (c.total === 1 ? "" : "s") + " · vue " + ago(c.last_seen)));
      var ul = el("ul");
      c.mistakes.sort(function (a, b) { return b.count - a.count; }).forEach(function (m) {
        ul.appendChild(el("li", null, m.type + " (" + m.count + ")"));
      });
      card.appendChild(ul);
      main.appendChild(card);
    });

    renderRing(concepts);
    document.getElementById("updated").textContent = "Mis à jour à " + new Date().toLocaleTimeString("fr-FR");
  }

  function showDuo() {
    document.getElementById("duo").hidden = document.getElementById("ring").hidden && document.getElementById("activity").hidden;
  }

  // Progress ring: the share of concepts mastered (a concept is mastered after a streak of correct answers).
  function renderRing(concepts) {
    var box = document.getElementById("ring");
    box.replaceChildren();
    box.hidden = !concepts.length;
    showDuo();
    if (!concepts.length) return;
    var mastered = concepts.filter(function (c) { return c.mastered; }).length;
    var pct = Math.round(100 * mastered / concepts.length);
    box.appendChild(el("h2", null, "Notions maîtrisées"));
    var r = 52, len = 2 * Math.PI * r;
    var svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", "0 0 140 140");
    var defs = document.createElementNS(SVG, "defs"), grad = document.createElementNS(SVG, "linearGradient");
    grad.setAttribute("id", "ringGrad");
    [["0", "#55C8FF"], ["1", "#287BFF"]].forEach(function (st) {
      var stop = document.createElementNS(SVG, "stop");
      stop.setAttribute("offset", st[0]); stop.setAttribute("stop-color", st[1]);
      grad.appendChild(stop);
    });
    defs.appendChild(grad); svg.appendChild(defs);
    [["track", len], ["arc", len * (1 - pct / 100)]].forEach(function (c) {
      var circle = document.createElementNS(SVG, "circle");
      circle.setAttribute("class", c[0]);
      circle.setAttribute("cx", "70"); circle.setAttribute("cy", "70"); circle.setAttribute("r", String(r));
      circle.setAttribute("fill", "none"); circle.setAttribute("stroke-width", "12");
      circle.setAttribute("stroke-linecap", "round");
      circle.setAttribute("stroke-dasharray", String(len));
      circle.setAttribute("stroke-dashoffset", String(c[1]));
      circle.setAttribute("transform", "rotate(-90 70 70)");
      svg.appendChild(circle);
    });
    var text = document.createElementNS(SVG, "text");
    text.setAttribute("class", "pct"); text.setAttribute("x", "70"); text.setAttribute("y", "80");
    text.setAttribute("text-anchor", "middle");
    text.textContent = pct + "%";
    svg.appendChild(text);
    box.appendChild(svg);
    box.appendChild(el("div", "meta", mastered + " sur " + concepts.length + " notion" + (concepts.length === 1 ? "" : "s")));
  }

  // Activity: turns with the tutor per day over the last 7 days, counted from the latest traced turns.
  function renderActivity(data) {
    var box = document.getElementById("activity");
    box.replaceChildren();
    var turns = (data && Array.isArray(data.turns)) ? data.turns : [];
    var days = [], today = new Date();
    today.setHours(0, 0, 0, 0);
    for (var i = 6; i >= 0; i--) days.push({ start: today.getTime() - i * 86400000, n: 0 });
    turns.forEach(function (t) {
      var at = Date.parse(t.at);
      days.forEach(function (d) { if (at >= d.start && at < d.start + 86400000) d.n++; });
    });
    var total = days.reduce(function (s, d) { return s + d.n; }, 0);
    box.hidden = !total;
    showDuo();
    if (!total) return;
    box.appendChild(el("h2", null, "Activité des 7 derniers jours"));
    var max = Math.max.apply(null, days.map(function (d) { return d.n; }));
    var bars = el("div", "bars");
    days.forEach(function (d) {
      var col = el("div", "col");
      col.appendChild(el("span", "n", d.n ? String(d.n) : ""));
      var slot = el("div", "slot"), bar = el("div", "bar" + (d.n ? "" : " zero"));
      bar.style.height = Math.max(4, Math.round(100 * d.n / max)) + "%";
      slot.appendChild(bar);
      col.appendChild(slot);
      col.appendChild(el("span", "d", new Date(d.start).toLocaleDateString("fr-FR", { weekday: "short" }).replace(".", "")));
      bars.appendChild(col);
    });
    box.appendChild(bars);
    box.appendChild(el("div", "meta", total + " échange" + (total === 1 ? "" : "s") + " avec le tuteur (comptés sur les " + turns.length + " derniers)"));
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

  var ERROR_NAMES = { inattention: "inattention", method: "méthode", habit: "habitude (même piège)" };
  var ERROR_SHORT = { inattention: "Inattention", method: "Méthode", habit: "Habitude" };

  // "Mes erreurs fréquentes": concepts with the most logged mistakes, with the kind that comes up most.
  function renderFrequent(data) {
    var box = document.getElementById("frequent");
    box.replaceChildren();
    var concepts = (data && data.concepts) || {};
    var rows = Object.keys(concepts).map(function (name) {
      var counts = concepts[name] || {}, total = 0, top = null;
      Object.keys(counts).forEach(function (k) {
        total += counts[k];
        if (counts[k] > 0 && (!top || counts[k] > counts[top])) top = k;
      });
      return { name: name, total: total, top: top };
    }).filter(function (r) { return r.total > 0; })
      .sort(function (a, b) { return b.total - a.total; }).slice(0, 5);
    box.hidden = !rows.length;
    if (!rows.length) return;
    box.appendChild(el("h2", null, "Erreurs fréquentes"));
    var ul = el("ul", "freq");
    rows.forEach(function (r) {
      var li = el("li");
      li.appendChild(el("span", "name", r.name));
      if (r.top) li.appendChild(el("span", "chip " + r.top, ERROR_SHORT[r.top] || r.top));
      li.appendChild(el("span", "times", r.total + " fois"));
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  function renderErrors(data) {
    var box = document.getElementById("errors");
    box.replaceChildren();
    var totals = (data && data.totals) || {};
    var any = Object.keys(totals).some(function (k) { return totals[k] > 0; });
    box.hidden = !any;
    if (!any) return;
    box.appendChild(el("h2", null, "Comment l'élève se trompe"));
    var grid = el("div", "grid3");
    ["inattention", "method", "habit"].forEach(function (k) {
      var s = el("div", "stat " + k);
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
    box.appendChild(el("h2", null, "Règles fixées par les parents et les profs"));
    var ul = el("ul");
    ul.appendChild(el("li", null, s.allow_solution ? "Solution complète après " + s.max_hints + " indice" + (s.max_hints === 1 ? "" : "s")
                                                   : "Indices seulement, jamais la solution complète"));
    ul.appendChild(el("li", null, "Matières : " + ((s.subjects && s.subjects.length) ? s.subjects.join(", ") : "toutes")));
    ul.appendChild(el("li", null, "Langue : " + (s.language || "celle de l'élève")));
    box.appendChild(ul);
    var a = el("a", null, "Changer les règles");
    a.href = api + "/settings";
    box.appendChild(a);
  }

  var TOOL_NAMES = { transcribe: "Voix en texte", course: "Cours : trouver le bon passage", controller: "Contrôleur : indice, vérification ou exercice", read_photo: "Vision : lire la feuille", math_check: "Maths : vérifier chaque étape", check_work: "Codex : vérifier le travail",
                     write_hint: "Codex : écrire un indice", guard: "Garde-fou du Harness", memory_recall: "Mémoire : erreur d'une séance passée", course_method: "Cours : méthode du prof", new_exercise: "Codex : nouvel exercice", speak: "Voix" };

  // The steps where the Harness shows itself: red when it blocks, amber for a recall, green for the course.
  var STEP_CLASS = { guard: "blocked", memory_recall: "recall", course_method: "course" };

  // What the harness did on the latest turns (GET /student/{id}/trace): its decision, then each tool call.
  function renderTrace(data) {
    var box = document.getElementById("trace");
    box.replaceChildren();
    var turns = (data && Array.isArray(data.turns)) ? data.turns.slice(0, 5) : [];
    box.hidden = !turns.length;
    if (!turns.length) return;
    box.appendChild(el("h2", null, "Ce que le Harness a fait"));
    turns.forEach(function (t, i) {
      var card = el("article", "turn" + (i === 0 ? " latest" : ""));
      var h = el("div", "turn-head");
      h.appendChild(el("b", null, t.decision || t.mode));
      h.appendChild(el("span", "meta", t.route + " · " + t.mode + " · " + (t.total_ms / 1000).toFixed(1) + " s · " + ago(t.at)));
      card.appendChild(h);
      var ol = el("ol", "steps");
      (t.steps || []).forEach(function (s) {
        var li = el("li", !s.ok ? "failed" : (STEP_CLASS[s.tool] || ""));
        li.appendChild(el("span", "tool", TOOL_NAMES[s.tool] || s.tool));
        li.appendChild(el("span", "ms", (s.ms / 1000).toFixed(1) + " s"));
        li.appendChild(el("div", "meta", s.summary));
        ol.appendChild(li);
      });
      card.appendChild(ol);
      if (t.reply) card.appendChild(el("div", "reply", "Tuteur : " + t.reply));
      box.appendChild(card);
    });
  }

  function loadExtras() {
    if (!api) { renderErrors(null); renderFrequent(null); renderRules(null); renderTrace(null); renderActivity(null); return; }
    var id = encodeURIComponent(student);
    fetch(api + "/student/" + id + "/errors", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { renderErrors(d); renderFrequent(d); })
      .catch(function () { renderErrors(null); renderFrequent(null); });
    fetch(api + "/settings/" + id, { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderRules).catch(function () { renderRules(null); });
    fetch(api + "/student/" + id + "/trace?limit=50", { cache: "no-store" }) // 5 shown, 50 counted by day
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { renderTrace(d); renderActivity(d); })
      .catch(function () { renderTrace(null); renderActivity(null); });
  }

  function refresh() { load(); loadExtras(); }
  refresh();
  setInterval(refresh, REFRESH_MS); // live refresh during the demo
})();
