"use strict";
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var SRC = { airpods: "AirPods", garmin: "Garmin" };
  var history = [];      // {role, content}
  var busy = false;      // one request at a time
  var live = { bpm: null, source: null };
  var liveTimer = null;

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
  function scrollDown() { var s = $("scroll"); s.scrollTop = s.scrollHeight; }

  // ---------- live stream + status line ----------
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
      live.bpm = typeof f.bpm === "number" ? Math.round(f.bpm) : null;
      live.source = f.source === "airpods" || f.source === "garmin" ? f.source : null;
      if (live.bpm != null) {
        setStatus("Watching your heart · " + live.bpm + " bpm from " + (SRC[live.source] || "live"), true);
      } else {
        setStatus("Watching your heart · hold still for a reading", false);
      }
      listeners.forEach(function (fn) { fn(); });
    });
    es.onerror = function () {
      live.bpm = null; live.source = null;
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
  function setBusy(b, firstLine) {
    busy = b;
    $("send").disabled = b;
    $("typing").hidden = !b;
    clearTimeout(liveTimer);
    if (b) {
      $("live-line").textContent = firstLine || "Reading your last 30 days…";
      liveTimer = setTimeout(function () { $("live-line").textContent = "Thinking…"; }, 1500);
      scrollDown();
    }
  }

  // ---------- messages ----------
  function addRow(role) {
    var row = el("div", "row-msg " + role);
    $("thread").appendChild(row);
    return row;
  }
  function addMsg(role, text) {
    var row = addRow(role);
    var m = el("div", "msg " + role, text);
    row.appendChild(m);
    scrollDown();
    return row;
  }

  function stepsBlock(steps) {
    var wrap = el("div", "steps");
    var list = el("ul", "step-list");
    list.hidden = true;
    var head = btn("steps-toggle", "How I got this", function () {
      list.hidden = !list.hidden;
      head.setAttribute("aria-expanded", String(!list.hidden));
      head.classList.toggle("open", !list.hidden);
    });
    head.setAttribute("aria-expanded", "false");
    steps.forEach(function (s) {
      var li = el("li");
      var detail = el("div", "step-detail", s.detail || "");
      detail.hidden = true;
      var b = btn("step", s.label || "Step", function () {
        detail.hidden = !detail.hidden;
        b.classList.toggle("open", !detail.hidden);
      });
      li.appendChild(b);
      li.appendChild(detail);
      list.appendChild(li);
    });
    wrap.appendChild(head);
    wrap.appendChild(list);
    return wrap;
  }

  // ---------- cards ----------
  function tag(text) { return el("span", "tag", text); }
  function listOf(items) {
    var ul = el("ul");
    (Array.isArray(items) ? items : []).forEach(function (t) { ul.appendChild(el("li", null, t)); });
    return ul;
  }

  function insightCard(c, withActions) {
    var card = el("div", "card insight sev-" + String(c.severity || "none").replace(/[^a-z_]/g, ""));
    card.appendChild(tag(c.chip || "Simulated fixture"));
    card.appendChild(el("h3", null, c.title || c.headline));
    if (c.detail) card.appendChild(el("p", "detail", c.detail));
    var why = null;
    if (c.why_now) { why = el("div", "why", c.why_now); why.hidden = true; }
    var toggleWhy = function () { why.hidden = !why.hidden; };
    if (withActions) {
      var row = el("div", "row");
      row.appendChild(btn("btn", "Start 60-second check-up", startCheckup));
      if (why) row.appendChild(btn("link", "Why now?", toggleWhy));
      card.appendChild(row);
    } else if (why) {
      card.appendChild(btn("link", "Why now?", toggleWhy));
    }
    if (why) card.appendChild(why);
    return card;
  }

  function adviceCard(c) {
    var card = el("div", "card advice");
    card.appendChild(tag("Everyday advice"));
    card.appendChild(el("h3", null, c.title));
    card.appendChild(listOf(c.items));
    return card;
  }

  function quietCard(c) {
    var card = el("div", "card quiet");
    card.appendChild(tag("Chose not to say"));
    card.appendChild(el("h3", null, c.title));
    card.appendChild(listOf(c.items));
    return card;
  }

  function appointmentCard(c, row) {
    var card = el("div", "card appt sev-" + (c.urgency === "urgent" ? "urgent" : "see_doctor"));
    card.appendChild(tag(c.urgency ? "Urgency: " + c.urgency : "Appointment"));
    card.appendChild(el("h3", null, c.title || "Talk to a doctor"));
    if (c.reason) card.appendChild(el("p", "detail", c.reason));
    card.appendChild(el("p", "ask", "Pick a time. I won't book anything until you approve."));
    var slots = el("div", "slots");
    var chosen = null;
    var chips = [];
    var slotList = Array.isArray(c.slots) ? c.slots : [];
    slotList.forEach(function (s, i) {
      var b = btn("slot", s, function () {
        chosen = String(s);
        chips.forEach(function (x) { x.classList.toggle("sel", x === b); x.setAttribute("aria-pressed", String(x === b)); });
      });
      b.setAttribute("aria-pressed", "false");
      chips.push(b);
      slots.appendChild(b);
      if (i === 0) { chosen = String(s); b.classList.add("sel"); b.setAttribute("aria-pressed", "true"); }
    });
    card.appendChild(slots);
    var actions = el("div", "row");
    var approve = btn("btn", "Approve booking");
    var later = btn("ghost", "Not now");
    function lock() { approve.disabled = true; later.disabled = true; chips.forEach(function (x) { x.disabled = true; }); }
    approve.addEventListener("click", function () {
      if (busy || !chosen || !c.action_id) return;
      lock();
      approveBooking(c, chosen, card, [approve, later].concat(chips));
    });
    later.addEventListener("click", function () {
      if (busy) return;
      lock();
      if (c.action_id) postJson("/agent/decline", { action_id: String(c.action_id) }).catch(function () {});
      addMsg("assistant", "No problem, nothing is booked. I'm here whenever you want to look at this again.");
    });
    actions.appendChild(approve);
    actions.appendChild(later);
    card.appendChild(actions);
    card.appendChild(el("p", "note", c.note || "Demo: no real booking"));
    return card;
  }

  function confirmCard(slot, r) {
    var card = el("div", "card confirm");
    card.appendChild(tag("Booked"));
    card.appendChild(el("h3", null, "You're booked for " + slot));
    card.appendChild(el("div", "code", r.confirmation || ""));
    card.appendChild(el("p", "note", r.note || "Demo only, no real appointment"));
    return card;
  }

  function renderCard(c) {
    switch (c && c.type) {
      case "insight": return insightCard(c, false);
      case "advice": return adviceCard(c);
      case "quiet": return quietCard(c);
      case "appointment": return appointmentCard(c);
      default: return null;
    }
  }
  function addCards(cards) {
    (cards || []).forEach(function (c) {
      var n = renderCard(c);
      if (n) { var w = addRow("assistant"); w.classList.add("wide"); w.appendChild(n); }
    });
    scrollDown();
  }

  // ---------- actions ----------
  function approveBooking(c, slot, card, controls) {
    setBusy(true, "Booking your slot…");
    postJson("/agent/book", { action_id: String(c.action_id), slot: slot, reason: String(c.reason || "") })
      .then(function (r) {
        setBusy(false);
        if (!r || !r.ok) throw new Error("not ok");
        var w = addRow("assistant"); w.classList.add("wide");
        w.appendChild(confirmCard(slot, r));
        scrollDown();
      }).catch(function () {
        setBusy(false);
        controls.forEach(function (x) { x.disabled = false; });
        addMsg("err", "Couldn't book that slot. Please try again.");
      });
  }

  function sendToAgent(checkup) {
    if (busy) return;
    setBusy(true);
    postJson("/agent/chat", { messages: history.slice(-20), checkup: checkup || null })
      .then(function (r) {
        setBusy(false);
        var reply = r && typeof r.reply === "string" ? r.reply : "";
        if (reply) {
          history.push({ role: "assistant", content: reply.slice(0, 2000) });
          var row = addMsg("assistant", reply);
          if (r.steps && r.steps.length) row.appendChild(stepsBlock(r.steps));
        }
        addCards(r && r.cards);
        loadIdeas();
      }).catch(function () {
        setBusy(false);
        addMsg("err", "I couldn't reach the assistant just now. Please try again.");
      });
  }

  function say(text) {
    text = String(text || "").trim().slice(0, 2000);
    if (!text || busy) return;
    history.push({ role: "user", content: text });
    addMsg("user", text);
    sendToAgent(null);
  }

  // ---------- ideas ----------
  function loadIdeas() {
    api("/agent/ideas").then(function (r) {
      var box = $("ideas");
      box.textContent = "";
      (r && Array.isArray(r.items) ? r.items : []).slice(0, 4).forEach(function (it) {
        var b = btn("idea", it.title, function () {
          if (busy) return;
          if (/60-second|check-up/i.test(String(it.title))) { startCheckup(); return; }
          say(it.prompt || it.title);
        });
        box.appendChild(b);
      });
    }).catch(function () { /* ideas are optional */ });
  }

  // ---------- check-up ----------
  var cu = null;
  function median(a) {
    var s = a.slice().sort(function (x, y) { return x - y; });
    var m = s.length >> 1;
    return s.length % 2 ? s[m] : Math.round((s[m - 1] + s[m]) / 2);
  }
  function cuRender() {
    $("cu-bpm").textContent = live.bpm != null ? live.bpm : "--";
    $("cu-src").textContent = live.source ? "Reading from " + SRC[live.source] : "Waiting for a signal…";
    $("cu-hint").textContent = live.source === "garmin"
      ? "Hold still: your movement can skew the Garmin reading."
      : "Sit still, breathe normally.";
  }
  function startCheckup() {
    if (busy || cu) return;
    var T = 60;
    cu = { left: T, readings: [], sources: [], timer: null };
    $("checkup").hidden = false;
    $("ring-fg").style.strokeDashoffset = "0";
    $("secs").textContent = T;
    cuRender();
    listeners.push(cuRender);
    cu.timer = setInterval(function () {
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
    history.push({ role: "user", content: "I just did my 60-second check-up." });
    addMsg("user", "I just did my 60-second check-up. (" + result.bpm + " bpm, " + SRC[src] + ")");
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
    var body = openSheet("What Pulse remembers");
    body.appendChild(el("p", "note", "Loading…"));
    api("/agent/memory").then(function (r) {
      body.textContent = "";
      var items = r && Array.isArray(r.items) ? r.items : [];
      if (!items.length) { body.appendChild(el("p", "note", "Pulse isn't remembering anything yet.")); return; }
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
  $("menu-memory").addEventListener("click", memorySheet);
  $("menu-activity").addEventListener("click", activitySheet);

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
    api("/agent/nudge").then(function (n) {
      if (n && n.speak) {
        var row = addRow("assistant");
        row.classList.add("wide");
        if (n.message) {
          row.appendChild(el("div", "msg assistant", n.message));
          history.push({ role: "assistant", content: String(n.message).slice(0, 2000) });
        }
        if (n.card) row.appendChild(insightCard(n.card, true));
      } else {
        addMsg("assistant", greeting() + ". I'm Pulse. Your heart looks within your usual range, so I'll stay quiet unless that changes. Ask me anything.");
      }
      scrollDown();
    }).catch(function () {
      addMsg("assistant", greeting() + ". I'm Pulse. I couldn't load today's check just now, but you can still message me.");
    });
  }

  startStream();
  loadNudge();
  loadIdeas();
})();
