"use strict";
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var SRC = { airpods: "AirPods", garmin: "Garmin" };
  var QUICK = ["How is my heart?", "What can I do tonight?", "Should I see a doctor?"];
  var history = [];      // {role, content}
  var busy = false;      // one request at a time
  var live = { bpm: null, source: null };
  var lastNudge = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = String(text);
    return n;
  }
  function scrollDown() { var s = $("scroll"); s.scrollTop = s.scrollHeight; }

  // ---------- greeting ----------
  (function () {
    var h = new Date().getHours();
    $("greeting").textContent = h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
  })();

  // ---------- live stream ----------
  var listeners = [];
  function startStream() {
    if (!window.EventSource) { $("pill-text").textContent = "No live signal"; return; }
    var es = new EventSource("/live/stream");
    es.addEventListener("live", function (ev) {
      var d;
      try { d = JSON.parse(ev.data); } catch (e) { return; }
      var f = d && d.fused ? d.fused : {};
      live.bpm = typeof f.bpm === "number" ? Math.round(f.bpm) : null;
      live.source = f.source === "airpods" || f.source === "garmin" ? f.source : null;
      var pill = $("pill");
      if (live.bpm != null) {
        pill.classList.add("on");
        $("pill-text").textContent = live.bpm + " bpm · " + (SRC[live.source] || "live");
      } else {
        pill.classList.remove("on");
        $("pill-text").textContent = "Hold still for a reading";
      }
      listeners.forEach(function (fn) { fn(); });
    });
    es.onerror = function () {
      live.bpm = null; live.source = null;
      $("pill").classList.remove("on");
      $("pill-text").textContent = "Reconnecting…";
    };
  }

  // ---------- network ----------
  function api(path, opts) {
    return fetch(path, opts).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    });
  }
  function setBusy(b) {
    busy = b;
    $("send").disabled = b;
    $("typing").hidden = !b;
    if (b) scrollDown();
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
    card.appendChild(el("h3", null, c.title));
    if (c.detail) card.appendChild(el("p", "detail", c.detail));
    var why = null;
    if (c.why_now) {
      why = el("div", "why", c.why_now);
      why.hidden = true;
    }
    if (withActions) {
      var row = el("div", "row");
      var go = el("button", "btn", "Start 60-second check-up");
      go.type = "button";
      go.addEventListener("click", startCheckup);
      row.appendChild(go);
      if (why) {
        var wl = el("button", "link", "Why now?");
        wl.type = "button";
        wl.addEventListener("click", function () { why.hidden = !why.hidden; });
        row.appendChild(wl);
      }
      card.appendChild(row);
    } else if (why) {
      var w2 = el("button", "link", "Why now?");
      w2.type = "button";
      w2.addEventListener("click", function () { why.hidden = !why.hidden; });
      card.appendChild(w2);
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

  function appointmentCard(c) {
    var card = el("div", "card appt sev-" + String(c.urgency === "urgent" ? "urgent" : "see_doctor"));
    card.appendChild(tag(c.urgency ? "Urgency: " + c.urgency : "Appointment"));
    card.appendChild(el("h3", null, c.title || "Talk to a doctor"));
    if (c.reason) card.appendChild(el("p", "detail", c.reason));
    var slots = el("div", "slots");
    var buttons = [];
    (Array.isArray(c.slots) ? c.slots : []).forEach(function (s) {
      var b = el("button", "slot", s);
      b.type = "button";
      buttons.push(b);
      b.addEventListener("click", function () {
        if (busy) return;
        buttons.forEach(function (x) { x.disabled = true; });
        book(String(s), String(c.reason || ""), card, buttons);
      });
      slots.appendChild(b);
    });
    card.appendChild(slots);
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

  function addMsg(role, text) {
    var m = el("div", "msg " + role, text);
    $("thread").appendChild(m);
    scrollDown();
  }
  function addCards(cards) {
    (cards || []).forEach(function (c) {
      var n = renderCard(c);
      if (n) { var w = el("div", "cards"); w.appendChild(n); $("thread").appendChild(w); }
    });
    scrollDown();
  }

  // ---------- actions ----------
  function book(slot, reason, card, buttons) {
    setBusy(true);
    api("/agent/book", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot: slot, reason: reason })
    }).then(function (r) {
      setBusy(false);
      if (!r || !r.ok) throw new Error("not ok");
      var w = el("div", "cards");
      w.appendChild(confirmCard(slot, r));
      $("thread").appendChild(w);
      scrollDown();
    }).catch(function () {
      setBusy(false);
      buttons.forEach(function (x) { x.disabled = false; });
      addMsg("err", "Couldn't book that slot. Please try again.");
    });
  }

  function sendToAgent(checkup) {
    if (busy) return;
    var msgs = history.slice(-20);
    setBusy(true);
    api("/agent/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: msgs, checkup: checkup || null })
    }).then(function (r) {
      setBusy(false);
      var reply = r && typeof r.reply === "string" ? r.reply : "";
      if (reply) {
        history.push({ role: "assistant", content: reply.slice(0, 2000) });
        addMsg("assistant", reply);
      }
      addCards(r && r.cards);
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
    var text = "I just did my 60-second check-up.";
    history.push({ role: "user", content: text });
    addMsg("user", text + " (" + result.bpm + " bpm, " + SRC[src] + ")");
    sendToAgent(result);
  }
  $("cu-cancel").addEventListener("click", function () { endCheckupUI(); cu = null; });

  // ---------- wiring ----------
  $("composer").addEventListener("submit", function (e) {
    e.preventDefault();
    var v = $("input").value;
    $("input").value = "";
    say(v);
  });
  QUICK.forEach(function (q) {
    var b = el("button", null, q);
    b.type = "button";
    b.addEventListener("click", function () { say(q); });
    $("quick").appendChild(b);
  });

  function loadNudge() {
    api("/agent/nudge").then(function (n) {
      lastNudge = n;
      if (!n || !n.speak) return;
      var box = $("nudge");
      if (n.message) {
        var m = el("div", "msg assistant", n.message);
        m.style.maxWidth = "100%";
        m.style.marginBottom = "4px";
        box.appendChild(m);
      }
      if (n.card) box.appendChild(insightCard(n.card, true));
    }).catch(function () {
      $("nudge").appendChild(el("p", "note", "I couldn't load today's check just now."));
    });
  }

  startStream();
  loadNudge();
})();
