// Combined heart rate and AirPods-vs-Garmin chart (last 2 minutes).
(function () {
  'use strict';
  if (/[?&]details\b/.test(location.search)) document.body.classList.remove('simple');
  var SPAN_S = 120;
  var $ = function (id) { return document.getElementById(id); };
  var cv = $('cmpChart');
  if (!cv) return;   // comparison chart removed (AirPods only)
  var ctx = cv.getContext('2d');
  var hist = [];   // {t, ap, gm, fu}
  var lastPush = 0;

  window.addEventListener('live-data', function (e) {
    var d = e.detail || {};
    var f = d.fused || {};
    $('fusedBpm').textContent = typeof f.bpm === 'number' ? String(f.bpm) : '--';
    $('fusedNote').textContent = f.note || '';
    var src = $('fusedSrc');
    src.textContent = f.source === 'airpods' ? 'AirPods' : '\u00a0';
    src.className = 'src ' + (f.source || '');
    var t = d.server_time;
    if (typeof t !== 'number' || t - lastPush < 1) return;   // one point per second
    lastPush = t;
    var ap = d.airpods_hr && (d.airpods_hr.status === 'ok' || d.airpods_hr.status === 'ok_holding') ? d.airpods_hr.bpm : null;
    var gm = d.hr && typeof d.hr.bpm === 'number' && d.hr.age_s <= (d.hr.source === 'garmin-ble' ? 5 : 120) ? d.hr.bpm : null;
    hist.push({ t: t, ap: ap, gm: gm, fu: typeof f.bpm === 'number' ? f.bpm : null });
    while (hist.length && hist[0].t < t - SPAN_S) hist.shift();
    draw();
  });

  function draw() {
    var w = cv.clientWidth, h = cv.clientHeight, dpr = window.devicePixelRatio || 1;
    if (!w || !h || !hist.length) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    var vals = [];
    hist.forEach(function (p) { ['ap', 'gm', 'fu'].forEach(function (k) { if (p[k] !== null) vals.push(p[k]); }); });
    var lo = vals.length ? Math.min.apply(null, vals) - 8 : 50, hi = vals.length ? Math.max.apply(null, vals) + 8 : 90;
    var padL = 34, now = hist[hist.length - 1].t;
    function X(t) { return padL + (w - padL - 4) * (1 - (now - t) / SPAN_S); }
    function Y(v) { return 6 + (h - 20) * (1 - (v - lo) / (hi - lo)); }
    ctx.font = '11px ui-monospace, SFMono-Regular, Menlo, monospace'; ctx.fillStyle = '#8A8F9A'; ctx.strokeStyle = '#ECEEF2'; ctx.textAlign = 'right';
    [lo, (lo + hi) / 2, hi].forEach(function (v) {
      ctx.beginPath(); ctx.moveTo(padL, Y(v)); ctx.lineTo(w, Y(v)); ctx.stroke();
      ctx.fillText(Math.round(v), padL - 4, Y(v) + 4);
    });
    function line(k, color, width) {
      ctx.beginPath(); var pen = false;
      hist.forEach(function (p) {
        if (p[k] === null) { pen = false; return; }
        if (!pen) { ctx.moveTo(X(p.t), Y(p[k])); pen = true; } else ctx.lineTo(X(p.t), Y(p[k]));
      });
      ctx.strokeStyle = color; ctx.lineWidth = width; ctx.stroke();
    }
    line('gm', '#D64545', 1.5);
    line('ap', '#1D9BF0', 1.5);
    line('fu', '#2B2E36', 2);
  }
  window.addEventListener('resize', draw);
})();
