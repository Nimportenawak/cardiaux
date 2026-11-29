(function () {
  'use strict';
  var WINDOW_S = 30;
  var $ = function (id) { return document.getElementById(id); };
  var points = []; // {t, v}
  var lastT = 0;
  var lastHr = null, lastHrAt = 0;

  // Head cube
  var head = $('head');
  ['front', 'back', 'right', 'left', 'top', 'bottom'].forEach(function (n) {
    var f = document.createElement('div');
    f.className = 'face ' + n;
    if (n === 'front') f.textContent = 'FRONT';
    head.appendChild(f);
  });
  var nose = document.createElement('div');
  nose.className = 'nose';
  head.appendChild(nose);

  function setBadge(cls, text) {
    $('badge').className = 'badge ' + cls;
    $('badgeText').textContent = text;
  }
  var MSG = { no_app: 'Open the Cardiaux app on your Mac', no_airpods: 'Connect your AirPods to this Mac', not_supported: 'These headphones have no motion sensor', not_in_ears: 'Put your AirPods in', streaming: 'AirPods connected' };
  var CLS = { streaming: 'live', not_in_ears: 'warn', not_supported: 'warn', no_airpods: 'off', no_app: 'off' };
  var shown = null, pend = null, pendAt = 0;   // debounce: 700 ms, streaming at once
  function showDetect(a) {
    var d = a.detect, st, msg;
    if (d && MSG[d.state]) { st = d.state; msg = d.message || MSG[st]; }
    else { st = (a.connected && a.state !== 'no_data') ? 'streaming' : 'no_airpods'; msg = MSG[st]; }
    var now = Date.now();
    if (st === 'streaming' || !shown) { shown = { state: st, text: msg }; pend = null; }
    else if (st === shown.state) { shown.text = msg; pend = null; }
    else {
      if (!pend || pend !== st) { pend = st; pendAt = now; }
      if (now - pendAt >= 700) { shown = { state: st, text: msg }; pend = null; }
    }
    window.__detectState = shown.state;
    return { cls: CLS[shown.state], text: shown.text };
  }
  function num(v, d) { return (typeof v === 'number' && isFinite(v)) ? v.toFixed(d) : '-'; }
  function mmss(s) {
    if (typeof s !== 'number' || !isFinite(s)) return '--:--';
    s = Math.max(0, Math.floor(s));
    var m = Math.floor(s / 60), r = s % 60;
    return (m < 10 ? '0' : '') + m + ':' + (r < 10 ? '0' : '') + r;
  }
  function ageText(s) {
    s = Math.max(0, Math.round(s));
    if (s < 60) return s + ' s ago';
    return Math.floor(s / 60) + ' min ' + (s % 60) + ' s ago';
  }

  function renderHr() {
    if (!$('hrBpm')) return;   // reference card removed (AirPods only)
    if (!lastHr) {
      $('hrBpm').textContent = '--';
      $('hrSrc').textContent = 'No heart rate yet';
      return;
    }
    var age = lastHr.age_s + (Date.now() - lastHrAt) / 1000;
    $('hrBpm').textContent = String(lastHr.bpm);
    var label = 'Reference';
    $('hrSrc').textContent = label + ', ' + ageText(age);
  }

  function onLive(ev) {
    var d;
    try { d = JSON.parse(ev.data); } catch (e) { return; }
    window.dispatchEvent(new CustomEvent('live-data', { detail: d }));
    var a = d.airpods || {};
    var dt = showDetect(a);
    setBadge(dt.cls, dt.text);

    $('pitch').textContent = num(a.pitch_deg, 1) + '\u00b0';
    $('roll').textContent = num(a.roll_deg, 1) + '\u00b0';
    $('yaw').textContent = num(a.yaw_deg, 1) + '\u00b0';
    var p = +a.pitch_deg || 0, r = +a.roll_deg || 0, y = +a.yaw_deg || 0;
    head.style.transform = 'rotateX(' + (-p) + 'deg) rotateY(' + (-y) + 'deg) rotateZ(' + r + 'deg)';

    $('rate').textContent = num(a.rate_hz, 0);
    $('activity').textContent = num(a.activity_g, 3);
    var st = $('state');
    var s = (a.state === 'still' || a.state === 'moving') ? a.state : 'no_data';
    st.textContent = s === 'no_data' ? 'No data' : s.charAt(0).toUpperCase() + s.slice(1);
    st.className = 'big state-' + s;
    $('still').textContent = mmss(a.still_seconds);

    var rec = Array.isArray(a.recent) ? a.recent : [];
    rec.forEach(function (q) {
      if (typeof q.t === 'number' && typeof q.acc_mag === 'number') {
        points.push({ t: q.t, v: q.acc_mag });
        if (q.t > lastT) lastT = q.t;
      }
    });
    if (lastT) {
      var cut = lastT - WINDOW_S - 1;
      while (points.length && points[0].t < cut) points.shift();
    }

    if (d.hr && typeof d.hr.bpm === 'number') {
      lastHr = d.hr; lastHrAt = Date.now();
    } else { lastHr = null; }
    renderHr();
    draw();
  }

  // Chart
  var cv = $('chart'), ctx = cv.getContext('2d');
  function draw() {
    var w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w || !h) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    var padL = 46, padB = 24, padT = 8, padR = 8;
    var cw = w - padL - padR, ch = h - padB - padT;
    var max = 0.05;
    points.forEach(function (q) { if (q.v > max) max = q.v; });
    max *= 1.15;
    ctx.font = '12px sans-serif';
    ctx.fillStyle = '#8A8F9A'; ctx.strokeStyle = '#ECEEF2'; ctx.lineWidth = 1;
    for (var i = 0; i <= 4; i++) {
      var y = padT + ch - (ch * i / 4);
      ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(w - padR, y); ctx.stroke();
      ctx.textAlign = 'right';
      ctx.fillText((max * i / 4).toFixed(3), padL - 6, y + 4);
    }
    ctx.textAlign = 'center';
    [0, 10, 20, 30].forEach(function (s) {
      ctx.fillText(s === 30 ? '-30 s' : (s === 0 ? 'now' : '-' + (30 - s) + ' s'), padL + cw * (s === 0 ? 1 : s === 30 ? 0 : 1 - s / 30), h - 6);
    });
    // 0.02 g still threshold
    if (0.02 < max) {
      var ty = padT + ch - ch * 0.02 / max;
      ctx.setLineDash([4, 4]); ctx.strokeStyle = '#A3A9B4';
      ctx.beginPath(); ctx.moveTo(padL, ty); ctx.lineTo(w - padR, ty); ctx.stroke();
      ctx.setLineDash([]);
    }
    if (points.length < 2) return;
    ctx.beginPath();
    points.forEach(function (q, k) {
      var x = padL + cw * (1 - (lastT - q.t) / WINDOW_S);
      var yy = padT + ch - ch * Math.min(q.v / max, 1);
      if (k === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
    });
    ctx.strokeStyle = '#2B2E36'; ctx.lineWidth = 1.8; ctx.lineJoin = 'round'; ctx.stroke();
  }
  window.addEventListener('resize', draw);

  // Stream with auto-reconnect
  var es = null, retry = 1000;
  function connect() {
    es = new EventSource('stream');
    es.addEventListener('live', function (ev) { retry = 1000; onLive(ev); });
    es.onerror = function () {
      setBadge('off', MSG.no_app);
      if (es) { es.close(); es = null; }
      setTimeout(connect, retry);
      retry = Math.min(retry * 2, 8000);
    };
  }
  connect();
  setInterval(renderHr, 1000);

  // HR form
  var form = $('hrForm'), input = $('hrInput'), msg = $('hrMsg');
  if (!form) return;
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var bpm = parseInt(input.value, 10);
    msg.className = 'msg';
    if (!isFinite(bpm) || bpm < 30 || bpm > 220) {
      msg.className = 'msg err'; msg.textContent = 'Enter a value between 30 and 220.'; return;
    }
    var btn = form.querySelector('button'); btn.disabled = true;
    fetch('hr', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ bpm: bpm, source: 'manual' })
    }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      msg.textContent = 'Sent ' + bpm + ' bpm.'; input.value = '';
    }).catch(function (err) {
      msg.className = 'msg err'; msg.textContent = 'Could not send: ' + err.message;
    }).then(function () { btn.disabled = false; });
  });
})();
