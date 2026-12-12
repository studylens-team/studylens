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
    if (isNaN(t)) return "date inconnue";
    var mins = Math.round((Date.now() - t) / 60000);
    if (mins < 1) return "à l'instant";
    if (mins < 60) return "il y a " + mins + " min";
    var hours = Math.round(mins / 60);
    if (hours < 24) return "il y a " + hours + " h";
    return "il y a " + Math.round(hours / 24) + " j";
  }

  function times(n) { return n + " fois"; }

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

  var SVG = "http://www.w3.org/2000/svg";
  function svg(tag, attrs) {
    var node = document.createElementNS(SVG, tag);
    Object.keys(attrs).forEach(function (k) { node.setAttribute(k, String(attrs[k])); });
    return node;
  }

  // The mastery ring: share of the concepts in memory that are mastered.
  function renderRing(pct) {
    var box = document.getElementById("ring");
    box.replaceChildren();
    var r = 52, len = 2 * Math.PI * r;
    var s = svg("svg", { viewBox: "0 0 120 120" });
    var defs = svg("defs", {});
    var grad = svg("linearGradient", { id: "ringGrad", x1: 0, y1: 0, x2: 1, y2: 1 });
    grad.appendChild(svg("stop", { offset: "0%", "stop-color": "#55C8FF" }));
    grad.appendChild(svg("stop", { offset: "100%", "stop-color": "#35C98A" }));
    defs.appendChild(grad);
    s.appendChild(defs);
    s.appendChild(svg("circle", { "class": "track", cx: 60, cy: 60, r: r, fill: "none", "stroke-width": 11 }));
    s.appendChild(svg("circle", { "class": "value", cx: 60, cy: 60, r: r, fill: "none", "stroke-width": 11,
                                  "stroke-dasharray": len.toFixed(1), "stroke-dashoffset": (len * (1 - pct / 100)).toFixed(1) }));
    box.appendChild(s);
    box.appendChild(el("div", "pct", pct + " %"));
  }

  function render(data, source) {
    var records = Array.isArray(data && data.records) ? data.records : [];
    var concepts = groupByConcept(records);
    var weak = concepts.filter(function (c) { return !c.mastered; });
    var mastered = concepts.length - weak.length;

    document.getElementById("who").textContent = "Progrès de " + (data.student_id || student);

    var live = document.getElementById("live");
    live.textContent = source === "live" ? "En direct" : "Exemple";
    live.className = "pill" + (source === "live" ? "" : " sample");
    var banner = document.getElementById("banner");
    banner.hidden = source === "live";
    banner.textContent = source === "live" ? "" : "Données d'exemple (" + source + ").";

    var pct = concepts.length ? Math.round(100 * mastered / concepts.length) : 0;
    renderRing(pct);
    document.getElementById("ring-text").textContent = concepts.length
      ? mastered + " notion" + (mastered > 1 ? "s" : "") + " maîtrisée" + (mastered > 1 ? "s" : "") + " sur " + concepts.length
      : "Pas encore de notion suivie";

    var summary = document.getElementById("summary");
    summary.replaceChildren();
    [
      [weak.length, "points faibles", "bad"],
      [mastered, "maîtrisées", "ok"],
      [concepts.reduce(function (s, c) { return s + c.total; }, 0), "erreurs notées", "warn"]
    ].forEach(function (s) {
      var box = el("div", "stat " + s[2]);
      box.appendChild(el("b", null, String(s[0])));
      box.appendChild(el("span", null, s[1]));
      summary.appendChild(box);
    });

    // "Mes erreurs fréquentes": the mistakes that come back most, across concepts.
    var frequent = document.getElementById("frequent");
    frequent.replaceChildren();
    var all = records.filter(function (r) { return !r.mastered && Number(r.count) > 0; })
      .sort(function (a, b) { return (Number(b.count) || 0) - (Number(a.count) || 0); }).slice(0, 5);
    frequent.hidden = !all.length;
    if (all.length) {
      frequent.appendChild(el("h2", null, "Mes erreurs fréquentes"));
      var fl = el("ul", "list");
      all.forEach(function (r) {
        var li = el("li");
        var label = el("span", "label");
        label.appendChild(el("span", "dot", String(r.concept || "?").charAt(0).toUpperCase()));
        var text = el("span");
        text.appendChild(el("div", null, r.mistake_type));
        text.appendChild(el("div", "meta", r.concept + " · " + ago(r.last_seen)));
        label.appendChild(text);
        li.appendChild(label);
        li.appendChild(el("span", "times", times(Number(r.count) || 0)));
        fl.appendChild(li);
      });
      frequent.appendChild(fl);
    }

    var main = document.getElementById("concepts");
    main.replaceChildren();
    if (!concepts.length) main.appendChild(el("p", "meta", "Aucune erreur notée pour l'instant."));
    concepts.forEach(function (c) {
      var card = el("article", "concept" + (c.mastered ? " mastered" : ""));
      var h = el("h3", null, c.concept);
      h.appendChild(el("span", "badge", c.mastered ? "Maîtrisé" : "À travailler"));
      card.appendChild(h);
      card.appendChild(el("div", "meta", c.total + " erreur" + (c.total > 1 ? "s" : "") + " · vue " + ago(c.last_seen)));
      var ul = el("ul");
      c.mistakes.sort(function (a, b) { return b.count - a.count; }).forEach(function (m) {
        ul.appendChild(el("li", null, m.type + " (" + times(m.count) + ")"));
      });
      card.appendChild(ul);
      main.appendChild(card);
    });

    document.getElementById("updated").textContent = "Mis à jour à " + new Date().toLocaleTimeString("fr-FR");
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

  var ERROR_NAMES = { inattention: "étourderies", method: "erreurs de méthode", habit: "habitudes (même piège)" };

  function renderErrors(data) {
    var box = document.getElementById("errors");
    box.replaceChildren();
    var totals = (data && data.totals) || {};
    var any = Object.keys(totals).some(function (k) { return totals[k] > 0; });
    box.hidden = !any;
    if (!any) return;
    box.appendChild(el("h2", null, "Comment se font les erreurs"));
    var grid = el("div", "grid3");
    [["inattention", "warn"], ["method", "bad"], ["habit", ""]].forEach(function (k) {
      var s = el("div", "stat " + k[1]);
      s.appendChild(el("b", null, String(totals[k[0]] || 0)));
      s.appendChild(el("span", null, ERROR_NAMES[k[0]]));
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
    ul.appendChild(el("li", null, s.allow_solution ? "Solution complète après " + s.max_hints + " indice" + (s.max_hints > 1 ? "s" : "")
                                                   : "Indices seulement, jamais la solution complète"));
    ul.appendChild(el("li", null, "Matières : " + ((s.subjects && s.subjects.length) ? s.subjects.join(", ") : "toutes")));
    ul.appendChild(el("li", null, "Langue : " + (s.language || "celle de l'élève")));
    box.appendChild(ul);
    var a = el("a", null, "Modifier les règles");
    a.href = api + "/settings";
    box.appendChild(a);
  }

  var TOOL_NAMES = { transcribe: "Voix → texte", course: "Cours : trouver le bon passage", controller: "Contrôleur : indice, vérification ou exercice",
                     read_photo: "Vision : lire la feuille", math_check: "Maths : vérifier chaque étape", check_work: "Codex : vérifier le travail",
                     write_hint: "Codex : écrire un indice", new_exercise: "Codex : nouvel exercice", speak: "Voix du tuteur" };

  // What the harness did on the latest turns (GET /student/{id}/trace): its decision, then each tool call.
  function renderTrace(data) {
    var box = document.getElementById("trace");
    box.replaceChildren();
    var turns = (data && Array.isArray(data.turns)) ? data.turns.slice(0, 5) : [];
    box.hidden = !turns.length;
    if (!turns.length) return;
    box.appendChild(el("h2", null, "Ce que fait le tuteur, étape par étape"));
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
      if (t.reply) card.appendChild(el("div", "reply", t.reply));
      box.appendChild(card);
    });
  }

  var DAYS = ["Dim", "Lun", "Mar", "Mer", "Jeu", "Ven", "Sam"];

  // "Activité de la semaine": turns with the tutor on each of the last 7 days, from the trace
  // (the last 50 turns the server keeps).
  function renderWeek(data) {
    var box = document.getElementById("week");
    box.replaceChildren();
    var turns = (data && Array.isArray(data.turns)) ? data.turns : [];
    box.hidden = !turns.length;
    if (!turns.length) return;
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var counts = [0, 0, 0, 0, 0, 0, 0]; // index 6 = today
    turns.forEach(function (t) {
      var d = new Date(Date.parse(t.at)); d.setHours(0, 0, 0, 0);
      var back = Math.round((today - d) / 86400000);
      if (back >= 0 && back < 7) counts[6 - back] += 1;
    });
    var max = Math.max.apply(null, counts.concat([1]));
    box.appendChild(el("h2", null, "Activité de la semaine"));
    var bars = el("div", "bars");
    counts.forEach(function (n, i) {
      var day = new Date(today.getTime() - (6 - i) * 86400000);
      var b = el("div", "bar" + (i === 6 ? " today" : ""));
      b.appendChild(el("b", null, n ? String(n) : ""));
      var fill = el("i");
      fill.style.height = Math.round(100 * n / max) + "%";
      b.appendChild(fill);
      b.appendChild(el("small", null, i === 6 ? "Auj." : DAYS[day.getDay()]));
      bars.appendChild(b);
    });
    box.appendChild(bars);
    box.appendChild(el("p", "meta", "Échanges avec le tuteur sur les 7 derniers jours"));
  }

  function loadExtras() {
    if (!api) { renderErrors(null); renderRules(null); renderTrace(null); renderWeek(null); return; }
    var id = encodeURIComponent(student);
    fetch(api + "/student/" + id + "/errors", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderErrors).catch(function () { renderErrors(null); });
    fetch(api + "/settings/" + id, { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(renderRules).catch(function () { renderRules(null); });
    fetch(api + "/student/" + id + "/trace?limit=50", { cache: "no-store" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { renderTrace(d); renderWeek(d); })
      .catch(function () { renderTrace(null); renderWeek(null); });
  }

  function refresh() { load(); loadExtras(); }
  refresh();
  setInterval(refresh, REFRESH_MS); // live refresh during the demo
})();
