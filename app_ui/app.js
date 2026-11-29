"use strict";
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var SRC = { airpods: "AirPods", garmin: "Garmin" };
  var history = [];      // {role, content}
  var busy = false;      // one request at a time
  var live = { bpm: null, source: null, airpods: false, detect: "no_app", message: "Open the Cardiaux app on your Mac" };
  var MSG = { no_app: "Open the Cardiaux app on your Mac", no_airpods: "Connect your AirPods to this Mac", not_supported: "These headphones have no motion sensor", not_in_ears: "Put your AirPods in", streaming: "AirPods connected" };
  var dbPending = null, dbSince = 0;   // debounce: a non-streaming state must hold 700 ms
  function rawDetect(ap) {
    var dt = ap && ap.detect;
    if (dt && MSG[dt.state]) return { state: dt.state, message: dt.message || MSG[dt.state] };
    var ok = !!(ap && ap.connected) && ap.state !== "no_data";   // old server without detect
    var st = ok ? "streaming" : "no_airpods";
    return { state: st, message: MSG[st] };
  }
  function debounce(raw) {
    if (raw.state === "streaming") { dbPending = null; return raw; }
    if (raw.state === live.detect) { dbPending = null; live.message = raw.message; return raw; }
    var now = Date.now();
    if (!dbPending || dbPending.state !== raw.state) { dbPending = raw; dbSince = now; }
    if (now - dbSince >= 700) { dbPending = null; return raw; }
    return { state: live.detect, message: live.message };
  }
  var liveTimer = null;
  var curTurn = null;    // {root, body, chip, typing}
  var lastUser = null;
  var checkin = null;    // last /checkin JSON
  var lastRecord = "";   // last record text
  var lastAnswers = null;
  var actionsRow = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = String(text);
    return n;
  }
  function btn(cls, text, fn) {
    var b = el("button", cls, text);
    b.type = "button";
    if (fn) b.addEventListener("click", fn);
    return b;
  }
  function scrollDown() { var s = $("scroll"); s.scrollTo({ top: s.scrollHeight, behavior: reduceMotion ? "auto" : "smooth" }); }
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  // After a reply: glide so the question sits at the top and the answer reads top-down,
  // instead of jumping to the bottom of a long answer.
  function revealAnswer() {
    var s = $("scroll"), q = lastUser;
    if (!q) { scrollDown(); return; }
    var top = q.getBoundingClientRect().top - s.getBoundingClientRect().top + s.scrollTop - 12;
    s.scrollTo({ top: Math.max(0, top), behavior: reduceMotion ? "auto" : "smooth" });
  }
  function nowTime() {
    return new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  }

  // static icon markup only (never server data)
  var ICONS = {
    history: '<svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="#6b6f79" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 15l4-5 3 3 6-8"/></svg>',
    airpods: '<svg viewBox="0 0 24 24" width="15" height="15"><path d="M12 21 4.2 13.2a4.7 4.7 0 0 1 6.6-6.7l1.2 1.2 1.2-1.2a4.7 4.7 0 0 1 6.6 6.7z" fill="#F26A21"/></svg>',
    safety: '<svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="#1F8A5B" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l6 2.3v4.7c0 3.6-2.5 6.3-6 8-3.5-1.7-6-4.4-6-8V4.8z"/><path d="M7.3 10l2 2 3.5-3.7"/></svg>',
    claude: '<svg viewBox="0 0 20 20" width="15" height="15" fill="#D9774F"><path d="M10 2l1.6 5.4L17 9l-5.4 1.6L10 16l-1.6-5.4L3 9l5.4-1.6z"/></svg>',
    link: '<svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="#9aa0ab" stroke-width="1.6" stroke-linecap="round"><path d="M8.5 11.5a3 3 0 0 0 4.2 0l2.3-2.3a3 3 0 0 0-4.2-4.2l-.8.8M11.5 8.5a3 3 0 0 0-4.2 0L5 10.8a3 3 0 0 0 4.2 4.2l.8-.8"/></svg>',
    check: '<svg viewBox="0 0 20 20" width="16" height="16"><circle cx="10" cy="10" r="9" fill="currentColor"/><path d="M6 10.2l2.7 2.7L14 7.6" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };
  function icon(name) {
    var s = el("span", "ico");
    s.innerHTML = ICONS[name] || "";
    return s;
  }

  // ---------- live stream + status ----------
  var listeners = [];
  function setStatus(text, on) {
    $("pill-text").textContent = text;
    $("pill").classList.toggle("on", !!on);
  }
  function startStream() {
    setStatus("Connecting…", false);
    if (!window.EventSource) { setStatus("No live signal", false); return; }
    var es = new EventSource("/live/stream");
    es.addEventListener("live", function (ev) {
      var d;
      try { d = JSON.parse(ev.data); } catch (e) { return; }
      var f = d && d.fused ? d.fused : {};
      var ap = d && d.airpods ? d.airpods : {};
      var dt = debounce(rawDetect(ap));
      live.detect = dt.state; live.message = dt.message;
      live.airpods = dt.state === "streaming";
      live.bpm = typeof f.bpm === "number" ? Math.round(f.bpm) : null;
      live.source = f.source === "airpods" || f.source === "garmin" ? f.source : null;
      $("pill").setAttribute("data-detect", live.detect);
      if (live.detect !== "streaming") {
        setStatus(live.message, false);
      } else if (live.bpm != null) {
        setStatus(live.message + " \u00b7 " + live.bpm + " bpm", true);
      } else {
        setStatus(live.message + " \u00b7 hold still for a reading", true);
      }
      listeners.forEach(function (fn) { fn(); });
    });
    es.onerror = function () {
      live.bpm = null; live.source = null; live.airpods = false; live.detect = "no_app"; live.message = MSG.no_app; dbPending = null;
      $("pill").setAttribute("data-detect", "none");
      setStatus("Reconnecting…", false);
    };
  }

  // ---------- network ----------
  function api(path, opts) {
    return fetch(path, opts).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }
  function postJson(path, body) {
    return api(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
  }

  // ---------- turn (connector + status chip) ----------
  function host() { return curTurn ? curTurn.body : $("thread"); }

  function setChip(state) {
    $("app").setAttribute("data-status", state === "failed" ? "neutral" : state);
    if (!curTurn) return;
    var c = curTurn.chip;
    c.textContent = "";
    c.className = "chip-status " + state;
    if (state === "todo") { c.appendChild(icon("check")); c.appendChild(el("span", null, "Todo")); }
    else if (state === "progress") { c.appendChild(el("span", "spin")); c.appendChild(el("span", null, "In Progress")); }
    else if (state === "done") {
      c.appendChild(icon("check"));
      c.appendChild(el("span", null, "Done"));
      c.appendChild(el("span", "t", nowTime()));
    } else { c.appendChild(el("span", null, "Couldn't finish")); }
  }

  function newTurn() {
    if (curTurn) curTurn.root.classList.add("old");
    var root = el("div", "turn");
    var body = el("div", "turn-body");
    var chip = el("div", "chip-status");
    root.appendChild(body);
    root.appendChild(chip);
    $("thread").appendChild(root);
    curTurn = { root: root, body: body, chip: chip, typing: null };
    setChip("todo");
    scrollDown();
  }

  function setBusy(b, firstLine) {
    busy = b;
    $("send").disabled = b;
    clearTimeout(liveTimer);
    if (curTurn && curTurn.typing) { curTurn.typing.remove(); curTurn.typing = null; }
    if (b) {
      setChip("progress");
      var t = el("div", "typing");
      var line = el("em", null, firstLine || "Reading your last 30 days…");
      t.appendChild(line);
      t.appendChild(el("i")); t.appendChild(el("i")); t.appendChild(el("i"));
      host().appendChild(t);
      if (curTurn) curTurn.typing = t;
      liveTimer = setTimeout(function () { line.textContent = "Thinking…"; }, 1500);
      scrollDown();
    }
  }

  // ---------- messages ----------
  function addMsg(role, text) {
    var m = el("div", "msg " + role, text);
    host().appendChild(m);
    scrollDown();
    return m;
  }
  function addUser(text) {
    if (lastUser) lastUser.classList.remove("last");
    lastUser = el("div", "bubble last", text);
    $("thread").appendChild(lastUser);
    newTurn();
  }

  // ---------- tool chips from steps ----------
  function chipFor(s) {
    var label = String(s.label || "");
    var detail = String(s.detail || "");
    function pick(t) {
      if (/safety|rule/i.test(t)) return { name: "via safety rules", icon: "safety" };
      if (/claude|model/i.test(t)) return { name: /qovery/i.test(t) ? "via Claude · Qovery" : "via Claude", icon: "claude" };
      if (/live|airpods|garmin/i.test(t)) {
        var src = /garmin/i.test(detail + " " + label) ? "Garmin" : /airpods/i.test(detail + " " + label) ? "AirPods" : null;
        return { name: src ? "via " + src : "via live heart rate", icon: "airpods" };
      }
      if (/plan|wind-down/i.test(t)) return { name: "via your plan", icon: "history" };
      if (/everyday factors|held back/i.test(t)) return { name: /held back/i.test(t) ? "via what I held back" : "via your patterns", icon: "history" };
      if (/history|30 days|30-day|baseline|read your/i.test(t)) return { name: "via your 30-day history", icon: "history" };
      return null;
    }
    return pick(label) || pick(detail) || { name: "via " + (label.toLowerCase() || "step"), icon: "history" };
  }

  function toolsRow(steps) {
    var order = [];
    var map = {};
    steps.forEach(function (s) {
      var c = chipFor(s);
      if (!map[c.name]) { map[c.name] = { icon: c.icon, items: [] }; order.push(c.name); }
      map[c.name].items.push(s);
    });
    var row = el("div", "tools");
    var detail = el("div", "tool-detail");
    detail.hidden = true;
    var openName = null;
    var btns = {};
    order.forEach(function (name) {
      var b = el("button", "tool");
      b.type = "button";
      b.appendChild(icon(map[name].icon));
      b.appendChild(el("span", null, name));
      b.addEventListener("click", function () {
        if (openName === name) { openName = null; detail.hidden = true; }
        else {
          openName = name;
          detail.textContent = "";
          map[name].items.forEach(function (s) {
            var d = el("div");
            d.appendChild(el("b", null, s.label || "Step"));
            if (s.detail) d.appendChild(el("span", null, ": " + s.detail));
            detail.appendChild(d);
          });
          detail.hidden = false;
        }
        order.forEach(function (n) { btns[n].classList.toggle("open", n === openName); btns[n].setAttribute("aria-expanded", String(n === openName)); });
        scrollDown();
      });
      b.setAttribute("aria-expanded", "false");
      b.tabIndex = -1; b.removeAttribute("aria-expanded"); b.setAttribute("aria-hidden", "false");
      btns[name] = b;
      row.appendChild(b);
    });
    row.appendChild(detail);
    return row;
  }

  // ---------- 7-day sparkline card (only when data exists) ----------
  function fromH7(h) {
    if (!Array.isArray(h) || h.length < 7) return null;
    var v = h.slice(-7).map(function (x) { return Number(x && x.resting_hr); });
    return v.every(function (x) { return isFinite(x) && x > 0; }) ? v : null;
  }
  var lastDays = null, lastRange = null;
  function rememberHistory(r) {
    if (r && Array.isArray(r.history_7d) && r.history_7d.length) lastDays = r.history_7d;
    if (r && Array.isArray(r.usual_range) && r.usual_range.length === 2) lastRange = r.usual_range;
  }
  function findSeries(r) {
    rememberHistory(r);
    var f7 = fromH7(r.history_7d);
    if (f7) return f7;
    var found = null;
    (r.cards || []).forEach(function (c) {
      ["series", "last_7", "last7", "history_7", "resting_hr_7"].forEach(function (k) {
        if (!found && Array.isArray(c[k]) && c[k].length >= 7) found = c[k];
      });
    });
    if (!found) {
      (r.steps || []).forEach(function (s) {
        if (found) return;
        var m = /last 7[^:]*:\s*([0-9][0-9 ,\/.\-]*)/i.exec(String(s.detail || ""));
        if (m) {
          var a = m[1].split(/[\s,\/]+/).map(Number).filter(function (x) { return isFinite(x) && x > 0; });
          if (a.length >= 7) found = a;
        }
      });
    }
    if (!found) return null;
    var vals = found.slice(-7).map(Number);
    return vals.every(function (x) { return isFinite(x); }) ? vals : null;
  }
  // ---------- enlarged resting heart rate chart ----------
  function openBigChart(vals) {
    var NS = "http://www.w3.org/2000/svg";
    var days = (lastDays && lastDays.length === vals.length) ? lastDays : null;
    var ov = el("div", "bigchart");
    ov.setAttribute("role", "dialog");
    ov.setAttribute("aria-modal", "true");
    ov.setAttribute("aria-label", "Resting heart rate, last 7 days");
    var panel = el("div", "bigchart-panel");
    var head = el("div", "bigchart-head");
    var tt = el("div", null);
    tt.appendChild(el("div", "bc-title", "Resting heart rate"));
    tt.appendChild(el("div", "bc-sub", "Last 7 days" + (lastRange ? " · usual range " + Math.round(lastRange[0]) + "-" + Math.round(lastRange[1]) + " bpm" : "")));
    head.appendChild(tt);
    var close = el("button", "bc-close", "\u00d7");
    close.setAttribute("aria-label", "Close");
    head.appendChild(close);
    panel.appendChild(head);
    panel.appendChild(el("div", "bc-big", Math.round(vals[vals.length - 1]) + " bpm today"));

    var W = 340, H = 220, L = 34, R = 22, T = 16, B = 30;
    var lo = Math.min.apply(null, vals.concat(lastRange || [])) - 4;
    var hi = Math.max.apply(null, vals.concat(lastRange || [])) + 4;
    function X(i) { return L + i * ((W - L - R) / (vals.length - 1)); }
    function Y(v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); }
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("class", "bc-svg");
    function add(tag, attrs, text) {
      var n = document.createElementNS(NS, tag);
      Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
      if (text !== undefined) n.textContent = text;
      svg.appendChild(n);
      return n;
    }
    if (lastRange) {
      add("rect", { x: L, y: Y(lastRange[1]), width: W - L - R, height: Y(lastRange[0]) - Y(lastRange[1]), fill: "#E3F4EC", rx: 6 });
      add("text", { x: W - R - 4, y: Y(lastRange[1]) - 4, "text-anchor": "end", class: "bc-band" }, "your usual range");
    }
    [lo + 4, (lo + hi) / 2, hi - 4].forEach(function (v) {
      add("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "#EEF0F4" });
      add("text", { x: L - 6, y: Y(v) + 4, "text-anchor": "end", class: "bc-axis" }, String(Math.round(v)));
    });
    add("polyline", { points: vals.map(function (v, i) { return X(i).toFixed(1) + "," + Y(v).toFixed(1); }).join(" "),
      fill: "none", stroke: "#2B2E36", "stroke-width": 2.5, "stroke-linecap": "round", "stroke-linejoin": "round" });
    vals.forEach(function (v, i) {
      var out = lastRange && v > lastRange[1];
      var isLast = i === vals.length - 1;
      add("circle", { cx: X(i), cy: Y(v), r: isLast ? 6 : 4, fill: out ? "#F26A21" : "#2B2E36" });
      add("text", { x: X(i), y: Y(v) - 10, "text-anchor": "middle", class: out ? "bc-val out" : "bc-val" }, String(Math.round(v)));
      var lab = days ? new Date(days[i].date + "T12:00:00").toLocaleDateString("en-GB", { weekday: "short" }) : (isLast ? "Today" : "");
      add("text", { x: X(i), y: H - 8, "text-anchor": "middle", class: "bc-axis" }, isLast ? "Today" : lab);
    });
    panel.appendChild(svg);
    var above = lastRange ? vals.filter(function (v) { return v > lastRange[1]; }).length : 0;
    panel.appendChild(el("p", "bc-note", lastRange
      ? (above ? above + " of the last 7 days were above your usual range (orange). One reading is not a diagnosis; the pattern over days is what matters."
               : "All 7 days are within your usual range.")
      : "Daily resting heart rate from your history."));
    ov.appendChild(panel);
    function shut() { ov.remove(); document.removeEventListener("keydown", esc); }
    function esc(e) { if (e.key === "Escape") shut(); }
    close.addEventListener("click", shut);
    ov.addEventListener("click", function (e) { if (e.target === ov) shut(); });
    document.addEventListener("keydown", esc);
    $("app").scrollTop = 0;
    $("app").appendChild(ov);
    close.focus();
  }

  function sparkCard(vals) {
    var card = el("div", "spark");
    card.appendChild(el("div", "st", "Resting heart rate"));
    card.appendChild(el("div", "ss", "last 7 days"));
    var NS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 120 56");
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals);
    var span = hi - lo || 1;
    var pts = vals.map(function (v, i) {
      return [6 + i * (108 / 6), 50 - ((v - lo) / span) * 42];
    });
    var line = document.createElementNS(NS, "polyline");
    line.setAttribute("points", pts.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" "));
    line.setAttribute("fill", "none");
    line.setAttribute("stroke", "#2B2E36");
    line.setAttribute("stroke-width", "2");
    line.setAttribute("stroke-linecap", "round");
    line.setAttribute("stroke-linejoin", "round");
    svg.appendChild(line);
    var last = pts[pts.length - 1];
    var dot = document.createElementNS(NS, "circle");
    dot.setAttribute("cx", last[0].toFixed(1));
    dot.setAttribute("cy", last[1].toFixed(1));
    dot.setAttribute("r", "4");
    dot.setAttribute("fill", "#F26A21");
    svg.appendChild(dot);
    card.appendChild(svg);
    card.appendChild(el("div", "sv", Math.round(vals[vals.length - 1]) + " bpm today"));
    card.setAttribute("role", "button");
    card.setAttribute("tabindex", "0");
    card.setAttribute("aria-label", "Show resting heart rate chart larger");
    card.addEventListener("click", function () { openBigChart(vals); });
    card.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openBigChart(vals); } });
    return card;
  }

  // ---------- cards ----------
  function footLine(text) {
    var f = el("div", "foot-line");
    f.appendChild(icon("link"));
    f.appendChild(el("span", null, text));
    return f;
  }
  function listOf(items) {
    var ul = el("ul");
    (Array.isArray(items) ? items : []).forEach(function (t) { ul.appendChild(el("li", null, t)); });
    return ul;
  }

  function insightCard(c, withActions) {
    var card = el("div", "card insight sev-" + String(c.severity || "none").replace(/[^a-z_]/g, ""));
    card.appendChild(el("h3", null, c.title || c.headline));
    if (c.detail) card.appendChild(el("p", "snip", c.detail));
    var why = null;
    if (c.why_now) { why = el("div", "why", c.why_now); why.hidden = true; }
    var acts = el("div", "acts");
    if (withActions) acts.appendChild(btn("btn", "Start AirPods check-up", startCheckup));
    if (why) acts.appendChild(btn("link", "Why now?", function () { why.hidden = !why.hidden; }));
    if (acts.childNodes.length) card.appendChild(acts);
    if (why) card.appendChild(why);
    card.appendChild(footLine("your 30-day history"));
    return card;
  }

  function adviceCard(c) {
    var items = Array.isArray(c.items) ? c.items.map(String) : [];
    var timed = items.length && items.every(function (x) { return x.indexOf(" · ") > 0; });
    var card = el("div", "card advice" + (timed ? " plan" : ""));
    card.appendChild(el("h3", null, c.title));
    if (timed) {
      var ol = el("ol", "timeline");
      items.forEach(function (x) {
        var i = x.indexOf(" · ");
        var li = el("li", null);
        li.appendChild(el("span", "tl-time", x.slice(0, i)));
        li.appendChild(el("span", "tl-text", x.slice(i + 3)));
        ol.appendChild(li);
      });
      card.appendChild(ol);
      if (items.length > 4) {
        ol.classList.add("clipped");
        var more = btn("more", "Show all " + items.length + " steps", function () {
          ol.classList.remove("clipped");
          more.remove();
        });
        card.appendChild(more);
      }
      card.appendChild(footLine("built from your last 7 days"));
    } else {
      card.appendChild(listOf(items));
      card.appendChild(footLine("everyday advice"));
    }
    return card;
  }

  function quietCard(c) {
    var card = el("div", "card quiet");
    card.appendChild(el("h3", null, c.title));
    card.appendChild(listOf(c.items));
    card.appendChild(footLine("stayed quiet on"));
    return card;
  }

  function appointmentCard(c) {
    var card = el("div", "card appt sev-" + (c.urgency === "urgent" ? "urgent" : "see_doctor"));
    card.appendChild(el("h3", null, c.title || "Talk to a doctor"));
    if (c.reason) card.appendChild(el("p", "snip", c.reason));
    card.appendChild(el("p", "ask", "Pick a time. I won't book anything until you approve."));
    var slots = el("div", "slots");
    var all = [];
    var slotList = Array.isArray(c.slots) ? c.slots : [];
    var later = btn("ghost", "Not now");
    function lock() { all.forEach(function (x) { x.disabled = true; }); card.classList.remove("appt-open"); }
    slotList.forEach(function (s) {
      var label = String(s && s.label != null ? s.label : s);
      var b = btn("btn slot-book", "Yes, book " + label, function () {
        if (busy || !c.action_id) return;
        lock();
        approveBooking(c, label, all);
      });
      all.push(b);
      slots.appendChild(b);
    });
    all.push(later);
    card.appendChild(slots);
    later.addEventListener("click", function () {
      if (busy) return;
      lock();
      if (c.action_id) postJson("/agent/decline", { action_id: String(c.action_id) }).catch(function () {});
      addMsg("assistant", "No problem, nothing is booked. I'm here whenever you want to look at this again.");
    });
    var actions = el("div", "acts");
    actions.appendChild(later);
    card.appendChild(actions);
    card.appendChild(footLine(c.note || "demo booking"));
    return card;
  }

  function confirmCard(slot, r) {
    var card = el("div", "card confirm");
    card.appendChild(el("h3", null, "You're booked for " + slot));
    card.appendChild(el("div", "code", r.confirmation || ""));
    var rec = r.record || r.record_text || r.text || lastRecord;
    if (rec) card.appendChild(recordBody(rec, "Record sent with your booking"));
    card.appendChild(footLine(r.note || "demo booking"));
    return card;
  }

  function emergencyCard(c) {
    var card = el("div", "emergency");
    card.setAttribute("role", "alert");
    card.appendChild(el("h3", null, c.title || "Call for help now"));
    if (c.text) card.appendChild(el("p", null, c.text));
    (Array.isArray(c.actions) ? c.actions : []).forEach(function (a) {
      var tel = String((a && a.tel) || "").replace(/[^0-9+]/g, "");
      if (!tel) return;
      var link = el("a", "em-call", a.label || ("Call " + tel));
      link.setAttribute("href", "tel:" + tel);
      card.appendChild(link);
    });
    return card;
  }
  function renderCard(c) {
    switch (c && c.type) {
      case "insight": return insightCard(c, false);
      case "advice": return adviceCard(c);
      case "quiet": return quietCard(c);
      case "appointment": {
        if (openAppointment()) return null;   // already one on screen
        var ac = appointmentCard(c);
        if (ac) ac.classList.add("appt-open");
        return ac;
      }
      case "questions": return questionsCard(c);
      case "plan": return planCard(c);
      case "record": return recordCard(c.text);
      case "emergency": return emergencyCard(c);
      default: return null;
    }
  }
  function cardsRow(nodes) {
    if (!nodes.length) return null;
    var row = el("div", "cards" + (nodes.length === 1 ? " single" : ""));
    nodes.forEach(function (n) { row.appendChild(n); });
    return row;
  }

  // ---------- v30: Cardiaux cards (questions, plan, record) ----------
  function recordBody(text, label) {
    var d = el("details", "rec-d");
    d.appendChild(el("summary", null, label || "Your record for the doctor"));
    d.appendChild(el("pre", "rec-pre", text));
    return d;
  }
  function recordCard(text) {
    var card = el("div", "card rec");
    card.appendChild(el("h3", null, "Your record"));
    card.appendChild(recordBody(String(text || ""), "Show the record for your doctor"));
    card.appendChild(footLine("not a diagnosis"));
    return card;
  }
  function questionsCard(c) {
    var card = el("div", "card qs");
    card.appendChild(el("h3", null, c.title || "A few questions"));
    var picked = {};
    var qs = Array.isArray(c.questions) ? c.questions : [];
    var send = btn("btn", "Send answers", null);
    send.disabled = true;
    qs.forEach(function (q) {
      var box = el("div", "q");
      box.appendChild(el("p", "q-t", q.text));
      var opts = el("div", "slots");
      var chips = [];
      (Array.isArray(q.options) ? q.options : []).forEach(function (o) {
        var b = btn("slot", o, function () {
          picked[q.id] = String(o);
          chips.forEach(function (x) { x.classList.toggle("sel", x === b); x.setAttribute("aria-pressed", String(x === b)); });
          send.disabled = Object.keys(picked).length === 0;
        });
        b.setAttribute("aria-pressed", "false");
        chips.push(b);
        opts.appendChild(b);
      });
      box.appendChild(opts);
      card.appendChild(box);
    });
    var acts = el("div", "acts");
    acts.appendChild(send);
    card.appendChild(acts);
    send.addEventListener("click", function () {
      if (busy) return;
      send.disabled = true;
      Array.prototype.forEach.call(card.querySelectorAll(".slot"), function (x) { x.disabled = true; });
      sendAnswers(picked);
    });
    card.appendChild(footLine("from NICE guidance question banks"));
    return card;
  }
  function planCard(c) {
    var card = el("div", "card plan planw");
    card.appendChild(el("h3", null, c.title || (c.kind === "meal" ? "Meal plan" : "Exercise plan")));
    var days = Array.isArray(c.days) ? c.days : [];
    var list = el("div", "pdays clipped");
    days.forEach(function (d) {
      var row = el("div", "pday");
      row.appendChild(el("span", "pd", d.day));
      row.appendChild(el("span", "pi", (Array.isArray(d.items) ? d.items : []).join(" · ")));
      list.appendChild(row);
    });
    card.appendChild(list);
    var extra = el("div", "pextra");
    extra.hidden = true;
    if (Array.isArray(c.notes) && c.notes.length) extra.appendChild(listOf(c.notes));
    if (Array.isArray(c.shopping) && c.shopping.length) {
      extra.appendChild(el("div", "sh-h", "Shopping list"));
      extra.appendChild(listOf(c.shopping));
    }
    card.appendChild(extra);
    if (days.length > 2 || extra.childNodes.length) {
      var more = btn("more", "Show the week", function () {
        var open = list.classList.contains("clipped");
        list.classList.toggle("clipped", !open);
        extra.hidden = open;
        more.textContent = open ? "Hide the week" : "Show the week";
        if (open) scrollDown();
      });
      card.appendChild(more);
    }
    card.appendChild(footLine(c.kind === "meal" ? "Mediterranean, vegetarian, 15 minutes" : "150 minutes a week, talk test"));
    return card;
  }

  // ---------- v30: answers, intents, actions ----------
  function sendAnswers(answers) {
    lastAnswers = answers;
    var txt = "Here are my answers.";
    history.push({ role: "user", content: txt });
    addUser(txt);
    sendToAgent(null, { answers: answers }, function () {
      setBusy(true, "Writing your record…");
      postJson("/agent/record", { checkin: checkin, answers: answers }).then(function (r) {
        setBusy(false);
        setChip("done");
        if (r && r.text) {
          lastRecord = String(r.text);
          var row = cardsRow([recordCard(lastRecord)]);
          host().appendChild(row);
          row.classList.add("rise");
          placeActions();
        }
        revealAnswer();
      }).catch(function () {
        setBusy(false);
        setChip("failed");
        addMsg("err", "I couldn't write the record just now. Please try again.");
      });
    });
  }
  // One appointment card per conversation: reuse the open one instead of showing a second.
  function openAppointment() {
    var cards = Array.prototype.slice.call(document.querySelectorAll("#thread .appt-open"));
    return cards.length ? cards[cards.length - 1] : null;
  }
  function sendIntent(intent, label) {
    if (busy) return;
    if (intent === "book") {
      var open = openAppointment();
      if (open) {
        open.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
        open.classList.remove("appt-flash"); void open.offsetWidth; open.classList.add("appt-flash");
        return;
      }
    }
    history.push({ role: "user", content: label });
    addUser(label);
    sendToAgent(null, { intent: intent });
  }
  function placeActions() {
    if (!checkin) return;
    if (!actionsRow) {
      actionsRow = el("div", "actions-row");
      var defs = [["AirPods check-up", "checkup"], ["Answer Cardiaux's questions", "doctor_questions"], ["Exercise plan", "exercise_plan"], ["Meal plan", "meal_plan"]];
      if (checkin.colour === "red" || checkin.should_book) defs.unshift(["Book a doctor", "book"]);
      defs.forEach(function (d) {
        actionsRow.appendChild(btn("ghost act-btn" + (d[1] === "book" ? " primary" : ""), d[0], function () {
          if (d[1] === "checkup") { startCheckup(); return; }
          sendIntent(d[1], d[0]);
        }));
      });
    }
    host().appendChild(actionsRow);
  }

  // ---------- v30: daily heart check ----------
  var COL = { green: "#2E9E6B", amber: "#E3A008", red: "#D64545", no_verdict: "#8B8F99" };
  var COLNAME = { green: "Green", amber: "Amber", red: "Red", no_verdict: "No verdict" };
  var NS = "http://www.w3.org/2000/svg";
  function svgEl(svg, tag, attrs, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined) n.textContent = text;
    svg.appendChild(n);
    return n;
  }
  function chart24(ck) {
    // Style after the reference: dark panel, smooth glowing line, fading fill, dotted grid,
    // monospaced axis on the right, a dot on the latest value.
    var raw = (ck.last24h || []).filter(function (p) { return p && isFinite(Number(p.hr)); });
    var W = 340, H = 150, L = 10, R = 34, T = 12, B = 22;
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("class", "hc-svg hc-light");
    if (raw.length < 2) return svg;
    var f = ck.features || {};
    // light 3-point smoothing so the curve reads as a trend, not noise
    var vals = raw.map(function (p, i) {
      var a = raw[Math.max(0, i - 1)].hr, b = raw[i].hr, c = raw[Math.min(raw.length - 1, i + 1)].hr;
      return (Number(a) + 2 * Number(b) + Number(c)) / 4;
    });
    var ref = isFinite(f.usual_resting) ? Number(f.usual_resting) : null;
    var lo = Math.min.apply(null, vals.concat(ref != null ? [ref] : [])), hi = Math.max.apply(null, vals);
    var pad = (hi - lo) * 0.12 || 4; lo = Math.floor(lo - pad); hi = Math.ceil(hi + pad);
    function X(i) { return L + i * ((W - L - R) / (vals.length - 1)); }
    function Y(v) { return T + (H - T - B) * (1 - (v - lo) / (hi - lo)); }
    var defs = svgEl(svg, "defs", {});
    var gid = "hcg" + Math.random().toString(36).slice(2, 7);
    var grad = svgEl(defs, "linearGradient", { id: gid, x1: 0, y1: 0, x2: 0, y2: 1 });
    svgEl(grad, "stop", { offset: "0%", "stop-color": "#2B2E36", "stop-opacity": 0.09 });
    svgEl(grad, "stop", { offset: "100%", "stop-color": "#2B2E36", "stop-opacity": 0 });
    var glow = svgEl(defs, "filter", { id: gid + "f", x: "-20%", y: "-20%", width: "140%", height: "140%" });
    svgEl(glow, "feGaussianBlur", { stdDeviation: 2.2, result: "b" });
    var mg = svgEl(glow, "feMerge", {});
    svgEl(mg, "feMergeNode", { in: "b" }); svgEl(mg, "feMergeNode", { in: "SourceGraphic" });
    // dotted grid + right axis
    for (var g = 0; g < 4; g++) {
      var v = lo + (hi - lo) * (g / 3);
      svgEl(svg, "line", { x1: L, x2: W - R + 2, y1: Y(v), y2: Y(v), stroke: "#E3E6EC", "stroke-dasharray": "1.5 4", "stroke-linecap": "round" });
      svgEl(svg, "text", { x: W - 2, y: Y(v) + 3.5, "text-anchor": "end", class: "hc-ax" }, String(Math.round(v)));
    }
    ["00:00", "06:00", "12:00", "18:00"].forEach(function (t, k) {
      svgEl(svg, "text", { x: L + k * ((W - L - R) / 4), y: H - 5, class: "hc-ax" }, t);
    });
    // smooth path (Catmull-Rom -> cubic Bezier)
    var P = vals.map(function (v, i) { return [X(i), Y(v)]; });
    var d = "M" + P[0][0].toFixed(1) + "," + P[0][1].toFixed(1);
    for (var i = 0; i < P.length - 1; i++) {
      var p0 = P[Math.max(0, i - 1)], p1 = P[i], p2 = P[i + 1], p3 = P[Math.min(P.length - 1, i + 2)];
      var c1x = p1[0] + (p2[0] - p0[0]) / 6, c1y = p1[1] + (p2[1] - p0[1]) / 6;
      var c2x = p2[0] - (p3[0] - p1[0]) / 6, c2y = p2[1] - (p3[1] - p1[1]) / 6;
      d += " C" + c1x.toFixed(1) + "," + c1y.toFixed(1) + " " + c2x.toFixed(1) + "," + c2y.toFixed(1) + " " + p2[0].toFixed(1) + "," + p2[1].toFixed(1);
    }
    var floor = (H - B).toFixed(1);
    svgEl(svg, "path", { d: d + " L" + P[P.length - 1][0].toFixed(1) + "," + floor + " L" + P[0][0].toFixed(1) + "," + floor + " Z",
      fill: "url(#" + gid + ")", class: "hc-fill" });
    if (ref != null) {
      svgEl(svg, "line", { x1: L, x2: W - R + 2, y1: Y(ref), y2: Y(ref), stroke: "#A3A9B4", "stroke-dasharray": "4 4", "stroke-width": 1 });
      svgEl(svg, "text", { x: L + 2, y: Y(ref) - 6, class: "hc-ref" }, "your usual resting " + Math.round(ref));
    }
    var line = svgEl(svg, "path", { d: d, fill: "none", stroke: "#2B2E36", "stroke-width": 2, "stroke-linecap": "round",
      "stroke-linejoin": "round", pathLength: 1, "stroke-dasharray": 1, "stroke-dashoffset": 1, class: "hc-line" });
    var last = P[P.length - 1];
    svgEl(svg, "circle", { cx: last[0], cy: last[1], r: 3.4, fill: "#fff", stroke: "#2B2E36", "stroke-width": 2, class: "hc-dot" });
    svg._line = line;
    return svg;
  }
  function countUp(node, to, ms, ring, circ, col) {
    var t0 = null;
    function step(ts) {
      if (t0 == null) t0 = ts;
      var k = Math.min(1, (ts - t0) / ms);
      var e = 1 - Math.pow(1 - k, 3);
      node.textContent = String(Math.round(to * e));
      ring.setAttribute("stroke-dashoffset", String(circ * (1 - (to / 100) * e)));
      if (k < 1) requestAnimationFrame(step);
    }
    if (reduceMotion || ms <= 0) { node.textContent = String(to); ring.setAttribute("stroke-dashoffset", String(circ * (1 - to / 100))); return; }
    requestAnimationFrame(step);
  }
  // One plain sentence per score part, from the numbers (no jargon).
  function plainPart(p, f) {
    var r = function (x) { return Math.round(Number(x)); };
    if (p.id === "change" && isFinite(f.resting_3d) && isFinite(f.usual_resting)) {
      var d = r(f.resting_3d) - r(f.usual_resting);
      return d > 0 ? r(f.resting_3d) + " beats a minute at rest lately, " + d + " more than your usual " + r(f.usual_resting)
                   : "At rest you are at your usual " + r(f.usual_resting) + " beats a minute";
    }
    if (p.id === "level" && isFinite(f.resting_3d))
      return r(f.resting_3d) + " at rest. Under 60 is ideal for most adults";
    if (p.id === "dip" && isFinite(f.dip_pct))
      return "Your heart slows " + r(f.dip_pct) + "% at night" + (isFinite(f.usual_dip_pct) ? " (usually " + r(f.usual_dip_pct) + "%)" : "") + ". More slowing means better rest";
    return "";
  }
  function checkinCard(ck, onDone) {
    var col = COL[ck.colour] || COL.no_verdict;
    var score = Math.max(0, Math.min(100, Math.round(Number(ck.score) || 0)));
    var card = el("div", "hc");
    card.style.setProperty("--hc", col);
    var head = el("div", "hc-head");
    head.appendChild(el("span", "hc-t", "Last 24 hours"));
    var f = ck.features || {};
    if (isFinite(f.avg_24h)) head.appendChild(el("span", "hc-s", "average " + Math.round(f.avg_24h) + " · peak " + Math.round(f.peak_24h) + " bpm"));
    card.appendChild(head);
    var svg = chart24(ck);
    card.appendChild(svg);

    var mid = el("div", "hc-mid hc-hid");
    var circ = 2 * Math.PI * 44;
    var ringBox = el("div", "hc-ring");
    var rs = document.createElementNS(NS, "svg");
    rs.setAttribute("viewBox", "0 0 100 100");
    svgEl(rs, "circle", { cx: 50, cy: 50, r: 44, fill: "none", stroke: "#EEF0F4", "stroke-width": 9 });
    var rf = svgEl(rs, "circle", { cx: 50, cy: 50, r: 44, fill: "none", stroke: col, "stroke-width": 9, "stroke-linecap": "round",
      "stroke-dasharray": circ.toFixed(2), "stroke-dashoffset": circ.toFixed(2), transform: "rotate(-90 50 50)" });
    ringBox.appendChild(rs);
    var num = el("div", "hc-num");
    var big = el("b", null, ck.colour === "no_verdict" ? "–" : "0");
    num.appendChild(big);
    num.appendChild(el("small", null, COLNAME[ck.colour] || ""));
    ringBox.appendChild(num);
    mid.appendChild(ringBox);

    var parts = el("div", "hc-parts");
    var fills = [];
    (ck.parts || []).forEach(function (p) {
      var row = el("div", "hc-part");
      var lab = el("div", "hc-pl");
      lab.appendChild(el("span", null, p.label));
      lab.appendChild(el("b", null, Math.round(p.lost) ? "lost " + Math.round(p.lost) + " pts" : "no points lost"));
      row.appendChild(lab);
      var bar = el("div", "hc-bar");
      var fill = el("i");
      fill.style.background = col;
      bar.appendChild(fill);
      row.appendChild(bar);
      if (p.detail) row.title = String(p.detail);
      var plain = plainPart(p, ck.features || {});
      if (plain) row.appendChild(el("div", "hc-pd", plain));
      fills.push([fill, p.max ? Math.min(100, 100 * p.lost / p.max) : 0]);
      parts.appendChild(row);
    });
    mid.appendChild(parts);
    card.appendChild(mid);

    var low = el("div", "hc-low hc-hid");
    if (ck.rule_text) low.appendChild(el("p", "hc-rule", ck.rule_text));
    var chips = el("div", "hc-chips");
    chips.appendChild(el("span", "hc-chip risk", ck.risk_tier === "higher" ? "Higher-risk lines" : "Standard lines"));
    if (ck.person && ck.person.source === "simulated") chips.appendChild(el("span", "hc-chip", "simulated data"));
    low.appendChild(chips);
    low.appendChild(el("p", "hc-foot", "Rules decided this; Cardiaux explains it."));
    card.appendChild(low);

    var fast = reduceMotion;
    function after(ms, fn) { setTimeout(fn, fast ? 0 : ms); }
    if (svg._line) {
      svg._line.getBoundingClientRect();
      svg._line.style.transition = fast ? "none" : "stroke-dashoffset 1.3s ease";
      requestAnimationFrame(function () { svg._line.style.strokeDashoffset = "0"; });
    }
    after(svg._line ? 1400 : 0, function () {
      mid.classList.remove("hc-hid");
      if (ck.colour !== "no_verdict") countUp(big, score, 1000, rf, circ, col);
      else rf.setAttribute("stroke-dashoffset", String(circ));
      fills.forEach(function (x, i) { setTimeout(function () { x[0].style.width = x[1].toFixed(0) + "%"; }, fast ? 0 : 200 + i * 150); });
    });
    after(2500, function () { low.classList.remove("hc-hid"); scrollDown(); });
    after(3300, onDone);
    return card;
  }
  function startHeartCheck(startBtn, scenario, sayText) {
    if (busy || checkin) return;
    busy = true;
    startBtn.disabled = true;
    api(scenario ? "/checkin?scenario=" + encodeURIComponent(scenario) : "/checkin").then(function (ck) {
      busy = false;
      checkin = ck;
      if (checkin && checkin.person && userName()) checkin.person.name = userName();
      if (checkin && emergencyContact()) checkin.emergency_contact = emergencyContact();
      var st = $("start");
      if (st) st.remove();
      newTurn();
      var card = checkinCard(ck, function () {
        history.push({ role: "user", content: "Here is my daily heart check." });
        sendToAgent(null, null, function () {
          var s = $("scroll");
          var top = card.getBoundingClientRect().top - s.getBoundingClientRect().top + s.scrollTop - 10;
          s.scrollTo({ top: Math.max(0, top), behavior: reduceMotion ? "auto" : "smooth" });
          if (sayText) setTimeout(function () { say(sayText); }, 500);
        });
      });
      host().appendChild(card);
      card.classList.add("rise");
      var s = $("scroll");
      var top = card.getBoundingClientRect().top - s.getBoundingClientRect().top + s.scrollTop - 10;
      s.scrollTo({ top: Math.max(0, top), behavior: reduceMotion ? "auto" : "smooth" });
    }).catch(function () {
      busy = false;
      startBtn.disabled = false;
      var e = $("start-err");
      if (e) e.textContent = "I couldn't load your check just now. Please try again.";
    });
  }
  function startState() {
    var t = $("thread");
    var intro = $("intro");
    intro.appendChild(el("p", "intro-h", "Hey, I am Cardiaux."));
    intro.appendChild(el("p", "intro-d", greeting() + " " + (userName() || "there") + ", ready for your daily heart check?"));
    var box = el("div", "start");
    box.id = "start";
    var b = btn("hc-go", "Check my heart", function () { startHeartCheck(b); });
    box.appendChild(b);
    box.appendChild(el("p", "start-err", "")).id = "start-err";
    t.appendChild(box);
    box.classList.add("rise");
    $("scroll").scrollTop = 0;
  }

  // ---------- actions ----------
  function approveBooking(c, slot, controls) {
    setBusy(true, "Booking your slot…");
    postJson("/agent/book", { action_id: String(c.action_id), slot: slot, reason: String(c.reason || ""), record: lastRecord || undefined })
      .then(function (r) {
        setBusy(false);
        if (!r || !r.ok) throw new Error("not ok");
        setChip("done");
        var row = cardsRow([confirmCard(slot, r)]);
        host().appendChild(row);
        scrollDown();
      }).catch(function () {
        setBusy(false);
        setChip("failed");
        controls.forEach(function (x) { x.disabled = false; });
        addMsg("err", "Couldn't book that slot. Please try again.");
      });
  }

  function renderReply(r) {
    var h = host();
    var before = h.children.length;
    setTimeout(function () {
      Array.prototype.slice.call(h.children, before).forEach(function (n, i) {
        n.classList.add("rise");
        n.style.animationDelay = (i * 90) + "ms";
      });
    }, 0);
    (r.cards || []).forEach(function (c) { if (c && c.type === "emergency") { var e = emergencyCard(c); if (e) h.appendChild(e); } });
    if (r.steps && r.steps.length) h.appendChild(toolsRow(r.steps));
    var reply = typeof r.reply === "string" ? r.reply : "";
    if (reply) {
      history.push({ role: "assistant", content: reply.slice(0, 2000) });
      h.appendChild(el("div", "msg assistant", personalise(reply)));
    }
    var series = findSeries(r);
    var lastQ = (history.filter(function (m) { return m.role === "user"; }).slice(-1)[0] || {}).content || "";
    if (series && /why|pourquoi|trend|tendance|last 7|week/i.test(lastQ)) h.appendChild(sparkCard(series));
    var nodes = [];
    (r.cards || []).forEach(function (c) {
      if (c && c.type === "emergency") return;
      var n = renderCard(c);
      if (!n) return;
      if (n.classList.contains("plan") || n.classList.contains("qs") || n.classList.contains("rec")) { var solo = cardsRow([n]); h.appendChild(solo); } else nodes.push(n);
    });
    var row = cardsRow(nodes);
    if (row) h.appendChild(row);
  }

  function sendToAgent(checkup, extra, done) {
    busy = true;
    $("send").disabled = true;
    // brief Todo state before the request goes out
    setTimeout(function () {
      setBusy(true);
      var payload = { messages: history.slice(-20), checkup: checkup || null };
      if (checkin) payload.checkin = checkin;
      Object.keys(extra || {}).forEach(function (k) { payload[k] = extra[k]; });
      postJson("/agent/chat", payload)
        .then(function (r) {
          setBusy(false);
          renderReply(r || {});
          setChip("done");
          placeActions();
          if (done) done(r || {}); else revealAnswer();
        }).catch(function () {
          setBusy(false);
          setChip("failed");
          addMsg("err", "I couldn't reach the assistant just now. Please try again.");
        });
    }, 350);
  }

  function say(text) {
    text = String(text || "").trim().slice(0, 2000);
    if (!text || busy) return;
    if (/^i'd like to do the 15-second check-up\.?$/i.test(text)) { startCheckup(); return; }
    history.push({ role: "user", content: text });
    addUser(text);
    sendToAgent(null);
  }

  // ---------- ideas sheet ----------
  function ideasSheet() {
    if (busy) return;
    var body = openSheet("Ideas");
    body.appendChild(el("p", "note", "Loading…"));
    api("/agent/ideas").then(function (r) {
      body.textContent = "";
      var items = r && Array.isArray(r.items) ? r.items : [];
      if (!items.length) { body.appendChild(el("p", "note", "No ideas right now.")); return; }
      items.slice(0, 6).forEach(function (it) {
        body.appendChild(btn("idea-row", it.title, function () {
          $("sheet").hidden = true;
          if (busy) return;
          if (/15-second|60-second|check-up/i.test(String(it.title))) { startCheckup(); return; }
          say(it.prompt || it.title);
        }));
      });
    }).catch(function () { body.textContent = ""; body.appendChild(el("p", "note", "Couldn't load ideas.")); });
  }

  // ---------- check-up ----------
  var cu = null;
  function median(a) {
    var s = a.slice().sort(function (x, y) { return x - y; });
    var m = s.length >> 1;
    return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2);
  }
  function cuRender() {
    $("cu-icon").hidden = live.detect === "streaming";
    $("cu-bpm").textContent = live.bpm != null ? live.bpm : "--";
    $("cu-src").textContent = live.detect !== "streaming" ? live.message : live.source ? "Reading from " + SRC[live.source] : "Waiting for a signal…";
    $("cu-hint").textContent = live.source === "garmin"
      ? "Hold still: your movement can skew the Garmin reading."
      : "Sit still, breathe normally.";
  }
  function startCheckup() {
    if (busy || cu) return;
    var T = 15;
    $("sheet").hidden = true;
    closeMenu();
    cu = { left: T, readings: [], sources: [], timer: null, started: false };
    $("app").scrollTop = 0;
    $("checkup").hidden = false;
    $("ring-fg").style.strokeDashoffset = "565.5";
    $("secs").textContent = "\u2013";
    var eye = document.querySelector("#checkup .eyebrow");
    function waitingText() { eye.textContent = live.message; }
    waitingText();
    cuRender();
    listeners.push(cuRender);
    // The countdown starts only once the AirPods are detected, and pauses if they drop out.
    cu.timer = setInterval(function () {
      if (!live.airpods) {
        if (cu.started) eye.textContent = "Paused: " + live.message; else waitingText();
        return;
      }
      if (!cu.started) { cu.started = true; $("ring-fg").style.strokeDashoffset = "0"; $("secs").textContent = T; }
      eye.textContent = "AirPods check-up";
      if (live.bpm != null) { cu.readings.push(live.bpm); cu.sources.push(live.source); }
      cu.left -= 1;
      $("secs").textContent = Math.max(cu.left, 0);
      $("ring-fg").style.strokeDashoffset = String(565.5 * (1 - cu.left / T));
      if (cu.left <= 0) finishCheckup(T);
    }, 1000);
  }
  function endCheckupUI() {
    if (cu) clearInterval(cu.timer);
    listeners = listeners.filter(function (f) { return f !== cuRender; });
    $("checkup").hidden = true;
  }
  function finishCheckup(T) {
    var r = cu;
    endCheckupUI();
    cu = null;
    if (r.readings.length < 5) {
      addMsg("err", "I didn't get enough heart-rate readings. Check your AirPods or Garmin and try again.");
      return;
    }
    var gar = r.sources.filter(function (s) { return s === "garmin"; }).length;
    var src = gar * 2 > r.sources.length ? "garmin" : "airpods";
    var result = { bpm: median(r.readings), source: src, seconds: T, samples: r.readings.length };
    history.push({ role: "user", content: "I just did my AirPods check-up." });
    addUser("I just did my AirPods check-up. (" + result.bpm + " bpm, " + SRC[src] + ")");
    sendToAgent(result);
  }
  $("cu-cancel").addEventListener("click", function () { endCheckupUI(); cu = null; });

  // ---------- menu + sheets ----------
  function closeMenu() { $("menu").hidden = true; $("menu-btn").setAttribute("aria-expanded", "false"); }
  $("menu-btn").addEventListener("click", function (e) {
    e.stopPropagation();
    var open = $("menu").hidden;
    $("menu").hidden = !open;
    $("menu-btn").setAttribute("aria-expanded", String(open));
  });
  document.addEventListener("click", closeMenu);

  // Proof for the judges: which model answered, through which gateway, and credits left.
  function aiSheet() {
    closeMenu();
    var body = openSheet("Claude via Qovery");
    body.appendChild(el("p", "note", "Checking the gateway…"));
    api("/ai/status?check=true").then(function (r) {
      body.textContent = "";
      var c = (r && r.credits) || {};
      var rows = [
        ["Gateway", r.gateway_host || "-", r.via_qovery ? "Qovery AI gateway" : ""],
        ["Model", r.model_served || r.model_requested || "-", r.provider || ""],
        ["Credits left", c.left_usd != null ? "$" + c.left_usd.toFixed(2) + " of $" + (c.budget_usd || 0).toFixed(0) : "-",
          c.answers_left_estimate != null ? "about " + c.answers_left_estimate.toLocaleString("en-GB") + " answers" : ""],
        ["Last call", r.last_call_at ? new Date(r.last_call_at * 1000).toLocaleTimeString("en-GB") : "-", r.last_call_id ? "id " + String(r.last_call_id).slice(0, 8) : ""],
        ["Calls since start", String(r.calls_since_start || 0), r.last_call_cost_usd != null ? "last one $" + r.last_call_cost_usd : ""]
      ];
      rows.forEach(function (x) {
        var row = el("div", "ai-row");
        row.appendChild(el("span", "ai-k", x[0]));
        var v = el("span", "ai-v");
        v.appendChild(el("b", null, x[1]));
        if (x[2]) v.appendChild(el("small", null, x[2]));
        row.appendChild(v);
        body.appendChild(row);
      });
      body.appendChild(el("p", "note", (c.enough_for_demo ? "Enough credit for the demo. " : "Low credit. ") +
        "Values come from the gateway's own response headers on a real Claude call. The key is never shown."));
    }).catch(function () { body.textContent = ""; body.appendChild(el("p", "note", "Couldn't reach the gateway right now.")); });
  }

  function openSheet(title) {
    closeMenu();
    $("sheet-title").textContent = title;
    $("sheet-body").textContent = "";
    $("sheet").hidden = false;
    return $("sheet-body");
  }
  $("sheet-close").addEventListener("click", function () { $("sheet").hidden = true; });
  $("sheet").addEventListener("click", function (e) { if (e.target === $("sheet")) $("sheet").hidden = true; });

  function memorySheet() {
    var body = openSheet("What Cardiaux remembers");
    body.appendChild(el("p", "note", "Loading…"));
    api("/agent/memory").then(function (r) {
      body.textContent = "";
      var items = r && Array.isArray(r.items) ? r.items : [];
      if (!items.length) { body.appendChild(el("p", "note", "Cardiaux isn't remembering anything yet.")); return; }
      items.forEach(function (it) {
        var row = el("div", "mem");
        row.appendChild(el("span", "mem-text", it.text));
        var f = btn("link forget", "Forget", function () {
          f.disabled = true;
          api("/agent/memory/" + encodeURIComponent(String(it.id)), { method: "DELETE" })
            .then(function () { row.remove(); })
            .catch(function () { f.disabled = false; f.textContent = "Try again"; });
        });
        row.appendChild(f);
        body.appendChild(row);
      });
    }).catch(function () { body.textContent = ""; body.appendChild(el("p", "note", "Couldn't load memory.")); });
  }

  var STATUS = { done: "Done", waiting_approval: "Waiting for approval", declined: "Declined" };
  function activitySheet() {
    var body = openSheet("Activity");
    body.appendChild(el("p", "note", "Loading…"));
    api("/agent/activity").then(function (r) {
      body.textContent = "";
      var items = r && Array.isArray(r.items) ? r.items : [];
      if (!items.length) { body.appendChild(el("p", "note", "Nothing yet.")); return; }
      items.forEach(function (it) {
        var row = el("div", "act");
        var d = new Date((Number(it.t) || 0) * 1000);
        var hh = ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
        row.appendChild(el("span", "act-t", hh));
        row.appendChild(el("span", "act-text", it.text));
        var st = String(it.status || "done").replace(/[^a-z_]/g, "");
        row.appendChild(el("span", "chip st-" + st, STATUS[st] || st));
        body.appendChild(row);
      });
    }).catch(function () { body.textContent = ""; body.appendChild(el("p", "note", "Couldn't load activity.")); });
  }
  function resetConversation() {
    var t = $("thread");
    Array.prototype.slice.call(t.children).forEach(function (n) {
      if (n.id !== "stamp" && n.id !== "pill" && n.id !== "intro") n.remove();
    });
    history = []; checkin = null; curTurn = null; lastUser = null; lastRecord = ""; lastAnswers = null; actionsRow = null;
    setBusy(false);
    $("app").setAttribute("data-status", "neutral");
    $("scroll").scrollTop = 0;
  }
  function runScenarioRaw(it) {
    $("sheet").hidden = true;
    closeMenu();
    if (cu) { endCheckupUI(); cu = null; }
    resetConversation();
    var b = btn("hc-go", "Check my heart", function () {});
    var err = el("p", "start-err", "");
    err.id = "start-err";
    var box = el("div", "start"); box.id = "start"; box.appendChild(b); box.appendChild(err);
    $("thread").appendChild(box);
    startHeartCheck(b, it.id, it.say || null);
  }
  // ---- Conversations: one DOM thread + state snapshot per id, kept in memory ----
  var CONV_GROUPS = [
    ["Needs attention", ["tom_red", "chest_pain", "fainting", "tachycardia", "heart_failure", "unsafe_ask"]],
    ["All good", ["calm_green", "beta_blocker", "no_data"]]
  ];
  var CONV_COLOR = { tom_red: "#D64545", chest_pain: "#D64545", fainting: "#D64545", tachycardia: "#E3A008", heart_failure: "#E3A008", unsafe_ask: "#E3A008", calm_green: "#2E9E6B", beta_blocker: "#2E9E6B", no_data: "" };
  var convs = {};        // id -> {nodes, st, ran, title}
  var curConv = "today";
  var scnCache = {};
  function snapState() { return { history: history, checkin: checkin, curTurn: curTurn, lastUser: lastUser, lastRecord: lastRecord, lastAnswers: lastAnswers, actionsRow: actionsRow, status: $("app").getAttribute("data-status") }; }
  function loadState(s) { history = s.history; checkin = s.checkin; curTurn = s.curTurn; lastUser = s.lastUser; lastRecord = s.lastRecord; lastAnswers = s.lastAnswers; actionsRow = s.actionsRow; $("app").setAttribute("data-status", s.status || "neutral"); }
  function firstSentence(nodes) {
    for (var i = nodes.length - 1; i >= 0; i--) {
      var n = nodes[i];
      var m = n.nodeType === 1 && n.classList.contains("msg") && n.classList.contains("assistant") ? [n] : (n.querySelectorAll ? Array.prototype.slice.call(n.querySelectorAll(".msg.assistant")).reverse() : []);
      for (var k = 0; k < m.length; k++) {
        var t = (m[k].textContent || "").trim();
        if (t && m[k].id !== "intro") { var s = t.match(/^.*?[.!?](\s|$)/); return (s ? s[0] : t).trim(); }
      }
    }
    return "";
  }
  function stashCurrent() {
    var c = convs[curConv] || (convs[curConv] = { ran: curConv === "today" });
    c.nodes = Array.prototype.slice.call($("thread").childNodes);
    c.st = snapState();
    c.nodes.forEach(function (n) { $("thread").removeChild(n); });
  }
  function currentNodes() { return curConv && convs[curConv] && convs[curConv].nodes ? convs[curConv].nodes : Array.prototype.slice.call($("thread").childNodes); }
  function setHeaderTitle(t) { var e = $("top-title"); e.hidden = !t; e.textContent = t || ""; }
  function openConversation(id, it) {
    $("sheet").hidden = true;
    closeMenu();
    if (id === curConv) { return; }
    if (cu) { endCheckupUI(); cu = null; }
    stashCurrent();
    curConv = id;
    var c = convs[id];
    if (c && c.nodes) {
      c.nodes.forEach(function (n) { $("thread").appendChild(n); });
      loadState(c.st);
      c.nodes = null;
      setBusy(false);
      $("scroll").scrollTop = $("scroll").scrollHeight;
    } else {
      c = convs[id] = { ran: true };
      runScenarioRaw(it || { id: id });
    }
    setHeaderTitle(id === "today" ? "" : personalise((it && it.title) || (scnCache[id] && scnCache[id].title) || id));
  }
  function runScenario(it) { openConversation(it.id, it); }
  function convRow(body, id, title, preview, color) {
    var row = btn("idea-row scn-row conv-row" + (id === curConv ? " conv-cur" : ""), "", function () { openConversation(id, scnCache[id]); });
    var d = el("span", "conv-dot"); if (color) d.style.background = color; row.appendChild(d);
    var t = el("span", "conv-txt");
    t.appendChild(el("span", "scn-t", personalise(title)));
    if (preview) t.appendChild(el("span", "conv-p", personalise(preview)));
    row.appendChild(t);
    body.appendChild(row);
  }
  function scenariosSheet() {
    var body = openSheet("Conversations");
    body.appendChild(el("p", "note", "Loading…"));
    api("/scenarios").then(function (r) {
      body.textContent = "";
      var items = r && Array.isArray(r.items) ? r.items : [];
      items.forEach(function (it) { scnCache[it.id] = it; });
      var tn = currentNodes();
      body.appendChild(el("div", "conv-h", "Today"));
      var todayPrev = curConv === "today" ? firstSentence(tn) : (convs.today && convs.today.nodes ? firstSentence(convs.today.nodes) : "");
      convRow(body, "today", "Today", todayPrev || "Your live conversation", "");
      CONV_GROUPS.forEach(function (g) {
        body.appendChild(el("div", "conv-h", g[0]));
        g[1].forEach(function (id) {
          var it = scnCache[id];
          if (!it) return;
          var c = convs[id];
          var nodes = id === curConv ? tn : (c && c.nodes);
          var prev = (nodes && firstSentence(nodes)) || it.what_it_shows || "";
          convRow(body, id, it.title, prev, CONV_COLOR[id]);
        });
      });
      if (!items.length) body.appendChild(el("p", "note", "No conversations available."));
    }).catch(function () { body.textContent = ""; body.appendChild(el("p", "note", "Couldn't load conversations.")); });
  }
  $("conv-btn").addEventListener("click", scenariosSheet);
  var DEMO = false;
  try {
    if (new URLSearchParams(location.search).get("demo") === "1") sessionStorage.setItem("cardiaux_demo", "1");
    DEMO = sessionStorage.getItem("cardiaux_demo") === "1";
  } catch (e) { DEMO = /[?&]demo=1/.test(location.search); }
  if (!DEMO) { $("conv-btn").hidden = true; $("conv-btn").style.display = "none"; $("menu-scenarios").hidden = true; $("menu-scenarios").style.display = "none"; }
  $("menu-scenarios").addEventListener("click", scenariosSheet);
  $("menu-memory").addEventListener("click", memorySheet);
  $("menu-activity").addEventListener("click", activitySheet);
  $("menu-ai").addEventListener("click", aiSheet);
  $("menu-checkup").addEventListener("click", startCheckup);
  $("cmd-btn").addEventListener("click", ideasSheet);

  // ---------- wiring ----------
  $("composer").addEventListener("submit", function (e) {
    e.preventDefault();
    var v = $("input").value;
    $("input").value = "";
    say(v);
  });

  function greeting() {
    var h = new Date().getHours();
    return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  }

  function loadNudge() {
    var t = $("thread");
    api("/agent/nudge").then(function (n) {
      if (n && n.speak) {
        if (n.message) {
          t.appendChild(el("div", "msg assistant", n.message));
          history.push({ role: "assistant", content: String(n.message).slice(0, 2000) });
        }
        rememberHistory(n);
        var sv = fromH7(n.history_7d);
        if (sv) t.appendChild(sparkCard(sv));
        if (n.card) t.appendChild(cardsRow([insightCard(n.card, true)]));
      } else {
        t.appendChild(el("div", "msg assistant", greeting() + ". Your heart looks within your usual range, so I'll stay quiet unless that changes. Ask me anything."));
      }
      // Opening: stay at the top so the greeting is read first; the nudge fades in below it.
      Array.prototype.slice.call(t.children).forEach(function (n, i) {
        if (!n.classList.contains("intro")) { n.classList.add("rise"); n.style.animationDelay = (150 + i * 120) + "ms"; }
      });
      $("scroll").scrollTop = 0;
    }).catch(function () {
      t.appendChild(el("div", "msg assistant", greeting() + ". I couldn't load today's check just now, but you can still message me."));
    });
  }

  var stamp = $("stamp");
  stamp.appendChild(el("b", null, "Today"));
  stamp.appendChild(document.createTextNode(" " + nowTime()));

  startStream();
  var params = new URLSearchParams(location.search);
  var onboarded = false;
  // Onboarding runs once per browser tab (sessionStorage), so every new tab shows the product from the start.
  try { onboarded = sessionStorage.getItem("cx.onboarded") === "1"; } catch (e) {}
  if (!onboarded || params.get("onboarding") === "1") runOnboarding(startState); else startState();
  var qs = params.get("scenario");
  if (qs) {
    api("/scenarios").then(function (r) {
      var it = ((r && r.items) || []).filter(function (x) { return x.id === qs; })[0] || { id: qs, say: null };
      runScenario(it);
    }).catch(function () { runScenario({ id: qs, say: null }); });
  }

  // ---------- premium onboarding (first run only; ?onboarding=1 to replay) ----------
  function personalise(t) { var n = userName(); return n ? String(t).replace(/\bTom\b/g, n) : String(t); }
  function emergencyContact() {
    try { var c = JSON.parse(localStorage.getItem("cx.contact") || "null"); return c && c.name && c.phone ? c : null; } catch (e) { return null; }
  }
  function userName() { try { return localStorage.getItem("mo.name") || ""; } catch (e) { return ""; } }
  function runOnboarding(done) {
    var ov = el("div", "onb");
    ov.setAttribute("role", "dialog"); ov.setAttribute("aria-modal", "true"); ov.setAttribute("aria-label", "Welcome to Cardiaux");
    var dots = el("div", "onb-dots");
    var stage = el("div", "onb-stage");
    ov.appendChild(stage); ov.appendChild(dots);
    var name = userName() || "";
    var time = "08:00";
    var contact = emergencyContact();
    var steps = [
      function (box, next) {
        box.appendChild(el("p", "onb-brand", "Cardiaux"));
        box.appendChild(el("h1", "onb-h", "Your heart, heard."));
        box.appendChild(el("p", "onb-p", "Every morning Cardiaux reads your heart rate against your own normal, explains it in plain words, and helps you act. It never diagnoses."));
        box.appendChild(btn("onb-cta", "Get started", next));
      },
      function (box, next) {
        box.appendChild(el("p", "onb-eyebrow", "1 of 4"));
        box.appendChild(el("h2", "onb-h2", "What should Cardiaux call you?"));
        var inp = el("input", "onb-input");
        inp.type = "text"; inp.maxLength = 30; inp.placeholder = "Your first name"; inp.value = name;
        inp.setAttribute("aria-label", "Your first name"); inp.autocomplete = "given-name";
        box.appendChild(inp);
        var go = btn("onb-cta", "Continue", function () {
          var v = inp.value.trim().replace(/[^\p{L}\p{M}' -]/gu, "").slice(0, 30);
          if (!v) { inp.focus(); inp.classList.add("shake"); setTimeout(function () { inp.classList.remove("shake"); }, 400); return; }
          name = v; next();
        });
        inp.addEventListener("keydown", function (e) { if (e.key === "Enter") go.click(); });
        box.appendChild(go);
        setTimeout(function () { inp.focus(); }, 250);
      },
      function (box, next) {
        box.appendChild(el("p", "onb-eyebrow", "2 of 4"));
        box.appendChild(el("h2", "onb-h2", "Who should we call in an emergency?"));
        box.appendChild(el("p", "onb-p", "If you ever describe chest pain or fainting, Cardiaux shows a button to call them, next to 15 and 112."));
        var cn = el("input", "onb-input"); cn.type = "text"; cn.maxLength = 30; cn.placeholder = "Their first name"; cn.setAttribute("aria-label", "Emergency contact name");
        var cr = el("input", "onb-input"); cr.type = "text"; cr.maxLength = 20; cr.placeholder = "Relation, e.g. partner"; cr.setAttribute("aria-label", "Relation");
        var cp = el("input", "onb-input"); cp.type = "tel"; cp.maxLength = 20; cp.placeholder = "Phone number"; cp.setAttribute("aria-label", "Phone number"); cp.autocomplete = "tel";
        var saved = emergencyContact();
        if (saved) { cn.value = saved.name || ""; cr.value = saved.relation || ""; cp.value = saved.phone || ""; }
        box.appendChild(cn); box.appendChild(cr); box.appendChild(cp);
        box.appendChild(btn("onb-cta", "Continue", function () {
          var n = cn.value.trim().replace(/[^\p{L}\p{M}' -]/gu, "").slice(0, 30);
          var ph = cp.value.replace(/[^0-9+ ]/g, "").trim().slice(0, 20);
          if (!n || ph.replace(/\D/g, "").length < 6) { (n ? cp : cn).focus(); (n ? cp : cn).classList.add("shake"); setTimeout(function () { cn.classList.remove("shake"); cp.classList.remove("shake"); }, 400); return; }
          contact = { name: n, relation: cr.value.trim().replace(/[<>]/g, "").slice(0, 20) || "emergency contact", phone: ph };
          next();
        }));
        var skip = btn("onb-skip", "Skip for now", function () { contact = null; next(); });
        box.appendChild(skip);
        setTimeout(function () { cn.focus(); }, 250);
      },
      function (box, next) {
        box.appendChild(el("p", "onb-eyebrow", "3 of 4"));
        box.appendChild(el("h2", "onb-h2", "Nice to meet you, " + name + "."));
        box.appendChild(el("p", "onb-p", "Cardiaux uses three sources. You choose what it can read."));
        [["AirPods Pro", "Your heart rate, live", "Connected"],
         ["Your year of data", "12 months from your wearable, via Thryve", "Connected"],
         ["Your Alan profile", "Conditions, medicines and family history", "Demo data"]].forEach(function (r) {
          var row = el("div", "onb-src");
          var t = el("div", null);
          t.appendChild(el("div", "onb-src-t", r[0]));
          t.appendChild(el("div", "onb-src-d", r[1]));
          row.appendChild(t);
          row.appendChild(el("span", "onb-ok", "\u2713 " + r[2]));
          box.appendChild(row);
        });
        box.appendChild(btn("onb-cta", "Continue", next));
      },
      function (box, next) {
        box.appendChild(el("p", "onb-eyebrow", "4 of 4"));
        box.appendChild(el("h2", "onb-h2", "When should Cardiaux check in?"));
        var chips = el("div", "onb-chips");
        ["07:00", "08:00", "09:00"].forEach(function (t) {
          var c = btn("onb-chip" + (t === time ? " sel" : ""), t, function () {
            time = t;
            Array.prototype.forEach.call(chips.children, function (x) { x.classList.toggle("sel", x.textContent === t); });
          });
          chips.appendChild(c);
        });
        box.appendChild(chips);
        var promises = el("ul", "onb-promises");
        ["Rules decide your colour. Cardiaux only explains it.", "Red always means seeing a doctor.", "Nothing is booked without your yes."].forEach(function (x) {
          promises.appendChild(el("li", null, x));
        });
        box.appendChild(promises);
        box.appendChild(btn("onb-cta", "Start", next));
      }
    ];
    var i = 0;
    function show() {
      stage.textContent = "";
      var box = el("div", "onb-step");
      steps[i](box, function () { i += 1; if (i < steps.length) show(); else finish(); });
      stage.appendChild(box);
      dots.textContent = "";
      for (var k = 0; k < steps.length; k++) dots.appendChild(el("i", k === i ? "on" : null));
    }
    function finish() {
      try { localStorage.setItem("mo.name", name); if (contact) localStorage.setItem("cx.contact", JSON.stringify(contact)); else localStorage.removeItem("cx.contact"); localStorage.setItem("mo.time", time); sessionStorage.setItem("cx.onboarded", "1"); } catch (e) {}
      ov.classList.add("out");
      setTimeout(function () { ov.remove(); done(); }, 380);
    }
    $("app").appendChild(ov);
    show();
  }
})();
